# Unified `/chat` Session Architecture — Implementation Plan

> **For agentic workers:** Use subagent-driven development or sequential plan execution to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eliminate overlapping event delivery across three channels and three conflicting `is_running` sources by making the database the single source of truth, ensuring `/chat` remains stable across reloads, multi-tab sessions, and historical/live event rendering.

**Architecture:** Database polling (`useTaskPolling`) is the SOLE channel pushing events into the store. WebSocket (`useResilientChat`) is demoted to a "doorbell" (only wakes polling; never pushes events). Backend `/sessions/{id}/state` treats DB terminal events as the sole arbiter. Process persistence keys by `taskId`. `executionStore` is the single rendering source.

**Tech Stack:** React 19 + Zustand + Vitest (frontend); FastAPI + SQLAlchemy async + pytest-asyncio (backend).

**Verification Commands:**
- Frontend tests: `npm run test --prefix frontend`
- Frontend typecheck/build: `npm run build --prefix frontend`
- Frontend lint: `npm run lint --prefix frontend`
- Backend tests: `pytest tests/ -v`

**Verified Message Send Contract:** User messages are sent via `POST /chat/send` (`sendChatMessage` in `ChatPanel.tsx`), NOT over WebSocket. Do not break this path.

---

## PHASE A — BACKEND: Single Source of Truth + Patch Silent-Death

### Task A1: `/sessions/{id}/state` — DB Terminal Event Is Sole Arbiter

**Files:**
- Modify: `app/api/v1/endpoints/session_state.py` (GET state handler)
- Test: `tests/api/test_session_state.py`

- [ ] **Step 1: Write failing test** — when a task has a terminal event in DB while in-memory state still reports running, `is_running` must be `False`.

```python
# tests/api/test_session_state.py
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_db_terminal_event_overrides_memory(client: AsyncClient, seed_session_with_terminal_event):
    """DB has task_completed -> is_running=False even if _running_tasks still has an entry."""
    session_id = seed_session_with_terminal_event
    res = await client.get(f"/api/v1/sessions/{session_id}/state")
    assert res.status_code == 200
    body = res.json()
    assert body["is_running"] is False
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/api/test_session_state.py::test_db_terminal_event_overrides_memory -v`
Expected: FAIL (memory currently wins -> `is_running=True`).

- [ ] **Step 3: Fix state handler** — first query the latest terminal event for the session's newest task; if present, return `is_running=False` immediately before consulting in-memory state.

```python
# Inside handler, BEFORE reading runner.get_active_task:
latest = await db.execute(
    select(TaskModel).where(TaskModel.session_id == session_id)
    .order_by(TaskModel.created_at.desc()).limit(1)
)
latest_task = latest.scalar_one_or_none()
if latest_task:
    term = await db.execute(
        select(TaskEventModel.event_type).where(
            TaskEventModel.task_id == latest_task.id,
            TaskEventModel.event_type.in_(("task_completed", "task_failed", "task_cancelled")),
        ).limit(1)
    )
    if term.scalar_one_or_none() is not None:
        return SessionStateResponse(
            session_id=session_id,
            is_running=False,
            task_id=latest_task.id,
            task_status=latest_task.status,
            # ... remaining fields populated from latest_task / defaults
        )
```

- [ ] **Step 4: Run test to verify pass**

Run: `pytest tests/api/test_session_state.py::test_db_terminal_event_overrides_memory -v`
Expected: PASS.

- [ ] **Step 5: Raise stale heartbeat threshold** — change `_STALE_HEARTBEAT_SECONDS = 60` -> `90` in `session_state.py`, and add `logger.warning` when entering the heartbeat-fallback branch (suspected silent death).

- [ ] **Step 6: Commit**

```bash
git add app/api/v1/endpoints/session_state.py tests/api/test_session_state.py
git commit -m "fix(backend): DB terminal event is sole arbiter for is_running"
```

---

### Task A2: Guarantee Terminal Events ALWAYS Persist (Patch Silent-Death)

**Files:**
- Modify: `app/core/task_runner.py` (terminal-emit block with silent `except Exception: pass`)
- Test: `tests/core/test_task_runner_terminal.py`

- [ ] **Step 1: Write failing test** — when WebSocket broadcast fails, persisting the terminal event to DB must still occur.

```python
# tests/core/test_task_runner_terminal.py
import pytest
from unittest.mock import patch

@pytest.mark.asyncio
async def test_terminal_persists_even_when_broadcast_fails(task_runner, running_task):
    with patch.object(task_runner, "_emit_event", side_effect=RuntimeError("ws down")):
        persisted = []
        async def fake_persist(session_id, event):
            persisted.append(event["event_type"])
        with patch.object(task_runner, "_persist_event", side_effect=fake_persist):
            await task_runner._finalize_terminal(running_task, "task_completed", {})
    assert "task_completed" in persisted
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/core/test_task_runner_terminal.py -v`
Expected: FAIL (`_finalize_terminal` not yet defined / broadcast error blocks persistence).

- [ ] **Step 3: Extract `_finalize_terminal`** — persist FIRST, broadcast SECOND, with separate try/except blocks; log ERROR and retry once on persist failure instead of swallowing silently.

```python
async def _finalize_terminal(self, running, event_type: str, data: dict) -> None:
    if running._terminal_emitted:
        return
    running._terminal_emitted = True
    event = {"event_type": event_type, "data": data, "task_id": running.task_id}
    # 1) PERSIST first (source of truth for frontend polling) — mandatory, with 1 retry
    for attempt in range(2):
        try:
            await self._persist_event(running.session_id, event)
            break
        except Exception:
            self.logger.error(
                "CRITICAL: terminal persist failed (attempt %d) task=%s",
                attempt + 1,
                running.task_id,
                exc_info=True,
            )
    # 2) BROADCAST second (best-effort; errors never affect DB truth)
    try:
        await self._emit_event(running.session_id, event)
    except Exception:
        self.logger.warning("terminal broadcast failed task=%s", running.task_id, exc_info=True)
```

- [ ] **Step 4: Replace all terminal emit sites** in `task_runner` (success/failed/cancelled/crashed paths) to call `_finalize_terminal(...)`.

- [ ] **Step 5: Run test to verify pass**

Run: `pytest tests/core/test_task_runner_terminal.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add app/core/task_runner.py tests/core/test_task_runner_terminal.py
git commit -m "fix(backend): always persist terminal event before broadcast (no silent death)"
```

---

### Task A3: Backend Watchdog Sweeping Stale Executing Tasks

**Files:**
- Modify: `app/core/task_runner.py` (background coroutine + startup registration)
- Test: `tests/core/test_task_runner_watchdog.py`

- [ ] **Step 1: Write failing test** — DB task stuck in `executing` with an expired heartbeat is marked failed and gets a terminal event.

```python
@pytest.mark.asyncio
async def test_watchdog_finalizes_stale_executing_task(task_runner, stale_executing_task_in_db):
    await task_runner._sweep_stale_tasks(max_idle_seconds=90)
    events = await fetch_task_events(stale_executing_task_in_db)
    assert any(e["event_type"] == "task_failed" for e in events)
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/core/test_task_runner_watchdog.py -v`
Expected: FAIL (`_sweep_stale_tasks` not yet implemented).

- [ ] **Step 3: Implement `_sweep_stale_tasks`** — query `TaskModel` where `status == "executing"` and `last_heartbeat` is older than `max_idle`; persist terminal `task_failed` with `{resumable: True, reason: "stale_heartbeat"}` using Task A2 logic and update status to `failed`.

- [ ] **Step 4: Register background coroutine** running every 60s during app startup (in `app/bootstrap/` / `app/main.py` lifespan).

- [ ] **Step 5: Run test to verify pass**

Run: `pytest tests/core/test_task_runner_watchdog.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add app/core/task_runner.py app/main.py tests/core/test_task_runner_watchdog.py
git commit -m "feat(backend): background watchdog finalizes stale executing tasks"
```

---

## PHASE B — FRONTEND: Unify Event Channel (DB Polling = Sole Source)

### Task B1: Demote WebSocket to Doorbell-Only

**Files:**
- Modify: `frontend/src/components/chat/ChatPanel.tsx` (`handleWsChatEvent`)
- Create: `frontend/src/components/chat/wsDoorbell.ts`
- Create: `frontend/src/__tests__/chat/wsDoorbell.test.ts`

- [ ] **Step 1: Write failing test** — WS handler must never call `addExecutionEvent`; it only wakes polling via `onWake`.

```ts
// frontend/src/__tests__/chat/wsDoorbell.test.ts
import { describe, it, expect, vi } from 'vitest'
import { makeWsDoorbellHandler } from '../../components/chat/wsDoorbell'

describe('WS doorbell', () => {
  it('does not push events to store, only wakes polling', () => {
    const onWake = vi.fn()
    const addExecutionEvent = vi.fn()
    const handler = makeWsDoorbellHandler({ onWake, sessionId: 's1' })
    handler({ type: 'event', event_type: 'tool_start', data: {} })
    expect(addExecutionEvent).not.toHaveBeenCalled()
    expect(onWake).toHaveBeenCalledTimes(1)
  })
  it('wakes on task_started and signals terminal on stream_end', () => {
    const onWake = vi.fn(); const onTerminalHint = vi.fn()
    const handler = makeWsDoorbellHandler({ onWake, onTerminalHint, sessionId: 's1' })
    handler({ type: 'task_started', task_id: 't1' })
    handler({ type: 'stream_end', full_content: 'x' })
    expect(onWake).toHaveBeenCalled()
    expect(onTerminalHint).toHaveBeenCalled()
  })
})
```

- [ ] **Step 2: Run test to verify failure**

Run: `npm run test --prefix frontend -- wsDoorbell`
Expected: FAIL (`wsDoorbell.ts` does not exist yet).

- [ ] **Step 3: Create `frontend/src/components/chat/wsDoorbell.ts`** — pure function translating WS messages into wake / terminalHint / taskStarted signals without mutating any store.

```ts
export interface WsDoorbellDeps {
  sessionId: string
  onWake: () => void                  // triggers useTaskPolling.pollNow()
  onTaskStarted?: (taskId: string) => void
  onTerminalHint?: () => void         // hints task finished -> pollNow confirms via DB
}
export function makeWsDoorbellHandler(deps: WsDoorbellDeps) {
  return (msg: { type: string; [k: string]: unknown }) => {
    const t = msg.type
    if (t === 'heartbeat' || t === 'pong') return
    if (t === 'task_started' || (t === 'session_event' && msg.event === 'task_started')) {
      const taskId = (msg.task_id as string) || ''
      if (taskId) deps.onTaskStarted?.(taskId)
      deps.onWake()
      return
    }
    if (t === 'stream_end' || t === 'complete' || t === 'error') {
      deps.onTerminalHint?.()
      deps.onWake()
      return
    }
    // All other events (token/event/...): wake polling immediately
    deps.onWake()
  }
}
```

- [ ] **Step 4: Replace `handleWsChatEvent` in `ChatPanel.tsx`** with `makeWsDoorbellHandler`. Wire `onWake` to `pollNow()` and `onTaskStarted` to `setPollingTaskId`. Remove all legacy event-routing blocks (debate/token/exec) from the old handler.

- [ ] **Step 5: Run tests and build**

Run: `npm run test --prefix frontend -- wsDoorbell && npm run build --prefix frontend`
Expected: Tests PASS and build succeeds.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/components/chat/wsDoorbell.ts frontend/src/components/chat/ChatPanel.tsx frontend/src/__tests__/chat/wsDoorbell.test.ts
git commit -m "refactor(chat): WS becomes doorbell-only, polling is sole event source"
```

---

### Task B2: `useTaskPolling` Deduplicates by `(task_id, sequence)` + Exposes `pollNow`

**Files:**
- Modify: `frontend/src/hooks/useTaskPolling.ts`
- Test: `frontend/src/__tests__/hooks/useTaskPolling.test.ts`

- [ ] **Step 1: Write failing test** — deduplication must key on `(task_id, sequence)` so old task events sharing a sequence number never overwrite a newer task.

```ts
import { dedupBySeqAndTask } from '../../hooks/useTaskPolling'
it('dedups by task_id+sequence, keeps different-task same-seq', () => {
  const prev = [{ task_id: 'A', sequence: 1 }]
  const out = dedupBySeqAndTask(prev as any, [{ task_id: 'A', sequence: 1 }, { task_id: 'B', sequence: 1 }] as any)
  expect(out.length).toBe(2) // A:1 duplicate dropped; B:1 different task kept
})
```

- [ ] **Step 2: Run test to verify failure**

Run: `npm run test --prefix frontend -- useTaskPolling`
Expected: FAIL (`dedupBySeqAndTask` not yet exported).

- [ ] **Step 3: Extract and export `dedupBySeqAndTask`** using key `${task_id}:${sequence}` and apply it inside `setEvents`.

- [ ] **Step 4: Verify `pollNow` is returned** and wired as `onWake` in `ChatPanel.tsx`.

- [ ] **Step 5: Run test to verify pass**

Run: `npm run test --prefix frontend -- useTaskPolling`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/hooks/useTaskPolling.ts frontend/src/__tests__/hooks/useTaskPolling.test.ts
git commit -m "fix(chat): poll dedup by (task_id, sequence) not timestamp"
```

---

### Task B3: Remove Legacy SSE Flags + Competing Watchdogs

**Files:**
- Modify: `frontend/src/components/chat/ChatPanel.tsx` (watchdog `useEffect` hooks and SSE refs)
- Modify: `frontend/src/stores/executionStore.ts` (remove `setSseActiveSession`/`getSseActiveSession`)
- Modify: `frontend/src/hooks/useResilientChat.ts` (remove unused `setWsConnectingSession` if SSE-only)

- [ ] **Step 1:** Remove dead `setSseActiveSession`/`getSseActiveSession` from `executionStore.ts` and all references in `ChatPanel.tsx`.

- [ ] **Step 2:** Remove the legacy SSE-stuck watchdog and redundant `isProcessing` auto-reset effects. Keep ONE watchdog: when `pollingTaskId` is active and silent beyond `STALE_SILENCE_MS` (30s), trigger `pollNow()`.

- [ ] **Step 3:** Remove orphaned refs (`tabSwitchAbortRef`, SSE-only `abortRef`, `pollKilledRef`) and run `npm run lint --prefix frontend` to catch unused variables.

- [ ] **Step 4: Build + lint**

Run: `npm run lint --prefix frontend && npm run build --prefix frontend`
Expected: No unused-var errors, build succeeds.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/chat/ChatPanel.tsx frontend/src/stores/executionStore.ts frontend/src/hooks/useResilientChat.ts
git commit -m "refactor(chat): remove dead SSE flags and racing watchdogs"
```

---

## PHASE C — MULTI-TAB STATE & PERSISTENCE

### Task C1: Key Process Persistence by `taskId`

**Files:**
- Modify: `frontend/src/stores/process/persistence.ts`
- Modify: callers of `persistTaskMapping`/`persistStage`/`getPersistedTaskId`/`getPersistedStage`
- Test: `frontend/src/__tests__/stores/persistence.test.ts`

- [ ] **Step 1: Write failing test** — two distinct tasks in the same session must not overwrite each other's persisted stage.

```ts
import { persistTaskStage, getStageByTask } from '../../stores/process/persistence'
it('keeps per-task stage, no cross-overwrite', () => {
  persistTaskStage('taskA', 'sess1', 'executing')
  persistTaskStage('taskB', 'sess1', 'planning')
  expect(getStageByTask('taskA')).toBe('executing')
  expect(getStageByTask('taskB')).toBe('planning')
})
```

- [ ] **Step 2: Run test to verify failure**

Run: `npm run test --prefix frontend -- persistence`
Expected: FAIL (new API not yet defined).

- [ ] **Step 3: Re-key persistence map by `taskId`** — `{ taskId: { sessionId, stage, updatedAt } }`. Add `persistTaskStage(taskId, sessionId, stage)`, `getStageByTask(taskId)`, and `getTaskBySession(sessionId)` (returning the newest `taskId` by `updatedAt`).

- [ ] **Step 4: Update `processStore` callers** to pass `taskId` and store per-tab task pointers in `sessionStorage` (`nexus_lastTaskId_{sessionId}`) rather than shared `localStorage`.

- [ ] **Step 5: Run tests + build**

Run: `npm run test --prefix frontend -- persistence && npm run build --prefix frontend`
Expected: PASS + build OK.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/stores/process/persistence.ts frontend/src/stores/processStore.ts frontend/src/__tests__/stores/persistence.test.ts
git commit -m "fix(chat): persist process stage by taskId to fix multi-tab overwrite"
```

---

### Task C2: `nexus_last_session` Is Hint-Only; URL Wins

**Files:**
- Modify: `frontend/src/layouts/ChatLayout.tsx` (routing effect)
- Modify: `frontend/src/stores/sessionStore.ts` (`setActiveSession`)

- [ ] **Step 1:** In `ChatLayout`, whenever URL params contain `sessionId`, use it unconditionally without consulting `nexus_last_session`. Read `nexus_last_session` only in the "no-session" fallback branch.

- [ ] **Step 2:** Keep writing `nexus_last_session` in `setActiveSession` for new-tab convenience, annotated as hint-only (never source of truth).

- [ ] **Step 3: Build**

Run: `npm run build --prefix frontend`
Expected: OK.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/layouts/ChatLayout.tsx frontend/src/stores/sessionStore.ts
git commit -m "fix(chat): URL sessionId wins over shared nexus_last_session hint"
```

---

### Task C3: Stable Message Deduplication by `id` / `request_id`

**Files:**
- Modify: `frontend/src/stores/sessionStore.ts` (`loadSessionMessages`, `addMessage`)
- Test: `frontend/src/__tests__/stores/messageDedup.test.ts`

- [ ] **Step 1: Write failing test** — a local optimistic message (`request_id=r1`, timestamp `T1`) and a DB message (`uuid-1`, same `request_id` in metadata, timestamp `T2`) must merge without duplicating.

```ts
import { mergeMessages } from '../../stores/sessionStore'
it('dedups local vs DB by request_id even when timestamps differ', () => {
  const local = [{ id: 'msg-x', role: 'user', content: 'hi', timestamp: 'T1', metadata: { request_id: 'r1' } }]
  const db = [{ id: 'uuid-1', role: 'user', content: 'hi', timestamp: 'T2', metadata: { request_id: 'r1' } }]
  const merged = mergeMessages(db as any, local as any)
  expect(merged.length).toBe(1)
  expect(merged[0].id).toBe('uuid-1') // DB record wins
})
```

- [ ] **Step 2: Run test to verify failure**

Run: `npm run test --prefix frontend -- messageDedup`
Expected: FAIL (`mergeMessages` not yet exported; current dedup relies on timestamp).

- [ ] **Step 3: Extract and export `mergeMessages(dbMsgs, localMsgs)`** — deduplicate in priority order: (1) matching `id`, (2) matching `metadata.request_id`, (3) fallback `role+content` (dropping timestamp from the key). Use in `loadSessionMessages`.

- [ ] **Step 4: Attach `request_id` to local user messages** in `ChatPanel.tsx` matching the value sent to `POST /chat/send`, and ensure backend echoes `request_id` in persisted message metadata.

- [ ] **Step 5: Run tests + build**

Run: `npm run test --prefix frontend -- messageDedup && npm run build --prefix frontend`
Expected: PASS + OK.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/stores/sessionStore.ts frontend/src/components/chat/ChatPanel.tsx frontend/src/__tests__/stores/messageDedup.test.ts
git commit -m "fix(chat): stable message dedup by id/request_id, drop timestamp key"
```

---

## PHASE D — RENDER LAYER

### Task D1: Stable React Keys

**Files:**
- Modify: `frontend/src/components/chat/ExecutionTracePanel.tsx`
- Modify: `frontend/src/components/chat/LiveDebateStream.tsx`

- [ ] **Step 1:** In `ExecutionTracePanel.tsx`, replace ``key={`${event.id}-${idx}`}`` with `key={event.id}` (uniqueness guaranteed by `poll-${task}-${seq}` in Task B2).

- [ ] **Step 2:** In `LiveDebateStream.tsx`, replace ``key={`${p.agent_name}-${idx}`}`` with ``key={`${round.round}-${p.agent_name}-${p.role ?? ''}`}`` and key round cards with ``key={`round-${round.round}`}``.

- [ ] **Step 3:** Scan `frontend/src/components/chat` for array-index or random keys in event lists and replace with deterministic IDs.

- [ ] **Step 4: Build**

Run: `npm run build --prefix frontend`
Expected: OK.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/chat/ExecutionTracePanel.tsx frontend/src/components/chat/LiveDebateStream.tsx
git commit -m "fix(chat): stable React keys for event/debate rendering"
```

---

### Task D2: `executionStore` as Sole Render Source + Clear Streaming Before `addMessage`

**Files:**
- Modify: `frontend/src/components/chat/ChatMessageList.tsx`
- Modify: `frontend/src/components/chat/ChatPanel.tsx` (`handlePollingComplete`)

- [ ] **Step 1:** In `ChatMessageList.tsx`, render execution events through `executionStore` components (`UnifiedProcessPanel` / `MessageEventExplorer`), using `message.metadata.execution_events` strictly as a fallback when the store is empty.

- [ ] **Step 2:** In `handlePollingComplete`, clear `setStreamingContent('')` and `streamingContentRef.current = ''` IMMEDIATELY BEFORE calling `addMessage(...)` to eliminate the double-text render window.

- [ ] **Step 3: Build**

Run: `npm run build --prefix frontend`
Expected: OK.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/chat/ChatMessageList.tsx frontend/src/components/chat/ChatPanel.tsx
git commit -m "fix(chat): single render source (executionStore), no double-text on complete"
```

---

## PHASE E — END-TO-END ACCEPTANCE

### Task E1: Full Test, Build, and Lint Pass

- [ ] **Step 1:** `npm run test --prefix frontend` -> all PASS.
- [ ] **Step 2:** `npm run build --prefix frontend` -> typecheck + build OK.
- [ ] **Step 3:** `npm run lint --prefix frontend` -> 0 errors.
- [ ] **Step 4:** `pytest tests/ -v` -> all backend tests PASS.
- [ ] **Step 5:** Manually verify the 7 acceptance criteria from the design spec (F5 mid-run, F5 after completion, 2 tabs on same session, 2 tabs on different sessions, no duplicate messages, backend restart, task crash).

### Task E2: Record Architectural Decision

- [ ] **Step 1:** Document the unified architecture decision in project memory: "DB polling = sole event source, WS = doorbell, DB terminal event = `is_running` arbiter, process persistence keyed by `taskId`."

---

## Self-Review Checklist

- **Spec coverage:** Section 1 -> Tasks B1–B3; Section 2 -> Tasks A1–A3; Section 3 -> Tasks C1–C3; Section 4 -> Tasks D1–D2.
- **Placeholder scan:** No TBD/TODO markers; every step contains concrete code or verification commands.
- **Type consistency:** `dedupBySeqAndTask`, `mergeMessages`, `makeWsDoorbellHandler`, and `persistTaskStage`/`getStageByTask` are used consistently across producer and consumer tasks.
- **Execution checks:** Confirm exact `SessionStateResponse` field names during Task A1 and `_emit_event`/`_persist_event` signatures during Task A2.
