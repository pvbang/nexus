# Unify `/chat` Session Architecture

**Date:** 2026-06-16
**Branch:** `fix/chat-session-architecture`
**Status:** Design approved — implementing

## Context & Diagnosis

The `/chat` view exhibited several interrelated failures: reloading the page stuck on "processing" or lost state, opening multiple tabs caused state collisions, and chat history/events flickered or duplicated.

An audit across 4 subsystems confirmed **this is one architectural problem rather than isolated bugs**. `ChatPanel.tsx` (2,737 lines) had accumulated overlapping point patches (`AUDIT-BUG-8/9/17/19`, `FIX-POLL-LEAK`, `FLICKER-FIX`, `RT08-FIX`, `P0-FIX-2`, `P1-FIX-4`, `DEBATE-VIS-FIX`) where each patch introduced new races.

### Three Verified Root Causes

1. **Three overlapping event channels without real deduplication.** Legacy SSE + Chat WebSocket (`useResilientChat`) + DB polling (`useTaskPolling`) all pushed events into stores using incompatible IDs (`ws-evt-${Date.now()}` vs `poll-${seq}`). `getSseActiveSession()` (`executionStore.ts:215`) was dead code — never called to gate WebSocket events. Timestamp-window dedup (2s) broke whenever DB flushes lagged, while ~6 watchdogs raced each other.
2. **No backend single source of truth for `is_running`.** Derived from 3 diverging sources: `_running_tasks` (in-memory), `_completed_tasks` (LRU 200), and DB heartbeat (60s). Worse, a silent-death path (`except Exception: pass` in `task_runner.py`) swallowed errors persisting terminal events, leaving tasks stuck in `executing` forever.
3. **Zustand (per-tab memory) vs `localStorage` (shared across tabs) mismatch.** `persistTaskMapping`/`persistStage` (`persistence.ts:26,65`) keyed by `sessionId`, causing two tabs on the same session to clobber each other. `nexus_last_session` was overwritten by every tab, and message dedup keyed on `content+timestamp` duplicated messages when local and DB clocks drifted.

## Design Decisions

- **Event transport:** DB polling is the SINGLE source of truth for events; WebSocket acts strictly as a wake-up doorbell.
- **Multi-tab isolation:** Key persistence by `taskId` and fetch authoritative state from the backend per tab (no `BroadcastChannel`).
- **Mid-stream reload (F5):** Display a clean "processing" indicator and resume polling until completion rather than persisting high-frequency raw token deltas.

## Detailed Design

### Part 1: Unify Event Delivery
- **`useTaskPolling`** becomes the SOLE channel pushing events into `executionStore`/`processStore`, deduplicated monotonically by `(task_id, sequence)`.
- **`useResilientChat` (WS)** is downgraded to a lightweight wake-up signal (`task_started`, `has_update`/`event`, `stream_end`, `error`) that triggers immediate polling fetches, removing ~150 lines of duplicate routing in `handleWsChatEvent`.
- **Remove legacy SSE dead code** (`setSseActiveSession`, `getSseActiveSession`, `abortRef`, `tabSwitchAbortRef`, SSE stuck watchdogs).
- **Consolidate watchdogs:** `/sessions/{id}/state` is the single liveness source; polling stops cleanly on DB terminal events.

### Part 2: Backend Single Source of Truth for `is_running`
`/sessions/{id}/state` resolves `is_running` in strict priority (DB wins conflicts):
1. DB contains a terminal event (`task_completed`/`failed`/`cancelled`) for the latest task → `is_running=false`.
2. No terminal event and `_running_tasks` holds the active task → `is_running=true`.
3. Empty memory + DB status `executing` → heartbeat freshness fallback (~90–120s), logging clearly when silent death is suspected.

**Fix silent death (CRITICAL):** Separate terminal-event persistence into a dedicated retried operation independent of WS broadcast; every terminated task (including crash/OOM/cancel) writes a terminal `task_events` row. Add a backend watchdog marking expired `executing` tasks `failed` with a resumable `task_failed` event.

### Part 3: Multi-Tab State & Persistence
`localStorage` is an initialization hint only, never a source of truth:
- Key `persistTaskMapping`/`persistStage` by `taskId` (`{ taskId -> { sessionId, stage, updatedAt } }`); store per-tab `taskId` in `sessionStorage`.
- URL `sessionId` always wins over `nexus_last_session`.
- Deduplicate messages by DB UUID (`id`) and client `request_id` (matching backend `_processed_request_ids`), removing timestamp dependence.
- Scope polling strictly to each tab's active `currentSessionId`.

### Part 4: Render Layer
- Stabilize React keys (`event.id`, `round.round + agent_name`; remove `idx`/`Date.now()`/`Math.random()`).
- Use `executionStore` as the single event render source hydrated from `/tasks/{id}/events` (`metadata.execution_events` as fallback only).
- Clear `streamingContent` synchronously right before `addMessage` to eliminate the 50ms double-text flash.

## Acceptance Criteria
1. Reloading during an active task shows a clean processing state, continues polling, renders the final message, and never stalls.
2. Reloading a completed session renders full messages and debate/process history without flicker.
3. Two tabs on the same session never overwrite each other's stage/task state.
4. Two tabs on different sessions retain independent sessions across reloads.
5. Zero duplicate messages after reload.
6. Backend restarts recover cleanly within the watchdog threshold.
7. Crashed/OOM tasks always persist a terminal DB event so polling stops.

## Target File Scope
- **Frontend:** `ChatPanel.tsx`, `useResilientChat.ts`, `useTaskPolling.ts`, `useWebSocket.ts`, `executionStore.ts`, `sessionStore.ts`, `process/persistence.ts`, `ExecutionTracePanel.tsx`, `LiveDebateStream.tsx`, `UnifiedProcessPanel.tsx`.
- **Backend:** `app/api/v1/endpoints/session_state.py`, `app/core/task_runner.py`, `app/api/ws.py`, `app/api/v1/endpoints/chat.py`.
