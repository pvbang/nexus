# Spec — A7: `GOAL_ANCHOR` Must Carry Measurable Success Criteria, Not Echo the Prompt

**Date:** 2026-06-19 · **Branch:** `fix/goal-anchor-measurable-a7`
**Source:** `docs/AUDIT_TASKS_2026-06-19.md` (A7)

## 1. Problem (Code-Anchored)
`pipeline.py:285` (non-resume path) builds `GOAL_ANCHOR` via:
```python
f"SUCCESS WHEN: {str(plan_data.get('success_criteria', plan_data.get('intent_analysis', message[:100])))[:200]}"
```

Because `plan_data` has no top-level `success_criteria` key (only per-assignment criteria in `prompts.py:419`), it falls back to `intent_analysis` and ultimately truncates `message[:100]`. Consequently, `GOAL_ANCHOR` merely echoes the prompt rather than defining measurable completion criteria — driving "completion theater" because the orchestrator has no concrete verification bar.

**Key insight:** The planning prompt already asks the LLM to produce measurable criteria in `deliverable_contract.definition_of_done` and `artifacts[].verify`, but `GOAL_ANCHOR` never wired them in. This is a wiring bug, not a missing feature.

## 2. Fix Philosophy (Goal-Driven Execution)
Strong, verifiable success criteria enable reliable autonomous loops. `GOAL_ANCHOR` (read on every turn and resume) must carry the derived measurable contract whenever available instead of parroting the raw user prompt.

## 3. Surgical Design

### 3.1 `nexus_orchestrator.py` — `derive_success_criteria`
```python
def derive_success_criteria(plan_data: dict) -> str:
    """Derive measurable success criteria from deliverable_contract with safe fallback.
    Priority: definition_of_done + per-artifact (what — verify).
    Fallback: intent_analysis. If absent, return '' (NEVER echo raw user message)."""
```

Returning an empty string when no measurable criteria exist allows the caller to state that honestly instead of pretending the prompt is a criterion.

### 3.2 `pipeline.py:282-286` — Wire Helper
```python
_success = derive_success_criteria(plan_data)
_goal_anchor = (
    "🎯 GOAL ANCHOR (NEVER deviate from this):\n"
    f"USER ASKED: {message[:200]}\n"
    + (f"SUCCESS WHEN: {_success[:400]}\n" if _success
       else "SUCCESS WHEN: (no measurable criteria derived — verify against USER ASKED above)\n")
)
```

### 3.3 Persistence & Resume
- Persist derived `success_criteria` on `ExecutionState` and in task checkpoints so resume paths and downstream report generators read one canonical source.
- On resume, keep the on-disk `GOAL_ANCHOR.txt` intact while hydrating `success_criteria` from the checkpoint.

## 4. Verification
- TDD: unit-test `derive_success_criteria` across full contract, intent-only, empty, and missing-verify artifact cases; integration-test `GOAL_ANCHOR.txt` content for both contract-present and honest fallback paths.
- Full test suite green (baseline 604), zero regressions.

## 5. Out of Scope
- Prompt tuning to make LLMs emit richer contracts is out of scope; this spec guarantees that emitted measurable criteria are faithfully wired into `GOAL_ANCHOR`.
