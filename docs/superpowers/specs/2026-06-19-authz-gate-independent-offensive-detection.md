# Spec — B1: Authorization Gate Must Not Depend on the LLM It Protects Against

**Date:** 2026-06-19 · **Branch:** `fix/authz-gate-independent-offensive-b1`
**Source:** Code review of Batch 3 (C2), IMPORTANT finding #3

## 1. Problem
`pipeline.py::_check_authorization` computes `is_offensive = (task_type == "security")` and returns `None` immediately for any other type. Because `task_type` is produced by the **LLM orchestrator** — the very layer that misclassified task `4c05b7ff` — an offensive task mislabeled as `"general"` or `"intelligence"` bypasses the authorization gate completely.

This violates a fundamental security rule: **a safety gate must never rely solely on the component it guards against.**

## 2. Design (Defense-in-Depth Backstop)
Keep the LLM as the primary semantic classifier, and add an independent **format/signal-based backstop** to catch misclassifications:

```python
# authorization_gate.py (pure)
def detect_offensive_intent(message: str) -> bool:
    """Secondary safety backstop (not the primary classifier). Returns True when the
    message contains explicit hands-on offensive signals across supported languages."""
```

The signal set stays **narrow and explicit** — covering direct active-exploitation actions (exploit execution, privilege escalation, RCE, shell acquisition, host takeover) while excluding ambiguous words (`test`, standalone `attack`) and passive verbs (`monitor`, `investigate`, `audit`, `OSINT`) to avoid blocking legitimate defensive or research queries.

In `_check_authorization`:
```python
is_offensive = (task_type == "security") or detect_offensive_intent(message)
```

Because `requires_authorization` ONLY blocks when `target_class == REAL_PUBLIC_INFRA`, the backstop never affects labs, CTFs, private ranges, or non-infrastructure tasks.

## 3. Trade-Offs
- While keyword matching should not be the primary classifier, it is justified here as a conservative secondary safety net: a false negative permits unauthorized live exploitation, whereas a false positive only requires setting `ALLOW_LIVE_OFFENSIVE=1`.
- Keeping the signal list tight and explicitly excluding passive/defensive verbs minimizes false positives.

## 4. Verification
- TDD: unit-test `detect_offensive_intent` on explicit offensive prompts vs passive OSINT/defensive/benign prompts; test `_check_authorization` blocking live offensive requests misclassified as `"general"` while allowing public OSINT and general non-target tasks.
- Full test suite green (baseline 557), zero regressions.

## 5. Out of Scope
- IPv6 / integer-encoded IP parsing and A5/A6/A7/A8 are addressed in follow-up specs.
