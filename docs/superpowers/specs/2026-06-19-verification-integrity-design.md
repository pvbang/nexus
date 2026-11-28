# Spec — Batch 2: Verification Integrity (A3)

**Date:** 2026-06-19 · **Branch:** `fix/verification-integrity-a3`
**Source:** `docs/AUDIT_TASKS_2026-06-19.md` (A3, B13/B14, R2-3/6/7/8/10)

## 1. Problem (Code-Anchored)
Nexus already contains mechanisms to detect verification theater, but they only **inject advisory context or discount trust** — they never **block completion**:
- `tautology_prober.probe_scan` confirms at runtime that a check is self-cancelling (invariant under randomized inputs), yet `pipeline.py:561` merely appends `build_suspect_context` into `ledger_context` for the LLM evaluator, which can still mark the task complete.
- `_postprocess_evaluation` (`pipeline.py:1505-1549`) is the sole deterministic completion gate, and only vetoes when `verification_blocks_completion(claims_failed)` fires. It does NOT block when:
  (a) a runtime-confirmed tautology exists in the workspace, or
  (b) completion relies solely on self-attested verdicts with no independent re-execution.

Real incident: task `33ddfc0c` reported `"complete / 32-32 PASS"` even though the closure check was a tautology and the author self-graded its own validation suite.

## 2. Fix Philosophy
- **Independent verifier:** A self-attested `"PASS"` is not evidence; an isolated critic agent must re-execute and verify.
- **Evidence before assertions:** Completion relying on unverified self-attested verdicts is blocked until an independent critic runs.
- **Confirmed tautology = hard veto:** A runtime-confirmed self-cancelling check voids the `"PASS"` verdict on par with `claims_failed`.

## 3. Surgical Design

### 3.1 `tautology_detector.py` — Pure Helpers (No I/O)
```python
def count_confirmed_tautologies(scans: dict[str, ScanResult]) -> int:
    """Count suspects runtime-confirmed by the prober (confirmed == 'confirmed')."""

def confirmed_tautology_lines(scans, limit=5) -> list[str]:
    """Return ['path:line — name', ...] for confirmed tautologies to record in missing_items."""
```

### 3.2 `ledger_verifier.py` — Pure Gate for Self-Attested Verdicts Without Critic
```python
def completion_needs_independent_review(
    is_complete: bool,
    self_attested_recent: int,
    independent_review_recent: bool,
) -> bool:
    """Return True when the LLM wants to complete, recent turns contain self-attested verdicts,
    and no independent critic re-run has occurred yet."""
```

### 3.3 `pipeline.py::_postprocess_evaluation` — Wire Both Blockers
- Pass `tautology_scans` and `independent_review_recent` into `_postprocess_evaluation`.
- Add two deterministic veto branches matching the existing `claims_failed` pattern:
  1. `count_confirmed_tautologies(scans) > 0` and `is_complete`: set `is_complete=False`, append `"Self-cancelling check(s) PROVEN by re-execution (verify nothing): {lines}. Fix the check + re-derive independently before completing."` to `missing_items`, and steer `next_turn_focus` to the critic.
  2. `completion_needs_independent_review(...)`: block for 1 turn, steer `next_turn_focus` to `"[INDEPENDENT REVIEW REQUIRED] A DIFFERENT agent must re-execute/re-derive the self-attested numbers and try to REFUTE them before this task may complete."`, and ensure `evaluation.next_assignments` includes an `agent_role="critic"` entry.

### 3.4 Tracking Recent Independent Review
A turn counts as an independent review if `agent_results` includes an executed `critic` (or QA/review) role across `state.turns_completed[-N:]`. Passed as a precomputed boolean to keep `ledger_verifier` pure.

### 3.5 Consensus-Skip (A4) Left Untouched
`turn_executor.py:559` consensus-skip remains a valid cost optimization for disjoint work; enforcing independent review at the completion gate is the safer, higher-leverage control point.

## 4. Safety & Verification
- 3 production files + 1 test file; zero unrelated refactoring.
- TDD: unit-test `count_confirmed_tautologies`, `completion_needs_independent_review`, and both `_postprocess_evaluation` veto branches.
- Full test suite green (baseline 508 passed). False-positive risk is minimized by blocking only on `confirmed == "confirmed"`, never `"suspected"`.

## 5. Out of Scope
- Authorization gate (C2) → Batch 3.
