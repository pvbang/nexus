# Spec — A6: `audit_log` Must Not Bless an Evidence-Less Finding

**Date:** 2026-06-19 · **Branch:** `fix/audit-evidence-gate-a6`
**Source:** `docs/AUDIT_TASKS_2026-06-19.md` (A6)

## 1. Problem (Code-Anchored — Plus False-Alarm Correction)

`app/mcp/tools/audit_log.py::_audit_log` **always** returns `tool_result(success=True, ...)` regardless of whether `evidence` is provided (`evidence` is optional and not enforced by the schema). An agent can log a material finding (`severity=critical`) without any evidence, and:
- The tool reports `"Audit transaction logged"` with `success=True`.
- `log_audit_transaction` writes to `ACTIVITY.md` while silently omitting the `**Evidence**:` block — leaving no signal that the claim is unsubstantiated.

As a result, the audit trail looks complete while containing empty claims (audit-layer self-attestation, closely related to A3), even though ROE mandates logging every action via `audit_log`.

**Correction:** An earlier investigation claimed A6 was an "async race where success returns before activity logging finishes." That is incorrect: `_audit_log` fully awaits `al.log_audit_transaction(...)` before returning. The real root cause is evidence-less success above.

## 2. Fix Philosophy (Evidence Before Assertions)

Any audit transaction asserting a material finding (`severity in {"critical", "high", "medium"}` or `category == "exploit"`) MUST include evidence. Neutral recon actions (`info`, `low`, or no severity — e.g., `dns_lookup`, `port_scan`) do not require extra evidence because the action itself is the record.

When a material finding lacks evidence, do NOT hard-block (since `audit_log` is mandatory on every action, hard-blocking would push agents into retry loops). Instead, surface the gap transparently:
- Write to `ACTIVITY.md` with an explicit badge: `"⚠ UNSUBSTANTIATED — no evidence provided"`.
- Return `success=True` (preserving the audit trail) while emitting a clear warning instructing the agent to re-log with `evidence=` to substantiate the finding.

## 3. Surgical Design

### 3.1 `audit_log.py` — Pure Helper
```python
_EVIDENCE_REQUIRED_SEVERITIES = {"critical", "high", "medium"}
_EVIDENCE_REQUIRED_CATEGORIES = {"exploit"}

def audit_requires_evidence(severity: str, category: str) -> bool:
    """A finding with material severity (or an exploit) must carry evidence."""
```

### 3.2 `audit_log.py::_audit_log`
- `evidence = args.get("evidence", "").strip()`
- `unsubstantiated = audit_requires_evidence(sev, cat) and not evidence`
- Pass `unsubstantiated` into `log_audit_transaction`.
- When `unsubstantiated` is True, return `success=True` with an explicit warning (`UNSUBSTANTIATED` + remediation instruction).

### 3.3 `activity_logger.py::log_audit_transaction`
- Add `unsubstantiated: bool = False`; when True, include `"⚠ UNSUBSTANTIATED (no evidence provided)"` in the transaction block.

## 4. Verification
- TDD: test pure `audit_requires_evidence` across the severity/category matrix; test async `_audit_log` with `current_task_id` set in a temporary workspace — material finding without evidence emits warning + badge in `ACTIVITY.md`; finding with evidence and low/info recon return normal success.
- Full test suite remains green (baseline 587) with zero regressions.

## 5. Out of Scope
- Premature `"PASS"` manifest writes are a broader orchestration issue, not an `audit_log` tool bug.
- A5/A7/A8 and IPv6 target classification are tracked in separate batches.
