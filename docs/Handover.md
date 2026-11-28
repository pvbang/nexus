# Nexus — Technical Handover & Architectural Specification

> **High-level architectural specification and operations handover guide**
> *Prepared for Core Engineering, DevOps, and Security teams.*
> *Version: 1.1.0-Spec | Release Date: 2026-07-06*

---

## PART 1: CAR LAYERED DESIGN MODEL & HARNESS ENGINEERING PHILOSOPHY

### 1.1. Harness Engineering in Nexus

Traditional agentic AI systems (such as AutoGPT or simple scripted loops) frequently suffer from runaway entropy, context window exhaustion, or infinite tool loops due to weak environmental awareness. Nexus addresses these failure modes through **Harness Engineering** — wrapping autonomous agents in an engineered control harness that strictly governs context budgets, permissions, execution boundaries, and automated recovery.

The architecture follows the **Control-Agency-Runtime (CAR)** decomposition:

```text
┌────────────────────────────────────────────────────────┐
│                   CONTROL LAYER                        │
│  - PromptBuilder (10 deterministic sections)           │
│  - Declarative Agent Catalog (app/agents/catalog/, 79) │
│  - Production Excellence Directives                    │
└──────────────────────────┬─────────────────────────────┘
                           ▼
┌────────────────────────────────────────────────────────┐
│                    AGENCY LAYER                        │
│  - GoalEngine (Sub-goal dependency tree)               │
│  - Metacognitive Loop (Stagnation detection)           │
│  - DivergentThinker (3 creative frames)                │
└──────────────────────────┬─────────────────────────────┘
                           ▼
┌────────────────────────────────────────────────────────┐
│                    RUNTIME LAYER                       │
│  - NexusExecutionPipeline (8 Phases)                   │
│  - TurnExecutor (Think → Discuss → Execute)            │
│  - CheckpointPersistence (PostgreSQL restore)          │
│  - Modular Lifespan (app/bootstrap/)                   │
└────────────────────────────────────────────────────────┘
```

### 1.2. Control Layer

- **PromptBuilder (`app/core/prompt_builder.py`):** Assembles the system prompt from 10 modular sections in a strict deterministic order. Preserving static prefixes maximizes prompt-cache hit rates on Anthropic Bedrock and OpenAI (dynamic per-turn content is always appended last):
  1. *Identity*: Agent persona and domain doctrine loaded from the declarative YAML catalog (`app/agents/catalog/`, 79 templates).
  2. *System Info*: Current timestamp, OS environment, and workspace directory.
  3. *Tool Catalog*: Alphabetically sorted MCP tool definitions for stable cache keys.
  4. *File Editing Rules*: Atomic file editing conventions (read-before-edit, targeted diffs).
  5. *Behavior Rules*: Mandatory operational discipline (no filler openers like "Great" or "Certainly"; relative file paths required).
  6. *Objective*: 5-step iterative execution framework (Roo-Code pattern).
  7. *Capabilities*: Task documentation conventions and privilege boundaries.
  8. *Response Format*: Strict structured JSON/Markdown output rules.
  9. *Skills Section*: Lazy-loaded catalog of applicable `SKILL.md` modules.
  10. *Dynamic Section*: Current turn context and peer outputs (placed last).
- **Production Excellence Directive:** Automatically injected across all agents to enforce senior engineering standards: no placeholder code, proper React error boundaries, multi-stage Dockerfiles, and parameterized SQL queries.

### 1.3. Agency Layer

- **GoalEngine (`app/core/goal_engine.py`):** Decomposes complex user goals into a hierarchical sub-goal tree with per-node states (`pending`, `active`, `completed`, `failed`) and explicit dependency edges.
- **Quality Checkpoints:** Domain-calibrated quality thresholds:
  - *Security / Pentest*: `0.80` (requires reproducible PoC evidence, not theoretical commentary).
  - *Research / Analysis*: `0.70` (requires verified primary sources and concrete citations).
  - *General / Simple*: `0.55`.

### 1.4. Runtime Layer

- **Modular FastAPI Bootstrap (`app/bootstrap/`):** Splits application startup and shutdown into focused modules (`security.py`, `channels.py`, `background.py`, `lifespan.py`), keeping `app/main.py` minimal and testable.
- **NexusExecutionPipeline (`app/orchestration/pipeline.py`):** Single unified entry point for every request, guaranteeing security guards, context aggregation (`app/core/context_pipeline.py`), unified event streaming (`app/core/event_stream.py`), and checkpointing.
- **CheckpointPersistence (`app/core/checkpoint_persistence.py`):** Saves execution state to PostgreSQL (`task_checkpoints`). After a process crash or container restart, the watchdog restores the exact turn position and agent state (retaining up to 3 checkpoints per task).

---

## PART 2: MULTI-AGENT ORCHESTRATION PIPELINE

`NexusExecutionPipeline` executes 8 structured phases from Phase 0 through Phase 7:

```text
[Phase 0: Context Aggregation] (Memory, KG, RAG, XSkill)
              │
              ▼
[Phase 1: Planning] (Select agents, build turn plans)
              │
              ▼
[Phase 2: Docs Generation] (Write TASK_BRIEF, ROE, TODO)
              │
              ▼
[Phase 3: Turn-Based Loop] (Think → Discuss → Execute)
              │
              ▼
[Phase 4: Evaluation] (Check quality, verify milestones)
              │
              ▼
[Phase 5: Evolution Analysis] (Analyze quality trajectory)
              │
              ▼
[Phase 6: Final Report] (Synthesize ACTIVITY.md)
              │
              ▼
[Phase 7: Summarization] (Deliver final answer to user)
```

### Phase 0: Smart Context Aggregation

- **Purpose:** Queries 7 knowledge sources concurrently via `ContextPipeline` (`app/core/context_pipeline.py`) with a 3-second per-source timeout to prevent stalls.
- **Relevance Scoring Formula:**
  $$\text{Score} = (\text{Keyword Overlap} \times 0.4) + (\text{Source Priority} \times 0.4) + (\text{Length Factor} \times 0.2)$$
  - *Source Priority*: `xskill` (90), `prev_task` (85), `active_recall` (70), `kg_context` (60), `memory_layers` (50).
- **Deduplication:** Computes pairwise token overlap; when overlap exceeds `0.6`, the lower-scoring snippet is dropped.
- **Budget Enforcement:** Truncates cleanly at sentence boundaries within the configured character budget (default 8 KB for simple tasks, 12 KB for complex tasks).

### Phase 1: Orchestrator Planning

- **Purpose:** Uses the core reasoning LLM to generate the execution plan.
- **Input Context:**
  - Original user request.
  - Compact agent catalog summary (~2 KB).
  - Aggregated memory context from Phase 0 (max 8 KB).
- **Output Plan JSON Schema:**
  ```json
  {
    "intent_analysis": "Analysis of the user's underlying objective",
    "task_type": "research|coding|analysis|creative|security|general",
    "complexity": "simple|medium|complex|expert",
    "selected_agents": [
      {
        "role": "agent_role",
        "name": "Agent Display Name",
        "primary_responsibility": "Core area of ownership"
      }
    ],
    "execution_plan": [
      {
        "turn": 1,
        "objective": "Turn 1 objective",
        "milestone": "Measurable milestone marking turn completion",
        "execution_mode": "parallel|sequential",
        "assignments": [
          {
            "agent_role": "agent_role",
            "task": "Detailed assignment instructions",
            "success_criteria": "Acceptance criteria for this assignment",
            "dependencies": ["prerequisite_role"],
            "tools_hint": ["suggested_tools"]
          }
        ]
      }
    ]
  }
  ```

### Phase 2: Task Documents Generation

Writes 3 living Markdown artifacts into `workspace_data/tasks/{task_id}/_context/`:
- `TASK_BRIEF.md`: Mission statement, technical constraints, and team roster.
- `ROE.md` (Rules of Engagement): Operational boundaries and quality standards. For security assessments, `RoeGenerator` automatically maps scope and MITRE ATT&CK techniques.
- `TODO.md`: Shared checklist (`[ ]` / `[x]`) updated continuously across turns.

### Phase 3: Turn-Based Loop

Each turn executes 3 sub-phases:
1. **Thinking Phase:** Each assigned agent receives its Identity prompt, turn assignment, and compressed prior turn context (`previous_context`, max 6 KB). Agents reason independently (`temperature=0.4`, tools disabled) and emit structured JSON covering strategy, risks, and planned tool calls, published to `ContextSharing`.
2. **Discussion Phase:**
   - *Round 1*: Agents review peer thinking from `ContextSharing` and submit structured JSON `challenges` and `supports`.
   - *Round 2*: Challenged agents respond with `rebuttals` or `adjustments` revising their approach.
   - *Synthesis*: The pipeline distills the debate into `agreed_approaches`, `unresolved_disagreements`, and `key_insights`.
3. **Execution Phase (`AgentWorker`):**
   - Agents execute tool-calling loops with activity-based timeouts and repetition guards (`ToolRepetitionDetector`, default `max_repetitions=5, window_size=30`).
   - **Context Condensation:** When message history exceeds 80 KB, middle messages are summarized into a compact factual digest while preserving the system prompt and recent turns.
   - **Output Capping:** Tool responses passed to the LLM are capped at 20 KB (with a hint to query full data via `activity_search`), while untruncated output is always logged in `ACTIVITY.md`.

### Phase 4: Evaluation

`NexusOrchestrator` grades turn outcomes against domain rubrics with deterministic non-overridable guardrails:
- Self-assessed progress `< 80%` forces `continue`.
- Progress gain `> 5%` with total progress `< 95%` forces `continue` (momentum preservation).
- Detected missing LLM credentials block premature completion and surface an actionable status.

### Phase 5: Evolution Agent

- `EvolutionAgent` (`app/orchestration/evolution_agent.py`) runs at `temperature=1.0` to identify blind spots and recurring failure trajectories.
- Computes a severity score from `0.0` to `1.0`.
- When `severity_score >= 0.8`, completion is blocked and corrective guidance is injected into the next turn's assignments.

### Phase 6 & Phase 7: Final Report & User Summarization

- **Final Report (`app/orchestration/final_report.py`):** Streams `ACTIVITY.md` in 30 KB chunks, runs multi-pass synthesis, and writes `FINAL_REPORT.md` with full technical findings, evidence, and recommendations.
- **User Summarization:** Condenses `FINAL_REPORT.md` into the user-facing response. Reports exceeding 30K characters are summarized in 15 KB sections and merged in a final synthesis pass (`temperature=0.3`, `max_tokens=32768`).

---

## PART 3: 3-LEVEL SUB-TASK DECOMPOSITION PIPELINE

Nexus decomposes work across 3 hierarchical levels:

```text
┌────────────────────────────────────────────────────────┐
│ LEVEL 1: Turn-Based Plan (Objectives & Milestones)     │
└──────────────────────────┬─────────────────────────────┘
                           ▼
┌────────────────────────────────────────────────────────┐
│ LEVEL 2: Agent Assignments (Topological Dependencies)  │
└──────────────────────────┬─────────────────────────────┘
                           ▼
┌────────────────────────────────────────────────────────┐
│ LEVEL 3: Subtask Delegation (delegate_task() tool)     │
└────────────────────────────────────────────────────────┘
```

### 3.1. Level 1: Turn-Based Decomposition

Determined by `NexusOrchestrator` based on task complexity:
- *Simple*: 1 agent, 1 turn.
- *Medium*: 2–3 agents, 2–4 turns.
- *Complex / Expert*: 3–7 agents, 3–10+ turns (with Divergent Thinking and adversarial debate).
- *Progression rule*: Early turns gather intelligence/context, middle turns analyze and execute, final turns verify and synthesize.

### 3.2. Level 2: Within-Turn Agent Assignments

- **Assignment Contract (`AgentAssignment`):**
  ```python
  @dataclass
  class AgentAssignment:
      agent_role: str           # e.g., "pentester", "developer"
      agent_name: str           # UI display name
      task_description: str     # Concrete deliverables
      success_criteria: str     # Acceptance criteria for the turn
      dependencies: list[str]   # Roles that must finish first
      tools_hint: list[str]     # Recommended tool categories
  ```
- **Topological Ordering:** In `sequential` mode, assignments are topologically sorted by `dependencies`. If a circular dependency is detected, the scheduler falls back safely to `parallel` execution. Downstream agents receive distilled upstream outputs (capped at 5 KB) via `ContextSharing`.

### 3.3. Level 3: Subtask Delegation (Nested Orchestration)

When an agent encounters a specialized sub-problem, it invokes `delegate_task()`:
- **Isolation:** Spawns a nested `SubagentDelegator` inheriting parent context summaries with its own bounded iteration loop (default `max_iterations=5`).
- **Depth Limit:** Hard maximum nesting depth of 3 (`Parent → Subtask → Sub-subtask`) to prevent runaway recursion.
- **Workspace Merge:** Upon completion, files from the subtask's `_work/` directory are copied back into the parent workspace prefixed by subtask ID to prevent collisions, and the subtask's `ACTIVITY.md` is appended to the parent log as a blockquote.

---

## PART 4: 4-LAYER PROGRESSIVE MEMORY (L0→L3) & DREAMING ENGINE

Nexus continuously distills raw interactions into structured long-term memory across 4 layers:

```text
┌────────────────────────────────────────────────────────┐
│ L3: Persona Synthesis (User & agent profiles)          │
└──────────────────────────▲─────────────────────────────┘
                           │ (Synthesized every 50 atoms)
┌────────────────────────────────────────────────────────┐
│ L2: Scene Aggregation (Coherent topical clusters)      │
└──────────────────────────▲─────────────────────────────┘
                           │ (Grouped 90s after L1)
┌────────────────────────────────────────────────────────┐
│ L1: Atom Extraction (PERSONA, EPISODIC, FACTUAL, etc.) │
└──────────────────────────▲─────────────────────────────┘
                           │ (Extracted every 5 turns)
┌────────────────────────────────────────────────────────┐
│ L0: Capture Tracker (Raw conversation event stream)    │
└────────────────────────────────────────────────────────┘
```

### 4.1. Layer Details

1. **L0 — Capture Tracker (`app/memory/layers/l0_capture.py`):** Captures raw session events into PostgreSQL and tracks warmup counts.
2. **L1 — Atom Extraction (`app/memory/layers/l1_extraction.py`):** Every 5 turns, scans up to 50 recent messages and extracts typed memory atoms (`PERSONA`, `EPISODIC`, `INSTRUCTION`, `FACTUAL`) with importance scores (`0.0–1.0`) and `pgvector` embeddings.
3. **L2 — Scene Aggregation (`app/memory/layers/l2_scenes.py`):** Runs 90 seconds after L1 to cluster semantically related atoms into topical scenes (e.g., "Docker Sandbox Configuration", "CVE-2026-23918 Analysis").
4. **L3 — Persona Synthesis (`app/memory/layers/l3_persona.py`):** Triggered every 50 new atoms; synthesizes structured Markdown profiles with up to 3 versioned backups for safe rollback.

### 4.2. Dreaming Engine (Offline Consolidation)

Runs every 6 hours (`app/memory/dreaming.py`):
- **Light Sleep:** Scans the past 30 days of messages and scores candidates:
  $$\text{Candidate Score} = 0.3\text{ (base)} + 0.2\text{ (user preference)} + 0.15\text{ (task completion)} + 0.1\text{ (code block)}$$
- **Deep Sleep:** Promotes candidates scoring `> 0.6` into persistent `MEMORY.md`.
- **REM Sleep:** Generates a dated narrative consolidation entry in `DREAMS.md`, deduplicated via truncated SHA-256 content hashes (first 16 hex chars).

### 4.3. Active Recall

Before every LLM reply, parallel recall runs with a 3-second timeout across:
- *Vector Search* (`pgvector` on `memory_atoms`),
- *Full-Text Search* (PostgreSQL `tsvector`),
- *File Search* (`MEMORY.md`, `USER.md`), and
- *Graph Search* (Knowledge Graph neighbors).

Merged top results are injected inside hidden `<recalled_memory>` tags (max 2,000 characters).

---

## PART 5: XSKILL CONTINUAL LEARNING

XSkill (`app/xskill/`) enables agents to accumulate and reuse verified operational knowledge:

```text
[Pre-Execution]
  └─ Retrieve proven workflows from skill DB (embedding similarity)
  └─ Inject into Agent prompt (top budget priority: 90)

[Task Execution (Turn Loop)]

[Post-Execution]
  └─ Trivial Task Gate (filter greetings / trivial runs)
  └─ ExperienceManager (action-level tactical lessons)
  └─ SkillBuilder (reusable phased workflows)
  └─ ExperienceCritique (5-dimension LLM-as-judge scoring)
  └─ TrajectoryCompressor (SFT training dataset export)
```

### 5.1. Learning Lifecycle

1. **Pre-Execution:** Matches incoming tasks against stored skills and experiences via embeddings and injects top workflows at priority 90.
2. **Post-Execution:**
   - *Trivial Task Gate*: Filters short greetings (`< 30` chars) and tool-free short replies (`< 300` chars).
   - *ExperienceManager*: Records tactical lessons (tool pitfalls, effective workarounds).
   - *SkillBuilder*: Extracts successful execution plans into reusable phased skills.
   - *ExperienceCritique*: Evaluates quality across Completeness, Correctness, Efficiency, Methodology, and Output Quality.
   - *TrajectoryCompressor*: Compresses trajectories into SFT-ready training records.

### 5.2. Beam Tree Search (`TreeSearch`)

Explores candidate skill compositions using beam search (`max_depth=3`, `branching_factor=3`, `beam_width=2`) to select optimal multi-step execution paths.

---

## PART 6: LLM PROVIDER LAYER & RESILIENCE

Implemented in `app/core/provider_fallback.py`, `app/core/circuit_breaker.py`, and `app/core/credential_pool.py` for continuous 24/7 operation:

### 6.1. Three-State Circuit Breaker (Per Provider)

```text
       ┌────────── Fail 5 times in 30s ──────────┐
       │                                         │
       ▼                                         │
 ┌───────────┐                             ┌─────┴─────┐
 │   OPEN    │ <─── Probe request fails ── │ HALF-OPEN │
 └─────┬─────┘                             └─────▲─────┘
       │                                         │
       └───────── Cooldown 60s passes ───────────┘
```

- **CLOSED:** Normal traffic. Five infrastructure errors (timeout, HTTP 5xx, 429, auth failure) within 30s trip the breaker to `OPEN`.
- **OPEN:** Fails fast and routes to the next provider in the fallback chain for 60s.
- **HALF-OPEN:** Allows a single probe request after cooldown; success resets to `CLOSED`, failure returns to `OPEN`.
- *Smart error classification*: Prompt syntax errors or content-policy rejections (HTTP 400) do **not** trip the circuit breaker.

### 6.2. Credential Pool & Cooldown Ladder

- **Credential Pool:** Round-robin rotation across multiple API keys per provider with a randomized starting index.
- **Cooldown Ladder:** Rate-limited keys (HTTP 429) step through `30s → 60s → 300s` cooldown intervals while traffic shifts to healthy keys.

### 6.3. Fallback Chain & Tool Message Flattening

Default chain:
$$\text{Core Provider (Bedrock/OpenAI)} \longrightarrow \text{Agent Provider (OpenRouter)} \longrightarrow \text{Kilo Gateway} \longrightarrow \text{Pollinations} \longrightarrow \text{g4f}$$

When failing over across provider families, tool call/result messages are automatically flattened into compatible text blocks so provider-specific schema constraints never break mid-turn execution.

---

## PART 7: 4-TIER EXECUTION MODEL & MCP TOOL SYSTEM

```text
┌────────────────────────────────────────────────────────┐
│ Tier 4: Self-Evolving Tool Factory                     │
│  - scaffold_custom_tool_module(), workflow DAGs        │
└──────────────────────────▲─────────────────────────────┘
                           │
┌────────────────────────────────────────────────────────┐
│ Tier 3: Cloud Infrastructure                           │
│  - cloud_exec(), cloud_provision() (AWS/Alibaba/GCP)   │
└──────────────────────────▲─────────────────────────────┘
                           │
┌────────────────────────────────────────────────────────┐
│ Tier 2: Remote Device Bridge                           │
│  - device_exec(), frida_run() (ADB/SSH devices)        │
└──────────────────────────▲─────────────────────────────┘
                           │
┌────────────────────────────────────────────────────────┐
│ Tier 1: Docker Security Toolkit                        │
│  - docker_exec() (nmap, sqlmap, jadx, nuclei)          │
└──────────────────────────▲─────────────────────────────┘
                           │
┌────────────────────────────────────────────────────────┐
│ Tier 0: In-Process Python                              │
│  - execute_code(), read_file(), write_file()           │
└────────────────────────────────────────────────────────┘
```

### 7.1. Execution Tiers

- **Tier 0 — In-Process Python:** Fast computation and workspace file I/O constrained to the backend process user.
- **Tier 1 — Docker Security Toolkit:** Isolated `nexus-security-toolkit` container preloaded with `nmap`, `masscan`, `sqlmap`, `jadx`, `apktool`, `nuclei`, `ffuf`, `tshark`, `pwntools`, and `impacket`, mounting task `_work/` to `/workspace`.
- **Tier 2 — Remote Device Bridge:** ADB/SSH connectivity to rooted test devices or emulators (`device_exec`, `device_push`, `device_pull`, `frida_run`).
- **Tier 3 — Cloud Infrastructure:** Isolated cloud CLI execution (`cloud_exec`) and ephemeral resource provisioning (`cloud_provision`) with automatic 1-hour TTL teardown.
- **Tier 4 — Self-Evolving Tool Factory:** Runtime generation, validation, and dynamic registration of custom Python MCP tools under `app/mcp/tools/custom/`.

### 7.2. Persistent Workflow DAG Engine

Workflows persisted in `.workflows.json` execute via Kahn's topological sort, parallel batching (`asyncio.gather` + semaphore capped at 3 concurrent steps), template interpolation (`{{var_name}}`, `{{step_name.output}}`), and per-step failure policies (`stop`, `continue`, `retry`).

---

## PART 8: SECURITY ARCHITECTURE & DEFENSE-IN-DEPTH

### 8.1. SSRF Guard (`app/security/ssrf_guard.py`)

- **DNS Pinning & Rebinding Protection:** Resolves all host IPs asynchronously via `socket.getaddrinfo` and validates every returned address against blocked CIDRs (preventing DNS round-robin bypasses).
- **Blocked Networks:** 21 IPv4/IPv6 private, loopback, link-local, carrier-grade NAT, and multicast ranges (`10.0.0.0/8`, `127.0.0.0/8`, `169.254.0.0/16`, `172.16.0.0/12`, `192.168.0.0/16`, `::1/128`, `fc00::/7`, `fe80::/10`, etc.).
- **Blocked Hosts:** `metadata.google.internal`, `metadata.goog`, `169.254.169.254`, `kubernetes.default.svc`, `host.docker.internal`.
- **Allowed Schemes:** Strictly `http` and `https`; blocks `file`, `ftp`, `gopher`, `ldap`, `dict`, `ssh`, `telnet`, `tftp`, `jar`.

### 8.2. Exploitation Chain Engine & Curiosity Driver (`app/security/exploitation_chain.py`)

- **Exploitation Chain Engine:** Correlates registered `SecurityFinding` records against `CHAIN_RULES` to detect compound escalation paths (e.g., `user_enumeration + no_rate_limit → CRITICAL`, `session_fixation + xss → CRITICAL`, `open_redirect + oauth_flow → CRITICAL`, `cloud_metadata_ssrf + iam_role_attached → CRITICAL`).
- **Curiosity Driver:** Automatically generates deep-dive follow-up checks (`CURIOSITY_TRIGGERS`) when findings such as SQLi, file upload flaws, or SSRF are confirmed, and flags superficial work across research/engineering tasks.

### 8.3. Fail-Closed Rules of Engagement (`app/security/roe_generator.py`)

- **Authorization Postures (`_authorization_posture`):**
  - `in_scope`: Target matches `pentest_scope.yaml`; authorization metadata is embedded in `ROE.md`.
  - `needs_proof`: Public target not declared in scope; requires explicit written authorization proof before active testing.
  - `self_attested`: Local lab environment attested by the operator.
- **Fail-Closed Downgrade:** If the orchestrator classifies a task as non-offensive (`BUILD`, `RESEARCH`, `ANALYZE`) while the ROE classifier flags `pentest`, the ROE is automatically downgraded to passive `intel` mode (observation only, exploitation tools blocked).

---

## PART 9: FRONTEND ARCHITECTURE & MULTI-CHANNEL ROUTER

### 9.1. Web Frontend (`/frontend`)

- **Zustand 5 State Stores:** Modular stores (`sessionStore`, `executionStore`, `processStore`, `authStore`, `realtimeStore`, `preferenceStore`) with focused chat subcomponents (`ChatPanel.tsx`, `ChatWelcomeScreen.tsx`, `ChatScrollControls.tsx`).
- **Real-Time Transport:** Unified backend `EventStream` (`app/core/event_stream.py`) delivering categorized SSE events (`lifecycle`, `reasoning`, `tool`, `collaboration`, `output`, `system`) alongside WebSocket synchronization (`/ws/chat/*`, `/ws/monitor`).
- **LRU File Cache:** Client-side LRU cache for artifact previews with 30-second refresh and visibility-aware invalidation.
- **Typed API Contract:** OpenAPI-to-TypeScript type generation via `scripts/generate-api-types.sh` / `make generate-types`.

### 9.2. Multi-Channel Message Router (`app/channels/`)

Acts as a unified omnichannel hub across 9 platforms (Telegram, Discord, Slack, WhatsApp, Email, SMS, Signal, Matrix, Webhook): normalizes inbound payloads into `IncomingMessage`, dispatches through `NexusExecutionPipeline`, and formats outbound replies per channel capabilities (e.g., Slack Block Kit, Telegram HTML).

---

## PART 10: ENGINEERING DOCTRINE

Operational engineering principles enforced across Nexus development:

1. **Teeth Tests:** Every invariant test (`ledger_verifier`, `secret_scanner`, `command_guard`, `test_security_guards.py`) must prove it fails when the bug is reintroduced (RED) and passes when fixed (GREEN).
2. **Comment-Plane Safety Boundary:** Autonomous agents without live human oversight may only act on reversible surfaces (drafts, comments, proposals) — never auto-merge, auto-release, or transfer funds without human approval.
3. **Confidence × Severity Gate:** Evaluators (`evolution_agent`, `metacognition`, code review) surface user-facing alerts only when findings meet both high confidence and `severity >= P2`; lower-signal findings are logged silently.
4. **Reason About Batches:** Parallel fan-out agents cannot observe peer discoveries during execution; every parallel batch must conclude with a mandatory **Synthesis Pass** to resolve contradictions and deduplicate findings.

---

## PART 11: CORE DATABASE SCHEMA (PostgreSQL / SQLAlchemy 2.0)

Core ORM entities defined in `app/models/database.py`:

```python
# 1. AgentModel — Specialist AI Agent
class AgentModel(Base, TimestampMixin):
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    role = Column(String(255), nullable=False)                  # researcher, developer, etc.
    status = Column(String(50), default="idle")                 # idle, active, busy, terminated
    personality = Column(Text, nullable=True)
    system_prompt = Column(Text, nullable=True)
    skills = Column(JSON, default=dict)
    tools = Column(JSON, default=list)
    config = Column(JSON, default=dict)
    llm_model = Column(String(100), default="auto")
    avatar = Column(String(50), nullable=True)
    expertise = Column(JSON, default=list)
    thinking_style = Column(Text, nullable=True)                # systematic, creative, analytical...
    background = Column(Text, nullable=True)
    parent_agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=True)
    swarm_id = Column(UUID(as_uuid=True), nullable=True)

# 2. TaskModel — Orchestrated Task
class TaskModel(Base, TimestampMixin):
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), default="pending")              # pending, decomposing, planning, executing, completed, failed
    priority = Column(Integer, default=5)
    user_id = Column(String(255), nullable=True)
    session_id = Column(String(255), nullable=True)
    parent_task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id"), nullable=True)
    swarm_id = Column(UUID(as_uuid=True), nullable=True)
    result = Column(JSON, nullable=True)
    error = Column(Text, nullable=True)
    metadata_ = Column(JSON, default=dict)
    last_heartbeat = Column(DateTime(timezone=True), nullable=True)
    heartbeat_count = Column(Integer, default=0)

# 3. TaskEventModel — Replayable Execution Events
class TaskEventModel(Base):
    id = Column(UUID(as_uuid=True), primary_key=True)
    task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)
    session_id = Column(String(255), nullable=True)
    event_type = Column(String(100), nullable=False)            # step, tool_start, tool_done, agent_spawn
    data = Column(JSON, nullable=True)
    sequence = Column(Integer, nullable=True)                   # Deterministic replay ordering

# 4. ConversationMessageModel — Full-Text Searchable Chat History
class ConversationMessageModel(Base):
    id = Column(UUID(as_uuid=True), primary_key=True)
    session_id = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False)                   # user, assistant, system, tool
    content = Column(Text, nullable=False)
    metadata_ = Column(JSON, nullable=True)
    is_compacted = Column(Boolean, default=False)               # Soft compaction preserving rewind capability
    compaction_group_id = Column(String(36), nullable=True)
    search_vector = Column(TSVECTOR, nullable=True)             # PostgreSQL tsvector FTS index
```

---

## PART 12: OPERATIONS, ERROR RECOVERY & HEALTH CHECKS

### 12.1. Automated Error Recovery Matrix

| Failure Scenario | Automated Recovery Mechanism |
| :--- | :--- |
| **LLM Request Timeout** | Triggers emergency context compression → retries up to `_MAX_TIMEOUT_RETRIES = 3` → fails over to the next provider in the Fallback Chain. |
| **Context Window Overflow** | Force-compresses middle messages into a concise digest → retries once. |
| **Orphan Tool Call (Missing Result)** | Detects unpaired `tool_use` blocks → injects a synthetic error `tool_result` → retries cleanly without corrupting LLM state. |
| **Agent Repetition / Stuck Loop** | `ToolRepetitionDetector` (`max_repetitions=5, window_size=30`) and stuck detector inject corrective guidance → trim history → force-stop on persistent escalation. |
| **Docker Sandbox Timeout** | Hard 600-second container execution ceiling → returns structured timeout error so the agent pivots strategies. |
| **Database Connection Loss** | SQLAlchemy pool `pre_ping` reconnects automatically → graceful error reporting if unavailable. |

### 12.2. Verification & Diagnostics Commands

```bash
# Inspect structured JSON backend error/warning logs
docker compose logs -f nexus | grep -E '"level":"error"|"level":"warning"'

# Detailed system health check (Doctor API)
curl http://localhost:8899/api/v1/doctor

# Background task observability metrics
curl http://localhost:8899/api/v1/system/background-metrics

# Run backend & frontend test suites
make test-backend
npm run test --prefix frontend
```
