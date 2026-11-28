# Token Governor — Implementation Plan

> **For agentic workers:** Use subagent-driven development or sequential plan execution to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a pure, fail-open module `app/core/token_governor.py` (`TokenEstimator` + `BudgetTracker` + `LoopMonitor`) and wire it into `AgentWorker` (per-agent) and `NexusOrchestrator` (per-task) to bound runaway runs by cumulative token budgets, count tokens accurately, and catch repeated tool-call loops inside each agent's ReAct loop.

**Architecture:** Pure fail-open primitives that NEVER take side effects directly — they only measure and return a verdict while the call site chooses the action. Per-task budgets live in a `task_id`-keyed registry (mirroring `compression_chain.get_or_create_chain`) so workers can feed real token usage without threading parameters through multiple layers. Per-task termination routes EXCLUSIVELY through the existing termination ladder (`evaluate_completion`), with no parallel stop path.

**Tech Stack:** Python 3.11+, asyncio, structlog, tiktoken (optional), pytest. Reuses `app.core.model_context.get_model_context_limit`, `app.orchestration.token_journal.TokenJournal`, the `AgentWorker` wrap-up path, and the `current_task_id` contextvar.

## Global Constraints

- Source spec: `docs/superpowers/specs/2026-06-23-token-governor-design.md`.
- **Strict fail-open:** All measurement errors are caught and logged/ignored; measurement must NEVER raise into an agent or orchestrator loop (matching `TokenJournal.record`).
- **Keep semantics separate:** Context compression (point-in-time window size; shrinks when compacted) is distinct from cumulative budget (total tokens spent; monotonically increasing). `BudgetTracker` does NOT live inside compression classes.
- **Single per-task termination path:** Route exclusively through `termination.evaluate_completion` with `has_blocked_justification=True` and reason `token_budget_exhausted`.
- Externalize all thresholds in `app/config.py`.
- `token_governor.py` imports only `app.core.model_context` and optional `tiktoken` — never `app.orchestration.*` (avoiding circular imports).
- Default ceilings are generous runaway guards, not tight administrative quotas: `agent_token_budget=400_000`, `task_token_budget=2_000_000`.

---

### Task 1: `TokenEstimator` (B) — Accurate Estimation + Self-Calibration

**Files:**
- Create: `app/core/token_governor.py`
- Test: `tests/test_token_governor.py`

**Interfaces:**
- Produces:
  - `class TokenEstimator`:
    - `__init__(self, use_tiktoken: bool = True) -> None`
    - `estimate(self, messages: list[dict], model: str = "") -> int`
    - `observe(self, model: str, est_tokens: int, real_prompt_tokens: int) -> None`
  - `_char_estimate(messages: list[dict]) -> int` (module-level CJK-aware fallback).

- [ ] **Step 1: Write failing tests**

```python
# tests/test_token_governor.py
from app.core.token_governor import TokenEstimator, _char_estimate


def _msgs(text: str) -> list[dict]:
    return [{"role": "user", "content": text}]


def test_char_estimate_latin_vs_cjk():
    # Latin ~4 chars/token, CJK ~2 chars/token -> CJK estimate higher per char
    latin = _char_estimate(_msgs("hello world " * 50))
    cjk = _char_estimate(_msgs("\u6b63\u5728\u5904\u7406\u4efb\u52a1" * 50))
    assert latin > 0 and cjk > 0
    assert cjk > latin


def test_estimate_returns_positive_and_handles_empty():
    est = TokenEstimator(use_tiktoken=False)
    assert est.estimate(_msgs("some content here")) > 0
    assert est.estimate([]) == 0


def test_observe_calibrates_toward_real():
    est = TokenEstimator(use_tiktoken=False)
    model = "claude-opus"
    for _ in range(30):
        raw = est._raw_estimate(_msgs("abcd " * 100), model)
        est.observe(model, est_tokens=raw, real_prompt_tokens=raw * 2)
    raw_now = est._raw_estimate(_msgs("abcd " * 100), model)
    calibrated = est.estimate(_msgs("abcd " * 100), model)
    assert calibrated >= raw_now * 1.7


def test_observe_clamps_correction():
    est = TokenEstimator(use_tiktoken=False)
    model = "weird"
    for _ in range(50):
        est.observe(model, est_tokens=10, real_prompt_tokens=10_000)
    assert est._correction[model] <= 2.0
```

- [ ] **Step 2: Run test to verify failure**

Run: `python -m pytest tests/test_token_governor.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.core.token_governor'`.

- [ ] **Step 3: Write minimal implementation**

```python
# app/core/token_governor.py
"""Token Governor — pure measurement primitives for long-running tasks.

Three independent, fail-open components (NO side effects — they only measure
and return a verdict; the caller decides the action):

  - TokenEstimator (B): estimate tokens BEFORE an LLM call. tiktoken baseline
    (optional import) + per-model calibration learned from real usage.
  - BudgetTracker  (A): cumulative-effort ceiling (monotonic total tokens spent),
    distinct from context compression (a point-in-time window check).
  - LoopMonitor    (C): detect a single agent repeating the same tool call
    inside its ReAct loop.
"""

from __future__ import annotations

import hashlib
import threading
from typing import Any, NamedTuple, Optional

import structlog

logger = structlog.get_logger(__name__)

# -- B: token estimation --

_CHARS_PER_TOKEN_LATIN = 4.0
_CHARS_PER_TOKEN_CJK = 2.0
_CORRECTION_MIN = 0.5
_CORRECTION_MAX = 2.0
_CORRECTION_EMA_ALPHA = 0.2


def _content_text(msg: dict) -> str:
    """Flatten a message's content to plain text (handles str or block list)."""
    content = msg.get("content")
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        text = " ".join(b.get("text", "") for b in content if isinstance(b, dict))
    else:
        text = ""
    for tc in msg.get("tool_calls") or []:
        if isinstance(tc, dict):
            text += " " + str(tc.get("function", {}).get("arguments", ""))
    return text


def _char_estimate(messages: list[dict]) -> int:
    """CJK-aware char-based token estimate (fallback when tiktoken unavailable)."""
    total = 0.0
    for msg in messages:
        text = _content_text(msg)
        if not text:
            continue
        non_ascii = sum(1 for c in text if ord(c) > 127)
        ascii_n = len(text) - non_ascii
        total += ascii_n / _CHARS_PER_TOKEN_LATIN + non_ascii / _CHARS_PER_TOKEN_CJK
        total += 4  # per-message role/metadata overhead
    return int(total)


class TokenEstimator:
    """Estimate prompt tokens before a call; self-calibrate from real usage."""

    def __init__(self, use_tiktoken: bool = True) -> None:
        self._use_tiktoken = use_tiktoken
        self._correction: dict[str, float] = {}
        self._encoding = None
        self._tiktoken_ok = False
        if use_tiktoken:
            self._try_init_tiktoken()

    def _try_init_tiktoken(self) -> None:
        try:
            import tiktoken

            self._encoding = tiktoken.get_encoding("cl100k_base")
            self._tiktoken_ok = True
        except Exception as e:
            logger.debug("tiktoken_unavailable", error=str(e))
            self._tiktoken_ok = False

    def _raw_estimate(self, messages: list[dict], model: str = "") -> int:
        if self._tiktoken_ok and self._encoding is not None:
            try:
                total = 0
                for msg in messages:
                    text = _content_text(msg)
                    if text:
                        total += len(self._encoding.encode(text)) + 4
                return total
            except Exception:
                pass
        return _char_estimate(messages)

    def estimate(self, messages: list[dict], model: str = "") -> int:
        if not messages:
            return 0
        raw = self._raw_estimate(messages, model)
        factor = self._correction.get(model, 1.0) if model else 1.0
        return int(raw * factor)

    def observe(self, model: str, est_tokens: int, real_prompt_tokens: int) -> None:
        if not model or est_tokens <= 0 or real_prompt_tokens <= 0:
            return
        ratio = real_prompt_tokens / est_tokens
        ratio = max(_CORRECTION_MIN, min(_CORRECTION_MAX, ratio))
        prev = self._correction.get(model, 1.0)
        self._correction[model] = (
            (1 - _CORRECTION_EMA_ALPHA) * prev + _CORRECTION_EMA_ALPHA * ratio
        )
```

- [ ] **Step 4: Run tests to verify pass**

Run: `python -m pytest tests/test_token_governor.py -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add app/core/token_governor.py tests/test_token_governor.py
git commit -m "feat(token-governor): TokenEstimator with tiktoken baseline + per-model calibration"
```

---

### Task 2: `BudgetTracker` (A) — Cumulative-Effort Ceiling + Per-Task Registry

**Files:**
- Modify: `app/core/token_governor.py`
- Test: `tests/test_token_governor.py`

**Interfaces:**
- Produces:
  - `class BudgetStatus(NamedTuple)`: `level: str` (`"ok"|"warn"|"hard_stop"`), `used: int`, `limit: int`, `pct: float`.
  - `class BudgetTracker`: `__init__(limit, warn_ratio=0.80, hard_stop_ratio=0.95)`, `add(usage)`, `status()`, `used` property.
  - Per-task registry: `get_task_budget(task_id: str, limit: int) -> BudgetTracker`, `clear_task_budget(task_id: str) -> None`.

- [ ] **Step 1: Write failing tests**

```python
from app.core.token_governor import (
    BudgetTracker, BudgetStatus, get_task_budget, clear_task_budget,
)


def test_budget_levels():
    bt = BudgetTracker(limit=1000, warn_ratio=0.80, hard_stop_ratio=0.95)
    assert bt.status().level == "ok"
    bt.add({"total_tokens": 850})
    assert bt.status().level == "warn"
    bt.add({"total_tokens": 120})  # 970/1000
    assert bt.status().level == "hard_stop"
    assert bt.used == 970


def test_budget_monotonic_and_failopen():
    bt = BudgetTracker(limit=1000)
    bt.add(None)
    bt.add({})
    bt.add({"total_tokens": 100})
    bt.add({"total_tokens": 0})
    assert bt.used == 100


def test_task_budget_registry_shared():
    clear_task_budget("task-X")
    a = get_task_budget("task-X", limit=5000)
    b = get_task_budget("task-X", limit=5000)
    assert a is b
    a.add({"total_tokens": 50})
    assert b.used == 50
    clear_task_budget("task-X")
    c = get_task_budget("task-X", limit=5000)
    assert c.used == 0
```

- [ ] **Step 2: Run test to verify failure**

Run: `python -m pytest tests/test_token_governor.py -k budget -v`
Expected: FAIL — `ImportError: cannot import name 'BudgetTracker'`.

- [ ] **Step 3: Append `BudgetTracker` and registry to `app/core/token_governor.py`**

```python
class BudgetStatus(NamedTuple):
    level: str   # "ok" | "warn" | "hard_stop"
    used: int
    limit: int
    pct: float


class BudgetTracker:
    """Monotonic cumulative token ceiling (effort/cost), fed by REAL usage."""

    def __init__(
        self,
        limit: int,
        warn_ratio: float = 0.80,
        hard_stop_ratio: float = 0.95,
    ) -> None:
        self._limit = max(1, int(limit))
        self._warn = warn_ratio
        self._hard = hard_stop_ratio
        self._used = 0

    def add(self, usage: Optional[dict]) -> None:
        if not usage:
            return
        try:
            tokens = int(usage.get("total_tokens", 0) or 0)
        except Exception:
            return
        if tokens > 0:
            self._used += tokens

    @property
    def used(self) -> int:
        return self._used

    def status(self) -> BudgetStatus:
        pct = self._used / self._limit
        if pct >= self._hard:
            level = "hard_stop"
        elif pct >= self._warn:
            level = "warn"
        else:
            level = "ok"
        return BudgetStatus(level=level, used=self._used, limit=self._limit, pct=pct)


_task_budgets: dict[str, BudgetTracker] = {}
_task_budgets_lock = threading.Lock()


def get_task_budget(task_id: str, limit: int) -> BudgetTracker:
    with _task_budgets_lock:
        bt = _task_budgets.get(task_id)
        if bt is None:
            bt = BudgetTracker(limit=limit)
            _task_budgets[task_id] = bt
        return bt


def clear_task_budget(task_id: str) -> None:
    with _task_budgets_lock:
        _task_budgets.pop(task_id, None)
```

- [ ] **Step 4: Run tests to verify pass**

Run: `python -m pytest tests/test_token_governor.py -k budget -v`
Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
git add app/core/token_governor.py tests/test_token_governor.py
git commit -m "feat(token-governor): BudgetTracker (cumulative-effort ceiling) + per-task registry"
```

---

### Task 3: `LoopMonitor` (C) — In-Agent Tool-Call Loop Detection

**Files:**
- Modify: `app/core/token_governor.py`
- Test: `tests/test_token_governor.py`

**Interfaces:**
- Produces:
  - `class LoopStatus(NamedTuple)`: `level: str` (`"ok"|"warn"|"hard_stop"`), `key: str`, `count: int`.
  - `class LoopMonitor`: `__init__(warn_count=3, hard_stop_count=5)`, `record(tool_name, args)`, `reset()`.
  - `_stable_tool_key(tool_name: str, args: Any) -> str`.

- [ ] **Step 1: Write failing tests**

```python
from app.core.token_governor import LoopMonitor, _stable_tool_key


def test_stable_key_ignores_volatile_and_buckets_identifier():
    k1 = _stable_tool_key("web_fetch", {"url": "http://x.com", "timeout": 5})
    k2 = _stable_tool_key("web_fetch", {"url": "http://x.com", "timeout": 99})
    assert k1 == k2
    k3 = _stable_tool_key("web_fetch", {"url": "http://y.com"})
    assert k1 != k3


def test_loop_monitor_warn_then_hardstop():
    lm = LoopMonitor(warn_count=3, hard_stop_count=5)
    args = {"path": "/a/b.py"}
    levels = [lm.record("read_file", args).level for _ in range(5)]
    assert levels == ["ok", "ok", "warn", "ok", "hard_stop"]


def test_loop_monitor_distinct_tools_dont_accumulate():
    lm = LoopMonitor(warn_count=3, hard_stop_count=5)
    assert lm.record("read_file", {"path": "/a"}).level == "ok"
    assert lm.record("read_file", {"path": "/b"}).level == "ok"
    assert lm.record("web_search", {"query": "x"}).level == "ok"
```

- [ ] **Step 2: Run test to verify failure**

Run: `python -m pytest tests/test_token_governor.py -k loop -v`
Expected: FAIL — `ImportError: cannot import name 'LoopMonitor'`.

- [ ] **Step 3: Append `LoopMonitor` to `app/core/token_governor.py`**

```python
_IDENTITY_FIELDS = ("url", "target", "path", "file_path", "query", "key", "command")
_KEY_VALUE_MAX = 200


def _stable_tool_key(tool_name: str, args: Any) -> str:
    """Normalized identity for a tool call, bucketing on the first identity field."""
    if isinstance(args, dict):
        for field in _IDENTITY_FIELDS:
            val = args.get(field)
            if val:
                return f"{tool_name}:{field}={str(val)[:_KEY_VALUE_MAX]}"
        blob = repr(sorted((k, str(v)[:_KEY_VALUE_MAX]) for k, v in args.items()))
    else:
        blob = str(args)[:_KEY_VALUE_MAX]
    digest = hashlib.sha1(blob.encode("utf-8", "ignore")).hexdigest()[:12]
    return f"{tool_name}:{digest}"


class LoopStatus(NamedTuple):
    level: str   # "ok" | "warn" | "hard_stop"
    key: str
    count: int


class LoopMonitor:
    """Counts repeated identical tool calls within ONE agent ReAct loop."""

    def __init__(self, warn_count: int = 3, hard_stop_count: int = 5) -> None:
        self._warn = warn_count
        self._hard = hard_stop_count
        self._counts: dict[str, int] = {}

    def record(self, tool_name: str, args: Any) -> LoopStatus:
        key = _stable_tool_key(tool_name, args)
        count = self._counts.get(key, 0) + 1
        self._counts[key] = count
        if count >= self._hard:
            level = "hard_stop"
        elif count == self._warn:
            level = "warn"
        else:
            level = "ok"
        return LoopStatus(level=level, key=key, count=count)

    def reset(self) -> None:
        self._counts.clear()
```

- [ ] **Step 4: Run tests to verify pass**

Run: `python -m pytest tests/test_token_governor.py -v`
Expected: PASS across Tasks 1–3.

- [ ] **Step 5: Commit**

```bash
git add app/core/token_governor.py tests/test_token_governor.py
git commit -m "feat(token-governor): LoopMonitor for in-agent react-loop repeat detection"
```

---

### Task 4: Configuration Tunables

**Files:**
- Modify: `app/config.py` (add 7 settings near `context_compress_threshold_chars`)

- [ ] **Step 1: Add settings to `Settings`**

```python
    # Token Governor (A budget + B estimator + C loop monitor)
    agent_token_budget: int = 400_000
    task_token_budget: int = 2_000_000
    token_budget_warn_ratio: float = 0.80
    token_budget_hard_stop_ratio: float = 0.95
    loop_monitor_warn_count: int = 3
    loop_monitor_hard_stop_count: int = 5
    token_estimator_use_tiktoken: bool = True
```

- [ ] **Step 2: Verify settings load**

Run: `python -c "from app.config import get_settings; s=get_settings(); print(s.agent_token_budget, s.task_token_budget, s.token_budget_warn_ratio, s.loop_monitor_hard_stop_count, s.token_estimator_use_tiktoken)"`
Expected: `400000 2000000 0.8 5 True`.

- [ ] **Step 3: Commit**

```bash
git add app/config.py
git commit -m "feat(token-governor): add 7 config tunables for budget/estimator/loop-monitor"
```

---

### Task 5: Wire Per-Agent Budget, Estimator Calibration & Compression Upgrade

**Files:**
- Modify: `app/orchestration/agent_worker.py` (`__init__`, ReAct loop top, token recording, `_compress_context_if_needed`)

- [ ] **Step 1: Initialize governor components in `AgentWorker.__init__`**

```python
        from app.core.token_governor import (
            TokenEstimator, BudgetTracker, LoopMonitor,
        )
        try:
            from app.config import get_settings
            _gs = get_settings()
            self._token_estimator = TokenEstimator(
                use_tiktoken=bool(_gs.token_estimator_use_tiktoken)
            )
            self._budget = BudgetTracker(
                limit=int(_gs.agent_token_budget),
                warn_ratio=float(_gs.token_budget_warn_ratio),
                hard_stop_ratio=float(_gs.token_budget_hard_stop_ratio),
            )
            self._loop_monitor = LoopMonitor(
                warn_count=int(_gs.loop_monitor_warn_count),
                hard_stop_count=int(_gs.loop_monitor_hard_stop_count),
            )
        except Exception:
            self._token_estimator = TokenEstimator(use_tiktoken=False)
            self._budget = BudgetTracker(limit=400_000)
            self._loop_monitor = LoopMonitor()
        self._budget_warn_emitted = False
        self._last_estimate = 0
```

- [ ] **Step 2: Reset per-assignment state** (`self._loop_monitor.reset()` and `self._budget_warn_emitted = False`, while keeping `self._budget` cumulative across the worker's lifetime).

- [ ] **Step 3: Feed budgets + calibrate estimator at token-accounting point**

```python
            try:
                _usage = result.get("usage")
                _model = getattr(self._llm, "model", "unknown")
                self._token_journal.record(
                    _usage, model=_model, caller=self.agent_name or "unknown",
                )
                self._budget.add(_usage)
                if _usage:
                    from app.core.execution_context import current_task_id
                    from app.core.token_governor import get_task_budget
                    _tid = current_task_id.get("")
                    if _tid:
                        try:
                            from app.config import get_settings
                            _lim = int(get_settings().task_token_budget)
                        except Exception:
                            _lim = 2_000_000
                        get_task_budget(_tid, _lim).add(_usage)
                    _real = int(_usage.get("prompt_tokens", 0) or 0)
                    if _real > 0 and getattr(self, "_last_estimate", 0) > 0:
                        self._token_estimator.observe(_model, self._last_estimate, _real)
            except Exception:
                pass
```

- [ ] **Step 4: Enforce per-agent budget warn/hard-stop at top of ReAct loop** (immediately after `_compress_context_if_needed`):
  - On `hard_stop`: log `agent_token_budget_exhausted`, inject wrap-up prompt, run one tools-off `self._llm.chat(...)` call, and `break`.
  - On `warn` (once per run): set `_budget_warn_emitted = True` and inject a wrap-up hint.

- [ ] **Step 5: Record outbound estimate in `_compress_context_if_needed`** so `observe()` can calibrate against real `prompt_tokens` without altering compression semantics.

- [ ] **Step 6: Smoke test worker initialization**

Run: `python -c "from app.orchestration.agent_worker import AgentWorker; w=AgentWorker('A','developer'); print(type(w._budget).__name__, type(w._token_estimator).__name__, type(w._loop_monitor).__name__)"`
Expected: `BudgetTracker TokenEstimator LoopMonitor`.

- [ ] **Step 7: Commit**

```bash
git add app/orchestration/agent_worker.py
git commit -m "feat(token-governor): wire per-agent budget + estimator calibration into AgentWorker"
```

---

### Task 6: Wire `LoopMonitor` into Tool Dispatch

**Files:**
- Modify: `app/orchestration/agent_worker.py` (inside `for tc in tool_calls:` loop)

- [ ] **Step 1: Track `_loop_hard_stop = False` before `for tc in tool_calls:`.**

- [ ] **Step 2: Record each tool call via `self._loop_monitor.record(tool_name, tool_args)`:**
  - `warn`: log `agent_tool_loop_warn` and append a user message telling the agent to change approach or conclude.
  - `hard_stop`: log `agent_tool_loop_hard_stop`, set `_loop_hard_stop = True`, and `break` out of the dispatch loop.

- [ ] **Step 3: After the `for tc` loop, if `_loop_hard_stop` is set**, append a stop-calling-tools prompt, perform one tools-off final `self._llm.chat(...)`, and `break` out of the ReAct loop.

- [ ] **Step 4: Smoke test**

Run:
```bash
python -c "
from app.orchestration.agent_worker import AgentWorker
w = AgentWorker('A','developer')
print([w._loop_monitor.record('read_file', {'path':'/a'}).level for _ in range(5)])
"
```
Expected: `['ok', 'ok', 'warn', 'ok', 'hard_stop']`.

- [ ] **Step 5: Commit**

```bash
git add app/orchestration/agent_worker.py
git commit -m "feat(token-governor): in-agent loop detection on tool dispatch"
```

---

### Task 7: Wire Per-Task Budget + Honest Termination

**Files:**
- Modify: `app/orchestration/termination.py`
- Modify: `app/orchestration/nexus_orchestrator.py`
- Modify: `app/orchestration/pipeline.py`
- Test: `tests/test_token_governor.py`

- [ ] **Step 1: Add regression guard test for honest-halt via `evaluate_completion`**

```python
def test_token_budget_exhausted_is_honest_halt():
    from app.orchestration.termination import evaluate_completion
    d = evaluate_completion(
        llm_decision="complete",
        progress_pct=40,
        turn_count=8,
        progress_history=[35, 38, 40],
        prev_progress=38,
        is_security_task=False,
        has_blocked_justification=True,
    )
    assert d.complete is True
```

- [ ] **Step 2: Run test** — verifies existing `has_blocked_justification` contract passes.

- [ ] **Step 3: Define `_TOKEN_BUDGET_TERMINATE_REASON = "token_budget_exhausted"` in `termination.py`.**

- [ ] **Step 4: Check per-task budget in `nexus_orchestrator._determine_completion`** — when `hard_stop` is reached, grant exactly one synthesis turn (`_budget_synthesis_used`), then return `CompletionDecision(True, _TOKEN_BUDGET_TERMINATE_REASON, {"progress_pct": progress_pct})` reporting real progress.

- [ ] **Step 5: Inject wrap-up directive into evaluation context** when per-task budget reaches `warn` or `hard_stop`.

- [ ] **Step 6: Clear per-task budget in `pipeline.py`** on task completion/termination (best-effort `clear_task_budget(self._task_id)`).

- [ ] **Step 7: Run tests and import smoke check**

Run: `python -m pytest tests/test_token_governor.py -v`
Expected: All PASS.

- [ ] **Step 8: Commit**

```bash
git add app/orchestration/termination.py app/orchestration/nexus_orchestrator.py app/orchestration/pipeline.py
git commit -m "feat(token-governor): per-task cumulative-effort ceiling with honest termination"
```

---

### Task 8: Integration Verification

- [ ] **Run governor test suite:** `python -m pytest tests/test_token_governor.py -v` -> all PASS.
- [ ] **Regression check:** run orchestrator/termination tests -> no regressions.
- [ ] **Import sanity:** verify `AgentWorker`, `TurnExecutor`, and all `app.core.token_governor` exports import cleanly.
- [ ] **No-tiktoken path:** verify `token_estimator_use_tiktoken=False` falls back cleanly to `_char_estimate`.

---

## Self-Review

- **Spec coverage:** Per-agent budget -> Task 5; per-task budget + honest halt -> Task 7; estimator + calibration + compression -> Tasks 1 & 5; loop monitor -> Tasks 3 & 6; config -> Task 4; verification -> Task 8.
- **Placeholder scan:** No TBD/TODO markers; every task has concrete interfaces, code, and verification commands.
- **Type consistency:** `BudgetStatus`, `LoopStatus`, `BudgetTracker`, `LoopMonitor`, `TokenEstimator`, `get_task_budget`, `clear_task_budget`, and `token_budget_exhausted` match across all tasks.
