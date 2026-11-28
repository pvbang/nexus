# Nexus — Agent Context Pipeline

This document describes the complete context distribution pipeline for Nexus agents during task execution, covering system prompts, memory enrichment, turn-level context sharing, compression, and final report synthesis.

---

## Table of Contents

1. [Pipeline Overview](#1-pipeline-overview)
2. [Phase 0: Smart Context Aggregation](#2-phase-0-smart-context-aggregation)
3. [Phase 1: Orchestrator Planning](#3-phase-1-orchestrator-planning)
4. [Phase 2: Task Documents Generation](#4-phase-2-task-documents-generation)
5. [Phase 3: Turn-Based Execution Loop](#5-phase-3-turn-based-execution-loop)
6. [Phase 3A: Thinking Phase](#6-phase-3a-thinking-phase)
7. [Phase 3B: Discussion Phase](#7-phase-3b-discussion-phase)
8. [Phase 3C: Execution Phase](#8-phase-3c-execution-phase)
9. [Phase 4: Evaluation](#9-phase-4-evaluation)
10. [Phase 5: Evolution Agent](#10-phase-5-evolution-agent)
11. [Phase 6: Final Report Generation](#11-phase-6-final-report-generation)
12. [Phase 7: User Answer Summarization](#12-phase-7-user-answer-summarization)
13. [Context Sharing & Budget Management](#13-context-sharing--budget-management)
14. [Context Compression Strategy](#14-context-compression-strategy)
15. [Post-Processing: XSkill & Graph RAG](#15-post-processing-xskill--graph-rag)

---

## 1. Pipeline Overview

```text
User Message
    │
    ▼
┌─────────────────────────────────────────────────────┐
│ Phase 0: Smart Context Aggregation                  │
│ (Memory Layers + KG + RAG + XSkill → parallel)      │
└──────────────────────┬──────────────────────────────┘
                       │ enriched memory_context
                       ▼
┌─────────────────────────────────────────────────────┐
│ Phase 1: Nexus Orchestrator PLANNING                │
│ (Select agents, create execution plan)              │
└──────────────────────┬──────────────────────────────┘
                       │ TurnPlan + plan_data
                       ▼
┌─────────────────────────────────────────────────────┐
│ Phase 2: Task Documents (TASK_BRIEF, ROE, TODO)     │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│ Phase 3: TURN LOOP (repeat until complete)          │
│                                                     │
│  ┌─ 3A: Thinking (parallel) ──────────────────────┐ │
│  │  All agents analyze assignment → JSON output   │ │
│  └────────────────────────────────────────────────┘ │
│           │ ContextSharing Board                    │
│  ┌─ 3B: Discussion (parallel) ────────────────────┐ │
│  │  Challenge / Support / Rebuttal → Synthesis    │ │
│  └────────────────────────────────────────────────┘ │
│           │ ContextSharing Board                    │
│  ┌─ 3C: Execution (parallel/sequential) ──────────┐ │
│  │  Tool-calling loop (activity-guarded)          │ │
│  └────────────────────────────────────────────────┘ │
│           │                                         │
│  ┌─ Phase 4: Evaluation ──────────────────────────┐ │
│  │  Orchestrator evaluates → continue / complete  │ │
│  └────────────────────────────────────────────────┘ │
│           │                                         │
│  ┌─ Phase 5: Evolution Agent ─────────────────────┐ │
│  │  Quality analysis → blind spots, suggestions   │ │
│  └────────────────────────────────────────────────┘ │
└──────────────────────┬──────────────────────────────┘
                       │ state.is_complete = True
                       ▼
┌─────────────────────────────────────────────────────┐
│ Phase 6: Final Report Generation                    │
│ (TASK_BRIEF + ROE + ACTIVITY → FINAL_REPORT.md)     │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│ Phase 7: Summarize for User                         │
│ (FINAL_REPORT → user-facing answer)                 │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│ Post-Processing: XSkill Accumulate + Graph RAG      │
│ (Fire-and-forget knowledge persistence)             │
└─────────────────────────────────────────────────────┘
```

---

## 2. Phase 0: Smart Context Aggregation

**Files:** `app/core/smart_context.py`, `app/core/context_pipeline.py`, `app/orchestration/pipeline.py:_aggregate_context()`

**Purpose:** Retrieve context from multiple knowledge sources in parallel, score relevance, deduplicate overlapping items, and enforce the token/character budget.

### Context Sources (Parallel Fetch)

| Source | Priority | Timeout | Contents |
|--------|----------|---------|----------|
| `memory_layers` | 0.55 | 3s | Recall from L0→L3 memory (persona, episodic, instructions) |
| `knowledge_graph` | 0.60 | 3s | Entity search from PostgreSQL KG (up to 5 nodes, 1-hop relations) |
| `rag` | 0.70 | 3s | Hybrid retrieval: pgvector + FTS + graph fusion (top 5, max 4,000 chars) |
| `xskill` | 0.40 | 3s | Prior reusable workflows from Continual Learning Engine (max 3,000 chars) |

### Scoring Algorithm

```text
score = (keyword_overlap * 0.4) + (source_priority * 0.4) + (length_factor * 0.2)
```

### Budget Policy
- Default: `context_budget_complex` from settings (~8,000 chars)
- Deduplication threshold: 60% token overlap drops the lower-scored item
- Greedy top-K packing until the budget is exhausted

### Output Format

```text
[memory_layers] <content from memory>

[knowledge_graph] <content from KG>

[rag] <content from RAG retrieval>
```

---

## 3. Phase 1: Orchestrator Planning

**File:** `app/orchestration/nexus_orchestrator.py:plan_task()`

### Inputs to Nexus Orchestrator

| Input | Content | Size |
|-------|---------|------|
| System Prompt | `build_orchestrator_planning_prompt()` | ~3,000–5,000 chars |
| User Message | Original user prompt | Unlimited |
| Agent Catalog | 79 declarative YAML agent templates (`app/agents/catalog/`) | ~2,000 chars |
| Memory Context | Enriched output from Phase 0 | Max ~8,000 chars |

### System Prompt Sections
1. **Role Definition**: Master multi-agent coordinator
2. **Capabilities**: UNDERSTAND, PLAN, SELECT, ASSIGN, COORDINATE
3. **Agent Catalog**: Roles, descriptions, and expertise lists
4. **Planning Rules**: Team sizing, turn count, dependencies, execution mode
5. **Thoroughness Mandate**: Solve comprehensively without shortcuts
6. **Execution Patterns**: Standard, Generation–Debate–Evolution, Deep Research
7. **Quality Standards** (`ORCHESTRATOR_PRODUCTION_MANDATE`): Match scope to request, verify deliverables work end to end
8. **Output Schema**: Strict JSON structure

### LLM Parameters
- Temperature: `0.3`
- Max tokens: `8192`

### Output (`plan_data` JSON)

```json
{
  "intent_analysis": "...",
  "task_type": "research|coding|analysis|creative|security|general",
  "complexity": "simple|medium|complex|expert",
  "selected_agents": [],
  "execution_plan": [],
  "constraints": [],
  "language": "en|auto"
}
```

---

## 4. Phase 2: Task Documents Generation

**File:** `app/orchestration/nexus_orchestrator.py` (`write_task_brief()`, `write_roe()`, `write_todo()`)

Three working documents are written to `workspace_data/tasks/{task_id[:8]}/_context/`:

### `TASK_BRIEF.md`
- Original User Request
- Intent Analysis
- Constraints
- Team Composition table
- Numbered Execution Plan

### `ROE.md` (Rules of Engagement)
- Task Type & Response Language
- Quality Standards (evidence-backed, no fabrication, verified outputs)
- Scope Boundaries & Constraints
- Tool Usage and Collaboration Rules
- **Security/Pentest tasks**: Generated via `RoeGenerator` with authorization scope, ATT&CK mapping, and audit-trail rules
- **Intelligence tasks**: Includes audit trail requirements and confidence grading

### `TODO.md`
- Active team roster
- Checklist per assignment
- Updated after every turn with progress percentage

---

## 5. Phase 3: Turn-Based Execution Loop

**File:** `app/orchestration/turn_executor.py:execute_turn()`

### Three Phases Per Turn

```text
Reset ContextSharing Board
    │
    ├── Phase A: THINKING (parallel, 5 min timeout)
    │       └── Every assigned agent analyzes its task independently
    │
    ├── Phase B: DISCUSSION (parallel, 5 min timeout)
    │       └── Challenge → Rebuttal → Synthesis
    │
    └── Phase C: EXECUTION (parallel or sequential, 45 min timeout)
            └── Tool-calling loop per agent
```

### Context Passed to `TurnExecutor`

| Field | Content | Source |
|-------|---------|--------|
| `workers` | `Dict[role, AgentWorker]` instances | `Pipeline._create_workers()` |
| `context_sharing` | Shared turn-level context board | `ContextSharing()` |
| `activity_logger` | Append-only activity log writer | `ActivityLogger(task_id)` |
| `memory_context` | Enriched context from Phase 0 | `Pipeline` |
| `task_id` | Task identifier | `Pipeline` |
| `roe_context` | Contents of `ROE.md` (max 8,000 chars) | `_load_roe()` |
| `workspace_path` | Path to `_work/` directory | `_resolve_workspace()` |

### Previous Context Construction (Per Turn)

```python
previous_context = state.get_previous_context_summary(max_chars=6000)
# Recent turns (last 2): detailed agent outputs (1 KB each)
# Older turns: brief summaries (objective + evaluation only)
# Total budget: ~6 KB

if memory_context:
    previous_context = f"## Memory Context\n{memory_context[:4000]}\n\n{previous_context}"

if state.collected_data_cache:  # Recovered tool outputs from failed agents
    previous_context += "\n## PREVIOUSLY COLLECTED DATA (do not re-fetch):\n..."
```

---

## 6. Phase 3A: Thinking Phase

**File:** `app/orchestration/agent_worker.py:think()`

### System Prompt (`build_agent_thinking_prompt()`)

```text
You are **{agent_name}**, a specialist in **{agent_role}**.

## YOUR IDENTITY
- Personality: {personality}
- Expertise: {expertise_str}
- Thinking Style: {thinking_style}

## YOUR ASSIGNMENT THIS TURN
{assignment.task_description}

## SUCCESS CRITERIA
{assignment.success_criteria}

## CONTEXT FROM OTHER AGENTS (this turn)
{shared_context}

## PREVIOUS TURNS SUMMARY
{previous_context}

## RULES OF ENGAGEMENT (Summary)
{roe_context[:3000]}

## INSTRUCTIONS
1. Analyze what needs to be done
2. Identify potential challenges or risks
3. If you disagree with another agent's approach, state WHY
4. If you support another agent's idea, explain HOW
5. Outline your execution strategy
```

### LLM Parameters
- Temperature: `0.4`
- Max tokens: `2048`
- Tools: disabled

### Output (JSON)

```json
{
  "thinking": "Detailed reasoning (2-5 sentences)",
  "strategy": "Concise execution plan",
  "challenges": ["challenge 1", "challenge 2"],
  "supports": ["support 1", "support 2"],
  "tools_planned": ["web_search", "execute_code"]
}
```

Results are posted to `ContextSharing.add_thinking(role, thinking)` so every peer agent sees the full reasoning, and logged to `ACTIVITY.md`.

---

## 7. Phase 3B: Discussion Phase

**Files:** `app/orchestration/turn_executor.py:_discussion_phase()`, `app/orchestration/agent_worker.py:discuss()`

Runs when at least 2 agents participate in a turn.

### Round 1: Challenge + Support
Each agent inspects peers' thinking and returns `{"challenges": [...], "supports": [...]}` (temperature `0.3`, max tokens `1024`, no tools).

### Round 2: Rebuttal (Challenged Agents Only)
Each challenged agent receives the specific critiques directed at its plan and returns `{"rebuttals": [...], "adjustments": [...]}` (temperature `0.3`, max tokens `1024`).

### Synthesis
All challenges, supports, and rebuttals are merged into `ContextSharing`. `_synthesize_discussion()` produces a structured summary containing **Agreed Approaches**, **Unresolved Disagreements**, and **Key Insights from Debate**, published under `_discussion_synthesis`.

---

## 8. Phase 3C: Execution Phase

**File:** `app/orchestration/agent_worker.py:execute()`

This is the primary working phase where agents call MCP tools and write artifacts to `_work/`.

### System Prompt (`build_agent_execution_prompt()`)
Includes:
- Agent identity (name, role, personality, expertise, thinking style)
- Assignment and measurable success criteria
- Full `ROE.md` rules
- Agent's own Thinking output from Phase 3A
- Team shared context (capped at 5 KB per peer)
- Previous turns summary (6 KB compressed history + memory context)
- Workspace paths (`_work/` and `../_context/`)
- Context recovery commands (`activity_search`, `task_doc_read`, `task_doc_search`)
- Self-evolution commands (`scaffold_custom_tool_module`, `load_tool_module`, `scaffold_skill`)
- Tool catalog (up to 50 tools)
- Execution standards (`AGENT_EXECUTION_PRODUCTION_MANDATE`)

### LLM Parameters
- Temperature: `0.4`
- Max tokens: `16384`
- Tools: full active JSON schemas (30–50 tools)

### Tool-Calling Loop

```text
while True:
    ├── Check max_rounds / safety ceiling / cancellation
    ├── Smart context compression if total messages > 80 KB
    ├── LLM call with tool schemas
    │   ├── TimeoutError → compress & retry (up to 3 retries)
    │   ├── Context overflow → compress & retry once
    │   ├── Orphan tool_use → repair & retry
    │   └── Generic error → wrap-up call without tools → break
    ├── No tool_calls? → final_content = content → break
    ├── For each tool_call:
    │   ├── Parse arguments & execute (600s per-tool timeout)
    │   ├── Persist full output in ToolCall record (for ACTIVITY.md)
    │   ├── Cap output in LLM message history (20 KB max + recovery hint)
    │   └── Append tool result to message history
    ├── Stuck & repetition detection (ToolRepetitionDetector + 5 loop patterns)
    └── Increment round counter
```

### Tool Output Management

| Destination | Size Limit | Purpose |
|-------------|------------|---------|
| `ToolCall.output` | Unlimited | Persisted in `ACTIVITY.md` |
| LLM message history | 20 KB / tool call | Keeps prompt window bounded |
| `ContextSharing` (peer agents) | 5 KB / agent | Cross-agent budget control |
| Orchestrator evaluation | 8 KB / agent + tool summaries | Evaluation prompt input |
| Frontend event stream | 500 chars | Real-time UI preview |

### Execution Modes
- **Parallel (default)**: Agents run concurrently, throttled by `max_parallel_llm_agents` semaphore (default `3`).
- **Sequential**: Agents run in topological dependency order; completed outputs are immediately visible to downstream agents via `ContextSharing`.

---

## 9. Phase 4: Evaluation

**File:** `app/orchestration/nexus_orchestrator.py:evaluate_turn()`

The Orchestrator receives the original user request, Turn `N` plan, capped agent outputs (8 KB/agent), tool status summaries, progress history, and Evolution Agent insights.

- **LLM Parameters**: Temperature `0.2`, Max tokens `3072`
- **Output JSON**: `agent_evaluations`, `contradictions`, `missing_items`, `progress_pct`, `milestone_achieved`, `decision` (`continue` | `complete`), `reasoning`, `next_turn_focus`, `next_assignments`.

### Post-Processing Guardrails
1. **Progress floor**: `progress_pct >= prev_progress - 10`
2. **Completion gates**:
   - `progress_pct < 80` → forced `continue`
   - `progress_delta > 5` and `progress_pct < 95` → continue improving
   - Max turn safety cap → force completion
3. **Missing-credentials check**: Forces continuation if recoverable credentials/setup remain unresolved
4. **Partial data recovery**: Extracts successful tool outputs from failed agents and injects them into the next turn
5. **Consecutive failure tracking**: Injects strategy-pivot warnings after 2+ consecutive failures

---

## 10. Phase 5: Evolution Agent

**File:** `app/orchestration/evolution_agent.py`

Runs **after** every turn and **before** Orchestrator evaluation.

### Output (`EvolutionInsight`)

```python
@dataclass
class EvolutionInsight:
    improvement_suggestions: list[str]  # max 3
    blind_spots: list[str]              # max 3
    quality_trajectory: str             # "improving|stable|degrading"
    challenge_questions: list[str]      # max 2
    severity_score: float               # 0.0 - 1.0
    should_inject: bool                 # True if severity >= threshold
```

### Impact
- If `should_inject` is `True` and `severity_score >= 0.8`, the Orchestrator is blocked from marking the task complete.
- Evolution insights are injected directly into the Orchestrator evaluation message to steer the next turn.

---

## 11. Phase 6: Final Report Generation

**File:** `app/orchestration/final_report.py`

### Inputs (Read Completely)
- `TASK_BRIEF.md` — full
- `ROE.md` — full
- `TODO.md` — full
- `ACTIVITY.md` — full (chunked at 30 KB per chunk when large)

### Process
1. **Header synthesis**: `TASK_BRIEF` + `ROE` + `TODO` → Executive Summary
2. **Chunked extraction**: `ACTIVITY.md` split into 30 KB chunks with per-chunk finding extraction
3. **Multi-pass verification**: Re-reads the draft report against source artifacts to catch omissions
4. **Output**: Saved to `_context/FINAL_REPORT.md`

---

## 12. Phase 7: User Answer Summarization

**File:** `app/orchestration/pipeline.py:_summarize_for_user()`

- **LLM Parameters**: Temperature `0.3`, Max tokens `32768`
- **Chunked Summarization**: If `FINAL_REPORT.md` exceeds 30 KB, it is split into 15 KB chunks, summarized per chunk (`temp 0.2`, max `8192` tokens), and merged into the final user-facing response.
- **Truncation Warning**: If the final answer does not terminate cleanly on punctuation/newline, appends:
  `(Note: This summary may have been truncated. See FINAL_REPORT.md in task artifacts for the complete report.)`

---

## 13. Context Sharing & Budget Management

**File:** `app/orchestration/context_sharing.py`

### Four Views of the Same Turn Data

| Consumer | Thinking | Results | Tool Outputs | Cap |
|----------|----------|---------|--------------|-----|
| **Peer Agents** | Full | Capped 5 KB/agent | Not shown directly | `_AGENT_RESULT_CAP_CHARS = 5000` |
| **Orchestrator** | Full | Capped 8 KB/agent | Summary only (name + status + 1 line) | `_ORCHESTRATOR_AGENT_CAP_CHARS = 8000` |
| **ActivityLogger** | Full | Full | Full | Unlimited |
| **Frontend Events** | 2 KB max | 500 chars | 500 chars | Per-event cap |

### Budget-Aware Sharing (`get_shared_context_with_budget()`)
- Default budget: `15,000` chars
- Priority 1: Peer agents' thinking (full)
- Priority 2: Peer agents' results (remaining budget divided across N agents)
- Over-budget entries are truncated with `[OUTPUT TRUNCATED]` and an `activity_search` recovery hint.

### Turn Reset
At the start of each turn, `context_sharing.reset_for_turn(turn_number)` clears prior turn thinking/results; cross-turn continuity flows through `previous_context` and the Context Ledger.

---

## 14. Context Compression Strategy

**File:** `app/orchestration/agent_worker.py:_compress_context_if_needed()`

### Trigger
- Total message length exceeds `_CONTEXT_COMPRESS_THRESHOLD_CHARS` (`80 KB`), or
- `force=True` during timeout / context-overflow recovery.

### Strategy

```text
messages = [system_prompt] + [middle_messages...] + [last_10_messages]
                                    │
                                    ▼ Compress
[CONTEXT COMPRESSED — X tool calls (Y succeeded), Z messages summarized]
Key actions: Called: web_search, execute_code; Thought: ...
[Full history preserved in ACTIVITY.md — use activity_search to retrieve]
```

- **System prompt**: Never compressed.
- **Recent 10 messages**: Preserved verbatim.
- **Middle messages**: Collapsed into a single summary message listing tools called, pass/fail counts, and brief thinking excerpts.
- **Overflow recovery**: Force-compress → retry once → fallback call without tools.
- **Timeout recovery**: Force-compress → retry up to 3 times (`_MAX_TIMEOUT_RETRIES = 3`) → force synthesis.

---

## 15. Post-Processing: XSkill & Graph RAG

### XSkill Accumulate
**File:** `app/orchestration/pipeline.py:_accumulate_xskill()`

Runs asynchronously (fire-and-forget) on successful task completion, storing reusable workflows and tactical lessons in the Continual Learning Engine.

### Graph RAG Auto-Index
**File:** `app/orchestration/pipeline.py:_auto_index_entities()`

Runs asynchronously on successful task completion, extracting entities and relationships from the user query and `FINAL_REPORT.md` (first 8 KB) into the PostgreSQL Knowledge Graph to enrich future queries.

---

## Appendix A: Agent Template Structure

**Files:** `app/agents/catalog/*.yaml`, `app/agents/catalog_loader.py`

```yaml
researcher:
  default_name: Research Specialist
  avatar: "🔍"
  description: Deep research and fact-checking specialist
  personality: Methodical, curious, detail-oriented.
  expertise:
    - web_research
    - fact_checking
    - data_analysis
  tools:
    - web_search
    - fetch_url
    - execute_code
  thinking_style: empirical
  background: Expert in multi-source research and verification
```

### Tool Assignment
- **Base tools**: ~31 core tools available to all agents (`execute_code`, `read_file`, `web_search`, etc.)
- **Role tools**: Additional specialist tools defined per YAML template
- **Auto-enrichment**: Related search/analysis tools added automatically

---

## Appendix B: Token Budget Allocation

| Component | Budget | Notes |
|-----------|--------|-------|
| System Prompt (agent execution) | ~4,000–8,000 chars | Static prefix cached |
| Tool Catalog in prompt | ~2,000 chars (50 tools) | Static per turn |
| Shared Context (peer agents) | 5 KB/agent, 15 KB total | Budget-aware |
| Previous Turns | 6 KB max | Progressively compressed |
| Memory Context | 4 KB max | From Phase 0 |
| ROE Context | 3 KB (thinking), 8 KB (execution) | Static per task |
| Tool Output per call (LLM) | 20 KB max | Full output in `ACTIVITY.md` |
| Compression threshold | 80 KB total messages | Auto-compresses middle |
| Preserved tail | Last 10 messages | Never compressed |

---

## Appendix C: Frontend Event Flow

| Phase | Event Types | Payload |
|-------|-------------|---------|
| Planning | `planning_start`, `planning_done` | complexity, agents, intent, assignments |
| Turn Start | `step` | turn number, agent count, execution mode |
| Thinking | `micro_step`, `agent_thinking` | phase, agent, content (2 KB) |
| Discussion | `micro_step`, `agent_thinking` (`action=discussion/rebuttal`) | challenges, supports |
| Execution | `micro_step`, `tool_start`, `tool_done` | tool name, params, success, output (500 chars) |
| Evaluation | `evaluation_done` | `progress_pct`, decision, `missing_items`, `agent_evaluations` |
| Evolution | `evolution_insight` | suggestions, blind spots, quality trajectory |
| Next Turn | `next_turn_plan` | objective, milestone, assignments |
| Documents | `document_created` | `TASK_BRIEF`, `ROE`, `TODO`, `TODO_UPDATE` |
| Answer | `token` | streamed answer chunks |
| Completion | `xskill_accumulate`, `graph_rag_indexed` | post-processing metadata |

---

## Appendix D: Error Recovery Matrix

| Scenario | Recovery Strategy |
|----------|-------------------|
| LLM timeout | Force-compress context → retry (max 3) |
| Context overflow | Force-compress → retry once |
| Orphan `tool_use` (missing `tool_result`) | Inject placeholder `tool_result` → retry |
| Malformed response (no content, no tools) | Retry once |
| Agent stuck (repeated tool calls) | Inject warning → trim history → force-stop at ceiling |
| Agent crash after successful tools | Extract partial outputs → inject into next turn |
| Tool timeout (600s) | Return error string → agent selects alternative |
| Planning JSON parse error | Fallback plan (1 researcher, 1 turn) |
| Evaluation JSON parse error | Default `progress=50%`, `is_complete=False` |
| Report exceeds 30 KB | Chunked summarization (15 KB chunks) |

---

*Source: `app/orchestration/`, `app/core/`, `app/memory/`, `app/agents/`*
