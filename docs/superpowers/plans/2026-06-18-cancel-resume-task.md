# Cross-Process Cancel + Task Resume — Implementation Plan

> **For agentic workers:** Use subagent-driven development or sequential plan execution to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make cancellation reliably stop running tasks even when executing on a different Uvicorn worker process, and ensure stopped tasks (cancelled or crashed) consistently surface a "Resume Task" button to continue from their latest checkpoint.

**Architecture:** Cancellation broadcasts across processes over Redis pub/sub (`MessageBus`) and persists a durable DB flag (`metadata.cancel_requested`) as a backstop. The worker owning the task receives the signal, calls `asyncio_task.cancel()` (interrupting active LLM/tool calls), catches `CancelledError` in `_execute_task`, and cleanly finalizes `cancelled`. Resumable states are unified between list queries and the `/resume` endpoint; crash recovery marks interrupted tasks `suspended`/`crashed` for manual resume (disabling automatic startup resume by default).

**Tech Stack:** Python 3, FastAPI, SQLAlchemy async, Redis (`redis.asyncio`), pytest (`asyncio_mode=auto`), React + TypeScript (frontend).

## Global Constraints

- Backend tests use `pytest` with `asyncio_mode = "auto"` and `testpaths = ["tests"]`.
- Pure-function-first: extract decision logic (resumable states, overwrite guard, cancel payload parsing) into pure functions testable without DB/Redis — matching `is_task_dead()` in `app/core/task_watchdog.py`.
- Server runs multi-worker (`UVICORN_WORKERS=2` in `docker-compose.yml`). Never assume in-memory state is shared across workers.
- Full cross-worker interruption behavior must be verified end-to-end under Docker with `>= 2` workers.
- Do NOT migrate to Celery, do NOT enable auto-resume on startup by default, and keep orchestrator edits surgical.

---

## File Structure

**Backend — new:**
- `app/core/cancel_signal.py` — pure helpers, Redis cancel channel constant, payload encode/decode, `RESUMABLE_STATES`, `should_keep_cancelled`.
- `app/core/cancel_subscriber.py` — per-worker pub/sub handler and registration helper.
- `tests/test_cancel_signal.py` — unit tests for cancel signal, resumable states, and overwrite guard.

**Backend — modified:**
- `app/config.py` — separate `enable_task_auto_resume` (default `False`) from `enable_task_resume`.
- `app/api/v1/endpoints/tasks.py` — rewrite `POST /tasks/{id}/cancel` (durable DB flag + local runner cancel + Redis publish).
- `app/core/checkpoint_persistence.py` — `get_resumable_tasks()` uses shared `RESUMABLE_STATES`.
- `app/core/task_runner.py` — guard against overwriting `cancelled` status with `completed`.
- `app/main.py` / `app/bootstrap/` — register `nexus:cancel` subscriber; gate auto-resume behind `enable_task_auto_resume`.
- `app/orchestration/pipeline.py` — `_should_cancel()` checks in-memory token OR DB flag and raises `asyncio.CancelledError`.

**Frontend — modified:**
- `frontend/src/hooks/useTaskPolling.ts` — keep `TERMINAL_EVENT_TYPES` strictly to persisted terminal types (`task_completed`, `task_failed`, `task_cancelled`).
- `frontend/src/components/tasks/TaskDetail.tsx` — add `crashed`, `suspended`, `cancelling` badges and treat `cancelling` as active.
- `frontend/src/components/chat/ChatPanel.tsx` — handle `task_cancelled` and `task_crashed` explicitly in `handlePollingComplete`; show "Cancelling task..." state until terminal event arrives.

---

## Task 1: Pure Helpers for Cancel Signal, Resumable States & Overwrite Guard

**Files:**
- Create: `app/core/cancel_signal.py`
- Create: `tests/test_cancel_signal.py`

**Interfaces:**
- `CANCEL_CHANNEL: str = "nexus:cancel"`
- `build_cancel_payload(task_id: str, session_id: str | None) -> dict`
- `parse_cancel_payload(payload: dict) -> tuple[str | None, str | None]`
- `RESUMABLE_STATES: tuple[str, ...] = ("executing", "planning", "decomposing", "suspended", "cancelled", "failed", "error", "crashed")`
- `should_keep_cancelled(current_status: str, cancel_requested: bool) -> bool`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_cancel_signal.py
from __future__ import annotations

from app.core.cancel_signal import (
    CANCEL_CHANNEL,
    RESUMABLE_STATES,
    build_cancel_payload,
    parse_cancel_payload,
    should_keep_cancelled,
)


def test_build_and_parse_roundtrip():
    payload = build_cancel_payload("task-123", "sess-abc")
    assert payload == {"task_id": "task-123", "session_id": "sess-abc"}
    assert parse_cancel_payload(payload) == ("task-123", "sess-abc")


def test_parse_missing_task_id_returns_none_pair():
    assert parse_cancel_payload({"session_id": "x"}) == (None, None)
    assert parse_cancel_payload({}) == (None, None)


def test_channel_constant():
    assert CANCEL_CHANNEL == "nexus:cancel"


def test_resumable_states_cover_cancel_and_crash():
    for s in ("cancelled", "failed", "error", "crashed", "suspended"):
        assert s in RESUMABLE_STATES


def test_should_keep_cancelled_when_cancel_requested():
    assert should_keep_cancelled("completed", cancel_requested=True) is True


def test_should_keep_cancelled_when_already_cancelled():
    assert should_keep_cancelled("cancelled", cancel_requested=False) is True


def test_should_not_keep_when_clean_completion():
    assert should_keep_cancelled("completed", cancel_requested=False) is False
```

- [ ] **Step 2: Run test to verify failure** (`python -m pytest tests/test_cancel_signal.py -v` -> `ModuleNotFoundError`).

- [ ] **Step 3: Implement `app/core/cancel_signal.py`** with the five exports above.

- [ ] **Step 4: Run tests** (`python -m pytest tests/test_cancel_signal.py -v` -> 7 passed).

- [ ] **Step 5: Commit**

```bash
git add app/core/cancel_signal.py tests/test_cancel_signal.py
git commit -m "feat(cancel): pure helpers for cross-process cancel signal + resumable states"
```

---

## Task 2: Unify Resumable Filter in `get_resumable_tasks()`

`get_resumable_tasks()` previously filtered only `["executing", "suspended"]` while `/resume` accepted `cancelled/failed/error/suspended/crashed`, hiding the resume button for cancelled tasks. Replace the hardcoded list with `RESUMABLE_STATES`.

**Files:**
- Modify: `app/core/checkpoint_persistence.py`
- Create: `tests/test_resumable_states.py`

- [ ] **Step 1: Write failing test** asserting `CheckpointPersistence.get_resumable_tasks` references `RESUMABLE_STATES` and does not hardcode `["executing", "suspended"]`.
- [ ] **Step 2: Verify test fails.**
- [ ] **Step 3: Import `RESUMABLE_STATES` inside `get_resumable_tasks()`** and filter `.where(TaskModel.status.in_(list(RESUMABLE_STATES)))`.
- [ ] **Step 4: Run tests** (`python -m pytest tests/test_resumable_states.py tests/test_cancel_signal.py -v` -> PASS).
- [ ] **Step 5: Commit.**

---

## Task 3: Guard Against Overwriting `cancelled` Status in `TaskRunner`

When a background task drains its final turn after a user pressed Cancel, `_update_task_db_status` must re-read the row and refuse to overwrite `cancelled` or `cancel_requested` with `completed`.

**Files:**
- Modify: `app/core/task_runner.py` (`_update_task_db_status`)
- Create: `tests/test_cancel_overwrite_guard.py`

- [ ] **Step 1: Write unit tests** locking `should_keep_cancelled` for `cancelled` and `cancel_requested=True` vs clean finish.
- [ ] **Step 2: Add `respect_cancel: bool = False` parameter to `_update_task_db_status`**; when `True` and `status != "cancelled"`, query `(TaskModel.status, TaskModel.metadata_)` and return early (logging `task_status_overwrite_blocked`) if `should_keep_cancelled(...)` is `True`.
- [ ] **Step 3: Pass `respect_cancel=True`** at the `completed` status write site.
- [ ] **Step 4: Run tests + smoke import** (`python -m pytest tests/test_cancel_overwrite_guard.py -v && python -c "import app.core.task_runner"`).
- [ ] **Step 5: Commit.**

---

## Task 4: Rewrite `POST /tasks/{id}/cancel` — DB Flag + Local Cancel + Redis Publish

**Files:**
- Modify: `app/api/v1/endpoints/tasks.py`
- Create: `tests/test_cancel_endpoint.py`

- [ ] **Step 1: Write failing test** asserting `cancel_task` wires all three legs: `cancel_requested`, `CANCEL_CHANNEL` + `get_message_bus`, and `get_task_runner`, returning `{"status": "cancelling", ...}`.
- [ ] **Step 2: Verify test fails.**
- [ ] **Step 3: Rewrite `cancel_task`**:
  1. Return `not_running` if `task.status not in ("executing", "planning", "decomposing")`.
  2. Persist `metadata_["cancel_requested"] = True` and `cancel_requested_at` UTC ISO timestamp and commit.
  3. Attempt local fast-path via `await get_task_runner().cancel_task(task.session_id)`.
  4. If not local, publish `build_cancel_payload(str(task_id), task.session_id)` to `CANCEL_CHANNEL` via `get_message_bus()`.
  5. Return `{"status": "cancelling", "task_id": str(task_id), "local": local}`.
- [ ] **Step 4: Run test + smoke import.**
- [ ] **Step 5: Commit.**

---

## Task 5: Per-Worker `nexus:cancel` Subscriber in Lifespan

**Files:**
- Create: `app/core/cancel_subscriber.py`
- Modify: `app/main.py` / `app/bootstrap/`
- Create: `tests/test_cancel_subscriber.py`

- [ ] **Step 1: Write failing tests** for `handle_cancel_message`: ignores malformed payloads, returns `False` when worker does not own task, returns `True` when owning worker cancels via `TaskRunner.cancel_task`.
- [ ] **Step 2: Verify failure.**
- [ ] **Step 3: Implement `handle_cancel_message(message: dict) -> bool` and `register_cancel_subscriber(bus)`** in `app/core/cancel_subscriber.py` (accepting raw payloads or `MessageBus` envelopes, triggering cooperative token + `runner.cancel_task(session_id)`).
- [ ] **Step 4: Register `register_cancel_subscriber(bus)` during startup lifespan** right after `bus.start_listening()`.
- [ ] **Step 5: Run tests + smoke import** (`python -m pytest tests/test_cancel_subscriber.py -v && python -c "import app.main"`).
- [ ] **Step 6: Commit.**

---

## Task 6: DB Cancel Backstop in Pipeline + Decouple `enable_task_auto_resume`

**Files:**
- Modify: `app/config.py` — add `enable_task_auto_resume: bool = False`.
- Modify: `app/main.py` — gate startup auto-resume on `settings.enable_task_auto_resume` while keeping startup crash-to-`suspended` reconciliation under `enable_task_resume`.
- Modify: `app/orchestration/pipeline.py` — add `_is_cancelled_db()` reading `TaskModel.metadata_["cancel_requested"]`.
- Create: `tests/test_auto_resume_flag.py`

- [ ] **Step 1: Write failing tests** verifying `enable_task_auto_resume` defaults to `False`, `enable_task_resume` defaults to `True`, and startup lifespan checks `enable_task_auto_resume`.
- [ ] **Step 2: Add config flag and update lifespan condition.**
- [ ] **Step 3: Add `_is_cancelled_db()` to `NexusExecutionPipeline`.**
- [ ] **Step 4: Run tests + smoke import.**
- [ ] **Step 5: Commit.**

---

## Task 6.5: Raise `asyncio.CancelledError` on Cooperative Cancel

Logic review revealed that breaking out of the turn loop on cooperative cancel fell through to `FinalReportGenerator.generate()` and `_summarize_for_user()` (wasting 2 LLM calls) and returned a normal dict hardcoded to `"status": "completed"`, causing `task_runner` to emit `task_completed` instead of `task_cancelled`.

Because `asyncio.CancelledError` inherits from `BaseException` (not `Exception`), raising it bypasses `except Exception` blocks and routes directly into `TaskRunner`'s existing `except asyncio.CancelledError` handler.

**Files:**
- Modify: `app/orchestration/pipeline.py` — add async `_should_cancel()` combining `_is_cancelled()` and `_is_cancelled_db()`, and raise `asyncio.CancelledError("Task cancelled by user")` at both loop top and right after `execute_turn`.
- Create: `tests/test_pipeline_cancel_raises.py`

- [ ] **Step 1: Write tests** verifying `_should_cancel()` returns `True`/`False` appropriately and asserting `issubclass(asyncio.CancelledError, BaseException)` and `not issubclass(asyncio.CancelledError, Exception)`.
- [ ] **Step 2: Implement `_should_cancel()` and replace `break` with `raise asyncio.CancelledError(...)` at loop top and post-turn.**
- [ ] **Step 3: Run tests + smoke import.**
- [ ] **Step 4: Commit.**

---

## Task 7: Frontend — Handle `task_cancelled`, New Badges, Resume-on-Crash & "Cancelling..." State

**Files:**
- Modify: `frontend/src/components/tasks/TaskDetail.tsx` (`STATUS_CONFIG`, `isTaskActive`)
- Modify: `frontend/src/components/chat/ChatPanel.tsx` (`cancelStream`, `handlePollingComplete`)

- [ ] **Step 1: Add badges in `TaskDetail.tsx`** for `cancelled`, `cancelling`, `suspended`, and `crashed`.
- [ ] **Step 2: Include `'cancelling'` in `isTaskActive(status)`** so spinners stay active until the terminal DB event arrives.
- [ ] **Step 3: Update `cancelStream` in `ChatPanel.tsx`** to call `POST /tasks/${realTaskId}/cancel` and set `setStatusText('Cancelling task...')` without prematurely ending polling.
- [ ] **Step 4: Update `handlePollingComplete` in `ChatPanel.tsx`** to handle `task_cancelled`, `task_failed`, and `task_crashed` explicitly instead of letting `task_cancelled` fall into the `else` ("Task completed") branch:
  - Emit a clear system message (`"Task cancelled. You can resume from the latest checkpoint."` or `"Task interrupted: ..."`).
  - Show an `'info'` notification for `task_cancelled` and `'error'` for failures/crashes.
  - Enable `canResume` and query `/api/v1/tasks/resumable?session_id=...` to populate the exact checkpoint turn number.
  - Keep `TERMINAL_EVENT_TYPES` in `useTaskPolling.ts` unchanged (`task_completed`, `task_failed`, `task_cancelled`) since watchdog persists crashes as `task_failed` with `resumable: true`.
- [ ] **Step 5: Verify frontend build** (`npm run build --prefix frontend`).
- [ ] **Step 6: Commit.**

---

## Task 8: End-to-End Multi-Worker Verification (Docker, 2 Workers)

- [ ] **Step 1: Run full backend test suite:** `python -m pytest tests/test_cancel_signal.py tests/test_resumable_states.py tests/test_cancel_overwrite_guard.py tests/test_cancel_endpoint.py tests/test_cancel_subscriber.py tests/test_auto_resume_flag.py tests/test_pipeline_cancel_raises.py -v`.
- [ ] **Step 2: Smoke import all touched backend modules.**
- [ ] **Step 3: Boot Docker with 2 workers (`docker compose up -d --build`)** and verify cancelling a long-running task stops execution within seconds regardless of which worker received the HTTP request, showing "Cancelling..." until `task_cancelled` arrives.
- [ ] **Step 4: Verify `GET /tasks/{id}` stays `cancelled`** and is never overwritten to `completed`.
- [ ] **Step 5: Verify Resume after Cancel** appears in UI and resumes from `resumed_from_turn > 0`.
- [ ] **Step 6: Verify Crash Recovery** (`docker compose restart app` mid-task) marks the task `suspended`/`crashed`, does NOT auto-resume, and surfaces the manual Resume button.

---

## Self-Review

- **Spec coverage:** Multi-worker cancel -> Tasks 4 & 5; cooperative interruption -> Task 6.5; status overwrite guard -> Task 3; unified resumable list -> Task 2; manual-only crash recovery -> Task 6; frontend terminal handling & badges -> Task 7.
- **Placeholder scan:** No TBD/TODO markers; all steps specify exact files, interfaces, and verification commands.
- **Type consistency:** `RESUMABLE_STATES`, `CANCEL_CHANNEL`, `build_cancel_payload`, `parse_cancel_payload`, `should_keep_cancelled`, `handle_cancel_message`, `register_cancel_subscriber`, and `respect_cancel` match consistently across all tasks.
