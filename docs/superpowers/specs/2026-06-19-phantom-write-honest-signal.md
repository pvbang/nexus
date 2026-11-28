# Spec — A5: Phantom `write_file` Must Not Report Silent Success

**Date:** 2026-06-19 · **Branch:** `fix/phantom-write-honest-a5`
**Source:** `docs/AUDIT_TASKS_2026-06-19.md` (A5) + workspace path consistency notes

## 1. Problem (Reproduced)
When `current_task_id` and `current_parent_task_id` contextvars are empty (e.g., async context propagation failure inside Docker), `get_task_workspace()` silently falls back to `WORKSPACE_DIR/_unscoped`, and `handle_write_file` still returns `success: True`. Both the agent and LLM believe the file landed in the task workspace while it actually wrote into `_unscoped` ("phantom write"). Server logs emit warnings, but tool output stays silent.

## 2. Fix Philosophy (Faithful Outcome Reporting)
A file-writing tool that cannot confirm it wrote to the active task workspace MUST surface that explicitly in its tool output. Do not switch to hard `success: False` (the file was written, and failing hard would break callers and induce retry loops) — surface an honest warning consistent with A6.

## 3. Surgical Design

### 3.1 `filesystem.py` — Return Fallback Flag
Extract `resolve_task_workspace() -> tuple[Path, bool]`, where the boolean indicates `unscoped_fallback` (`True` when falling back to `_unscoped` due to missing task context and discovery). Preserve `get_task_workspace() -> Path` as `return resolve_task_workspace()[0]` so all 19 existing callers remain unchanged.

### 3.2 `handle_write_file` — Surface Warning on Fallback
Use `resolve_task_workspace()`. When `unscoped_fallback` is True:
- Still write the file and return `success: True`.
- Append warning text to output: `"⚠ WORKSPACE FALLBACK: no task context — wrote to `_unscoped/`, NOT the task workspace. This usually means context propagation failed; the file may not appear where the task expects it."`
- Set `data["unscoped_fallback"] = True` for structured callers and telemetry.

## 4. Verification
- TDD: test `handle_write_file` with empty contextvars (assert warning + `data["unscoped_fallback"] is True`) vs populated contextvars (no warning); test all 3 branches of `resolve_task_workspace`.
- Full test suite green (baseline 644) with zero regressions.
- Note on scope honesty: this fixes silent reporting of phantom writes; diagnosing Docker-specific async contextvar drops requires container-level investigation separately.

## 5. Out of Scope
- Root-cause async context propagation inside container runtimes.
- IPv6 parsing and `GoalComplianceChecker` enhancements.
