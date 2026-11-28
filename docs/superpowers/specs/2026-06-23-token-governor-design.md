# Token Governor — Design Spec

> **Status:** Finalized via architecture review (2026-06-23). Next step: implementation plan.
> **Inspiration:** `TokenBudgetMiddleware` + `LoopDetectionMiddleware` + `tiktoken` counting.
> **Scope:** A (cumulative token-budget warn/hard-stop) + B (calibrated token estimation) + C (intra-agent react-loop detection).

---

## 1. Context & Problem

Nexus already has strong long-horizon context management (proactive compression in `agent_worker._compress_context_if_needed`, `ContextCompressor`, `LEDGER`/`EPOCHS`, Goal Anchor, termination ladder, checkpoint/resume, and history RAG), but three concrete gaps remained:

| # | Desired Capability | Previous State | Gap |
|---|--------------------|----------------|-----|
| **A** | Cumulative token budget tracking (including subagents) with warn (~80%) and hard-stop (~95%) | Only compressed context to keep running; no cumulative effort cap or wrap-up prompt | No cumulative effort ceiling with feedback |
| **B** | Accurate `tiktoken` estimation with CJK-aware fallback | `chars // 4` everywhere | Coarse token estimates |
| **C** | React-loop tool-call repetition detection inside a single agent | Assignment-level loop detection in `nexus_orchestrator.py` only; single agents could repeat identical calls until `max_rounds` | Missing intra-agent loop guard |

### Core Semantic Distinction
- **Context compression (existing):** Answers *"Is the current context window full?"* — instantaneous snapshot that drops after compression.
- **Token budget (A — new):** Answers *"How many total tokens has this agent/task consumed?"* — monotonically increasing cumulative cost that compression never resets.

Because these are orthogonal concerns, `BudgetTracker` is intentionally kept separate from context compression.

---

## 2. Key Decisions

| Question | Decision |
|----------|----------|
| Where does A apply? | **Both levels:** per-agent (react-loop) and per-task (orchestrator) |
| Semantics of A | **Monotonic cumulative token ceiling** fed by actual LLM `usage` |
| Strategy for B | **`tiktoken` baseline + per-model EMA calibration** from actual `prompt_tokens` |
| Action for C | **Warn at 3×**, then **hard-stop at 5×** |
| Per-task hard-stop behavior | **1 synthesis turn**, then honest termination via termination ladder (`token_budget_exhausted`) |
| Module design | Single pure module: `app/core/token_governor.py` |

---

## 3. Architecture

`app/core/token_governor.py` is a pure measurement and verdict module — it never mutates messages or terminates tasks directly. Call sites (`agent_worker`, `nexus_orchestrator`) enact the returned verdicts.

```text
app/core/token_governor.py
├── TokenEstimator (B) — pre-call token estimation
│     • Optional tiktoken baseline (off-event-loop warmup, 600s retry cooldown, CJK-aware fallback)
│     • Per-model EMA correction table calibrated from real prompt_tokens
│     • estimate(messages, model) -> int
│     • observe(model, est_tokens, real_prompt_tokens) -> None
│
├── BudgetTracker  (A) — monotonic cumulative effort ceiling
│     • Accumulates real total_tokens from provider usage
│     • Configurable warn=0.80 and hard_stop=0.95 thresholds
│     • add(usage: dict) -> None
│     • status() -> BudgetStatus{level: ok|warn|hard_stop, used, limit, pct}
│     • Reusable at both per-agent and per-task levels
│
└── LoopMonitor    (C) — intra-agent tool-call loop detection
      • Normalized hash(tool_name + canonical args) frequency counter
      • warn=3, hard_stop=5
      • record(tool_name, args) -> LoopStatus{level: ok|warn|hard_stop, key, count}
```

### Dependency Boundary
Imports only `app.core.model_context` and optional `tiktoken` (never `app.orchestration.*`), and fails open so telemetry errors never crash active tasks.

---

## 4. Component B — `TokenEstimator`
- Optional `import tiktoken` with CJK-aware char-ratio fallback (reusing `_estimate_chars_per_token`).
- Per-model EMA calibration (`_correction[model]`, clamped to `[0.5, 2.0]`) fed by `observe(model, est, real_prompt_tokens)` right beside `TokenJournal.record`.
- Note: `_compress_context_if_needed` retains its existing production char heuristic; the estimator records `_last_estimate` for calibration without destabilizing compression thresholds.

## 5. Component A — `BudgetTracker` (Two Tiers)

### 5.1 Per-Agent (`agent_worker.py`)
- Each worker maintains `BudgetTracker(limit=settings.agent_token_budget)` fed from real `usage`.
- Checked at the start of each react round:
  - `warn`: injects a one-time notice (*"You have used ~80% of your token budget. Prioritize concluding and avoid expensive tool calls."*)
  - `hard_stop`: reuses the existing wrap-up flow (1 final LLM call with tools stripped, logged as `agent_token_budget_exhausted`).

### 5.2 Per-Task (`nexus_orchestrator.py`)
- Aggregates `total_tokens` across agent results each turn into `BudgetTracker(limit=settings.task_token_budget)`:
  - `warn`: injects a wrap-up directive into evaluation context.
  - `hard_stop`: grants **1 final synthesis turn**, then terminates via `termination.evaluate_completion(...)` with `has_blocked_justification=True` and reason `token_budget_exhausted`, reporting honest progress rather than fake 100% completion.

## 6. Component C — `LoopMonitor`
- Normalizes arguments (`read_file` bucketed by path; identifier fields like `url`/`target`/`path`/`query`; prefix hashing for huge args).
- At 3 identical calls (`warn`): appends a deferred warning after the tool round completes (preserving `tool_call`/`tool_result` pairing).
- At 5 identical calls (`hard_stop`): strips tools and forces a wrap-up answer (`agent_loop_detected`).

## 7. Configuration (`app/config.py`)

| Setting | Default | Meaning |
|---------|---------|---------|
| `agent_token_budget` | `400_000` | Cumulative token cap per agent react-loop |
| `task_token_budget` | `2_000_000` | Cumulative token cap per task |
| `token_budget_warn_ratio` | `0.80` | Warning ratio |
| `token_budget_hard_stop_ratio` | `0.95` | Hard-stop ratio |
| `loop_monitor_warn_count` | `3` | Repeat count triggering warning |
| `loop_monitor_hard_stop_count` | `5` | Repeat count triggering hard-stop |
| `token_estimator_use_tiktoken` | `true` | Toggle optional `tiktoken` baseline |

Generous defaults act as runaway safety ceilings rather than restrictive quotas.

## 8. Testing & Invariants
- **Unit tests (`tests/test_token_governor.py`):** calibration convergence & clamping, fallback when `tiktoken` is unavailable, monotonic `BudgetTracker` transitions, normalized `LoopMonitor` counting.
- **Integration tests:** agent hard-stop wrap-up without tools, per-task honest halt via `evaluate_completion`, fallback without `tiktoken`.
- **Invariants:** fail-open telemetry, strict separation between compression and cumulative budget, single termination path through the existing termination ladder.

## 9. Target File Map

| File | Change |
|------|--------|
| `app/core/token_governor.py` | **NEW** — `TokenEstimator`, `BudgetTracker`, `LoopMonitor` |
| `app/orchestration/agent_worker.py` | Wire per-agent `BudgetTracker`, `LoopMonitor`, and `observe()` |
| `app/orchestration/nexus_orchestrator.py` | Wire per-task `BudgetTracker` and 1-turn synthesis halt |
| `app/orchestration/termination.py` | Add `token_budget_exhausted` honest-halt reason |
| `app/config.py` | Add 7 governor settings |
| `tests/test_token_governor.py` | **NEW** — unit test coverage |
