# Design: Cross-Process Task Cancel + Durable Task Resume

- **Date:** 2026-06-18
- **Status:** Design approved, ready for implementation plan
- **Scope:** `app/` (backend) + `frontend/` (cancel/resume UX)

## 1. Problem

Two user-reported failures:
1. Clicking **Cancel** did not reliably stop a running task.
2. The **Resume** button did not appear after stopping or crashing a task.

Most building blocks already existed (`CancellationToken`, `CheckpointPersistence`, `/cancel`, `/resume`, `/resumable`, watchdog, UI buttons), but integration gaps broke real-world behavior.

## 2. Verified Root Causes

| # | Root Cause | Evidence |
|---|------------|----------|
| 1 | Server runs **2 Uvicorn workers**, while the cancellation registry is **in-memory per process**. A cancel hitting Worker A never reaches a task executing in Worker B. | `docker-compose.yml` (`UVICORN_WORKERS=2`), `app/core/cancellation.py:74` (`_active_tokens`) |
| 2 | `POST /cancel` only called `cancellation.cancel_task()` (setting an Event flag) instead of `TaskRunner.cancel_task()` (which actually calls `asyncio_task.cancel()` and finalizes terminal events). | `app/api/v1/endpoints/tasks.py:368` vs `app/core/task_runner.py:569` |
| 3 | Cancel polling happened only at coarse turn/round boundaries; long LLM/tool calls (30–120s) never noticed cancellation promptly. | `turn_executor.py:205,368`, `agent_worker.py:533` |
| 4 | Final `cancelled` status could be overwritten with `completed` when a background task finished. | `app/core/task_runner.py:1240` |
| 5 | Resumable status filters diverged: `get_resumable_tasks()` filtered `["executing", "suspended"]`, whereas `/resume` allowed `cancelled/failed/error/suspended/crashed`. | `checkpoint_persistence.py:162` vs `tasks.py:402` |

## 3. Design Decisions
- **Cross-process signal:** Redis Pub/Sub (`MessageBus`, channel `nexus:cancel`) paired with a durable DB flag (`metadata.cancel_requested=true`) as backstop.
- **Prompt interruption:** Cooperative + hard `asyncio_task.cancel()` throwing `CancelledError` at active await points, caught cleanly to save checkpoints and finalize.
- **Crash recovery:** Surface a manual **Resume** button only (no automatic startup resume).
- **Full-stack scope:** Fix both backend and frontend end-to-end.

## 4. Architecture

```text
User clicks Cancel
   │
   ▼
POST /tasks/{id}/cancel  (lands on any Worker A)
   │ 1. Persist DB flag: metadata.cancel_requested=true + cancel_requested_at
   │ 2. Attempt local cancel: runner.cancel_task(session_id)
   │ 3. Publish Redis "nexus:cancel" {task_id, session_id}
   │ 4. Return 200 {status: "cancelling"} immediately
   ▼
Every worker subscribes to "nexus:cancel"
   ├─ Owning worker → cancellation.cancel_task() + runner.cancel_task()
   │                  → asyncio_task.cancel() → CancelledError
   │                  → save checkpoint + finalize status="cancelled" + task_cancelled event
   └─ Other workers → harmless no-op

Backstop: pipeline checks DB cancel_requested flag at every turn boundary
```

The owning worker (via `_finalize_terminal`) is the single source of truth for final `cancelled` status; the endpoint only emits `cancelling`.

## 5. Planned Changes

### A. Backend — Cross-Process Cancel
- **A1:** Subscribe to `nexus:cancel` during FastAPI lifespan (`app/bootstrap/lifespan.py`), invoking `cancellation.cancel_task` and `runner.cancel_task`.
- **A2:** Update `POST /tasks/{id}/cancel` to persist `cancel_requested`, attempt local cancellation, publish `nexus:cancel`, and return `{status: "cancelling", task_id}`.
- **A3:** Extend pipeline `cancel_check` to inspect the DB `cancel_requested` flag at turn boundaries.

### B. Backend — Fast Interruption & Status Guard
- **B1:** Ensure `TaskRunner._execute_task` catches `asyncio.CancelledError`, saves checkpoint state, and finalizes `task_cancelled`.
- **B2:** Guard terminal writes (`completed`/`failed`) by re-checking whether the task is already `cancelled` or `cancel_requested`.

### C. Backend — Unified Resume & Crash Reconciliation
- **C1:** Align `get_resumable_tasks()` to `["executing", "suspended", "cancelled", "failed", "error", "crashed"]` with valid checkpoints.
- **C2:** Reconcile stale `executing/planning/decomposing` tasks on startup as `crashed` so they appear in `/tasks/resumable`.

### D. Frontend — Cancel/Resume UX
- **D1:** Show `Cancelling…` spinner state while continuing to poll until `task_cancelled` arrives, then reveal **Resume**.
- **D2:** Display the **Resume Task** control consistently for all resumable statuses (`cancelled`, `failed`, `crashed`, `suspended`), including after page reloads.
- **D3:** Add status badges for `cancelling` and `crashed`.

## 6. Out of Scope (YAGNI)
- Migrating execution off in-process asyncio to Celery.
- Automatic resume on startup.

## 7. Success Criteria
1. Cancelling during a long LLM/tool call halts within seconds across multi-worker deployments and transitions cleanly to `cancelled`.
2. Cancelled or crashed tasks expose **Resume** and continue from their saved checkpoint turn.
3. `cancelled` status is never overwritten with `completed`.
4. Server restarts reconcile orphaned tasks as `crashed` and resumable.
