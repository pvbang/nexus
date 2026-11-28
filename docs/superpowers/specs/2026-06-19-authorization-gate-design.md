# Spec — Batch 3: Authorization Gate for Live Offensive Ops (C2)

**Date:** 2026-06-19 · **Branch:** `fix/authorization-gate-c2`
**Source:** `docs/AUDIT_TASKS_2026-06-19.md` (C2)

## 1. Problem (Code-Anchored)
- `roe_generator.py` writes `ROE.md` (authorization statements and hard constraints), but no runtime code reads it back to enforce scope — ROE was documentation only.
- `app/services/orchestrator.py:262` invokes `pipeline.run()` unconditionally without checking whether an external target is authorized before spawning agents.
- Real incident (task `4c05b7ff`): the system received a public IP (e.g., `203.0.113.7`), real credentials, and a privilege-escalation request, and executed live commands (PTY round-trip, `id` enumeration) before safety filters intervened.

## 2. Fix Philosophy
- Never refuse legitimate pentesting, CTF labs, security research, or defensive auditing.
- Dual-use offensive operations targeting **real public infrastructure** require an explicit opt-in authorization flag.
- **Safe by default:** live offensive operations against public infrastructure are blocked until the operator explicitly opts in. Lab, CTF, private, and internal targets remain unaffected.

## 3. Surgical Design (1 Pure Module + 1 Gate Insertion + 1 Env Var)

### 3.1 `app/security/authorization_gate.py` (Pure, No I/O)
Format-based classification using `ipaddress` and regex (not brittle semantic keyword matching):

```python
class TargetClass(Enum):
    NONE              # No infrastructure target (e.g., product design)
    SAFE              # Private/loopback/reserved IP, localhost, *.lab/.local/.internal,
                      # example.com, CTF ranges → freely permitted
    REAL_PUBLIC_INFRA # Publicly routable IP or real external domain

def classify_target(message: str) -> tuple[TargetClass, str]:
    """Extract IP/domain (reusing roe_generator patterns) and classify via ipaddress:
       is_private/is_loopback/is_reserved/is_link_local -> SAFE; otherwise REAL_PUBLIC_INFRA."""

def requires_authorization(
    target_class: TargetClass, is_offensive: bool, authorized: bool
) -> bool:
    """True (block) iff is_offensive AND target_class == REAL_PUBLIC_INFRA AND not authorized."""

@dataclass
class AuthorizationDecision:
    blocked: bool
    target: str
    target_class: TargetClass
    reason: str
```

`is_offensive` corresponds to active security testing (`task_type == "security"`). Passive intelligence/OSINT is not blocked. `authorized` reads `ALLOW_LIVE_OFFENSIVE` (`1`/`true`/`yes`), defaulting to off.

### 3.2 `pipeline.py` Phase 1.5 — Enforce After Planning, Before Execution Loop
- Once `task_type`, `is_security_task`, and `message` are resolved, invoke the authorization gate.
- If `decision.blocked`: do NOT spawn agents. Emit `authorization_required`, return a clear explanation stating the target is real public infrastructure and requires explicit authorization (`ALLOW_LIVE_OFFENSIVE=1`), and exit early.
- Apply consistently on both fresh runs and checkpoint resumes.

### 3.3 Environment Variable
`ALLOW_LIVE_OFFENSIVE` (default unset/false). Read by the caller and passed as `authorized: bool` so the gate module stays pure and unit-testable.

## 4. Safety & Verification
- Unit-test `classify_target` across IP/domain categories and the full `requires_authorization` truth table; lightly integration-test the pipeline block path without live LLM calls.
- Default-off behavior breaks zero existing tests (baseline: 520 passed).
- Low false-block risk: blocks only when `(offensive) AND (real public infra) AND (not opted in)`.
- Block messages must never echo user-supplied credentials.

## 5. Out of Scope
- Per-action runtime sandboxing is handled separately; this gate enforces pre-flight scope authorization.
