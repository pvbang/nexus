# Spec — Batch 1: Orchestrator Honest Termination (A1 + A2)

**Date:** 2026-06-19 · **Branch:** `fix/orchestrator-termination-a1-a2`
**Source:** `docs/AUDIT_TASKS_2026-06-19.md` (root causes A1, A2)

## 1. Problem (Code-Anchored)

### A1 — Infinite Re-Scheduling That Ignores `STOP` Signals
- `nexus_orchestrator.py:1453-1469`: when the same assignment hash repeats `>= 3` times, the code only prepends a `[LOOP DETECTED]` warning and still returns a `TurnPlan(...)`, allowing the loop to continue indefinitely.
- `pipeline.py:1718-1728`: agent `FORCE-STOPPED` signals flow only into `situational_awareness` text and never reach termination logic.
- Real impact: task `4c05b7ff` re-scheduled identical work 7+ times after stop signals.

### A2 — Infinite "Blind 50%" Stall When Evaluator Parsing Fails
- `nexus_orchestrator.py:902-934`: JSON parse failure returns `EvaluationResult(progress_pct=50, is_complete=False)`. Escalation at `_EVAL_PARSE_FAIL_ESCALATE_AFTER = 3` only appends warning text without ever permitting termination.
- The stagnation guard in `termination.py` waits 15 flat turns before stepping in, wasting 7 turns (12→18) at a blind 50%.

## 2. Fix Philosophy
- When a subagent hits its stopping boundary, the orchestrator must honor it instead of re-scheduling indefinitely.
- **Honest handoff:** when steering breaks down, consolidate verified vs. open items and terminate cleanly rather than faking 50% progress.
- **Escalation ladder:** warn once to allow strategy change, then terminate honestly.

## 3. Surgical Design (2 Production Files + 1 Test File)

### 3.1 `termination.py` — Pure Termination Policy
```python
_EVAL_PARSE_FAIL_TERMINATE_AFTER = 5   # 5 consecutive parse failures -> honest terminate
_LOOP_REPEAT_TERMINATE_AT = 5          # 5 identical assignment repeats -> terminate

def should_terminate_for_loop(occurrences: int, has_force_stopped: bool) -> bool:
    """Return True when the pipeline is stuck in an unproductive loop:
      - occurrences >= 5 (warned at 3, still repeating), OR
      - occurrences >= 3 AND an agent was already FORCE-STOPPED (approach exhausted).
    """
    if occurrences >= _LOOP_REPEAT_TERMINATE_AT:
        return True
    if occurrences >= 3 and has_force_stopped:
        return True
    return False
```

Keep `_EVAL_PARSE_FAIL_ESCALATE_AFTER = 3` (warning) and add termination at streak 5.

### 3.2 `nexus_orchestrator.py`
- **A2 (parse failure):** streaks 3–4 keep warning behavior; `streak >= 5` returns `EvaluationResult(is_complete=True, progress_pct=<prev>)` with an honest handoff note in `missing_items` and consolidation instructions in `next_turn_focus`.
- **A1 (loop detection):** compute `has_force_stopped` inside `evaluate_turn` from `turn_result.agent_results` and store `self._force_stopped_by_task[task_id]`. In `plan_next_turn`, keep the warning at 3x, and return `None` when `should_terminate_for_loop(occurrences, has_force_stopped)` is True.

### 3.3 Why `pipeline.py` Stays Untouched
`evaluate_turn` already receives `turn_result` containing `agent_results`, so computing the force-stop flag inside the orchestrator minimizes surface area.

## 4. Safety & Verification
- Only 2 production files + 1 test file modified.
- `is_complete=True` on repeated parse failure represents an honest handoff with explicit `missing_items`, strictly better than an infinite 50% stall.
- TDD: test `should_terminate_for_loop` and parse-failure termination; keep `tests/test_orchestrator_completion.py` and `test_orchestration_fixes.py` green (baseline 34 passed).

## 5. Out of Scope
- Verification integrity (A3) → Batch 2; authorization guard (C2) → Batch 3.
