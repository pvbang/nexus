# Nexus — Technical Documentation

**Autonomous Multi-Agent AI Orchestration Platform with Progressive Memory, Structured Debate & Continual Learning**

Version 1.1.0 | Architecture Reference | June 2026

---

## Executive Summary

Nexus is a production-grade, self-coordinating multi-agent AI platform engineered for complex, long-running autonomous workflows. It combines a turn-based orchestration pipeline, a two-round adversarial structured debate protocol, a 4-layer progressive memory system (L0→L3), continual learning (XSkill), a declarative YAML agent catalog (79 specialist templates), and 192+ MCP tools across 68 modules (63 eager-loaded + 5 lazy-loaded) — backed by a resilient multi-provider LLM layer with per-provider circuit breakers.

Unlike single-agent chat wrappers, Nexus coordinates multiple specialist agents through a deterministic `Think → Discuss → Execute → Evaluate` loop with quality-driven iteration. The platform is provider-agnostic, supports any OpenAI-compatible LLM endpoint, and includes an automatic free-tier fallback chain for uninterrupted operation.

**Technical Highlights:**
- **80,000+ lines of Python backend code** across 300+ modules, with modular FastAPI bootstrap (`app/bootstrap/`) and declarative agent templates (`app/agents/catalog/`)
- **192+ registered MCP tools** (68 modules) plus unlimited runtime tool generation via self-evolution
- **79 specialist agent templates** spanning engineering, security, science, business, and creative domains
- **13 defense-in-depth security layers**
- **9 omnichannel messaging adapters** (Telegram, Discord, Slack, WhatsApp, Email, SMS, Signal, Matrix, Webhook)
- **Zero-config deployment** — runs out of the box on free-tier inference without paid API keys

---

## Table of Contents

1. [System Architecture](#1-system-architecture)
2. [Harness Engineering & Design Philosophy](#2-harness-engineering--design-philosophy)
3. [Orchestration Pipeline](#3-orchestration-pipeline)
4. [Prompt Engineering & Context Pipeline](#4-prompt-engineering--context-pipeline)
5. [Memory System (L0→L3)](#5-memory-system-l0l3)
6. [XSkill Continual Learning](#6-xskill-continual-learning)
7. [LLM Provider Layer & Resilience](#7-llm-provider-layer--resilience)
8. [MCP Tool System](#8-mcp-tool-system)
9. [RAG Pipeline & Knowledge Graph](#9-rag-pipeline--knowledge-graph)
10. [Security Architecture (13 Layers)](#10-security-architecture-13-layers)
11. [Cognitive Upgrade (Self-Awareness, Metacognition, Divergence)](#11-cognitive-upgrade-self-awareness-metacognition-divergence)
12. [Frontend Architecture](#12-frontend-architecture)
13. [Infrastructure & Deployment](#13-infrastructure--deployment)
14. [API Reference & Multi-Channel](#14-api-reference--multi-channel)
15. [Performance, Scalability & Observability](#15-performance-scalability--observability)
16. [Future Development Roadmap](#16-future-development-roadmap)
- [Appendix A: Subsystem Technical Details](#appendix-a-subsystem-technical-details)
- [Appendix B: Configuration Reference](#appendix-b-configuration-reference)
- [Appendix C: Database Entity Relationship](#appendix-c-database-entity-relationship)
- [Appendix D: Execution Tiers Detail](#appendix-d-execution-tiers-detail)
- [Appendix E: Codebase Metrics](#appendix-e-codebase-metrics)

---

## 1. System Architecture

### 1.1. High-Level Architecture

Nexus is structured into 5 architectural layers communicating over REST, SSE (`EventStream`), and WebSocket:

**Layer 1 — Presentation (Frontend)**
React 19 + TypeScript 5.7 + Vite 6 + Zustand 5 + Tailwind CSS. 20+ routes covering Chat, Dashboard, Agents, Tasks, Knowledge Graph, XSkill, Artifacts, Skills, Process Transparency, Analytics, Terminal, and Admin panels. Real-time updates flow via SSE streaming and WebSocket channels, with generated API contracts (`scripts/generate-api-types.sh`).

**Layer 2 — Orchestration (Core Intelligence)**
`NexusExecutionPipeline` coordinates every execution turn. Core components include `ContextPipeline` (`app/core/context_pipeline.py`) wrapping `SmartContextAggregator` (7 parallel sources), `EvolutionAgent`, `NexusOrchestrator` (planning & rubric evaluation), `TurnExecutor` (`Think → Discuss → Execute`), `AgentWorker` (unbounded tool loops with activity-based timeouts and repetition detection), `ContextSharing`, `GoalEngine`, and `SelfReflection`.

**Layer 3 — Intelligence Services**
4-layer progressive memory (`L0 Capture → L1 Atoms → L2 Scenes → L3 Persona` + Dreaming Engine), XSkill continual learning (skills, experiences, critique, trajectory compression, beam tree search), 68 MCP tool modules (192+ tools including `self_evolve`), declarative YAML agent catalog (`app/agents/catalog/`), and hybrid RAG + GraphRAG with auto-ontology generation.

**Layer 4 — LLM Infrastructure**
Multi-provider gateway supporting 8+ providers (Bedrock, OpenAI, Gemini, OpenRouter, Kilo, Pollinations, g4f, Local). Includes per-provider circuit breakers, fallback chain (`Core → Agent → Kilo → Pollinations → g4f`), model-specific timeouts, structural smart routing, round-robin credential pools, and Anthropic prompt-cache optimization (~75% input cost reduction).

**Layer 5 — Data & Execution**
PostgreSQL 16 + `pgvector` (19 Alembic migrations, 22 tables), Redis 7+ (Pub/Sub + response cache), Public Gateway (port 18800, 300s proxy timeout), modular FastAPI lifespan (`app/bootstrap/`), and optional OpenClaw execution sandbox.

**Core Infrastructure Services:** `TaskQueue` (bounded FIFO), `RateLimiter` (Redis sliding-window), `BackgroundMetrics`, `SessionManager`, `TaskWatchdog`, `CheckpointPersistence`, `EventStream` (`app/core/event_stream.py`), and `LongMessageProcessor` (chunked 500K-char ingestion).

**Security:** 13-layer defense-in-depth spanning `CommandGuard`, `SSRFGuard`, `ToolPolicy`, `ToolGuard`, `ExfiltrationGuard`, `SecretRedaction`, `RateLimiter`, `SessionMutex`, `ApprovalWorkflow`, `AuditLogging`, `AtomicWrites`, `CircuitBreaker`, `ResourceMonitor`, and fail-closed JWT authentication.

### 1.2. Technology Stack

| Layer | Technology | Version |
|-------|------------|---------|
| **Backend** | Python / FastAPI / Uvicorn / SQLAlchemy 2.0 | 3.12+ |
| **Database** | PostgreSQL + `pgvector` | 16 |
| **Cache & Bus** | Redis (Pub/Sub + Response Cache) | 7+ |
| **Frontend** | React / TypeScript / Vite / Zustand / Tailwind CSS | 19 / 5.7 / 6 / 5 |
| **LLM SDKs** | LiteLLM + `AsyncOpenAI` | Latest |
| **Embeddings** | Sentence-Transformers / OpenAI / Bedrock Titan / Qwen3-Embedding | — |
| **RAG** | LangChain chunking + `pgvector` + FTS + GraphRAG | — |
| **Tool Protocol** | MCP (stdio + HTTP + OAuth 2.1 PKCE) | — |
| **Sandbox** | Docker + IronClaw (Rust binary) | — |
| **Scheduling** | APScheduler + croniter | — |
| **Logging** | `structlog` (structured JSON) | — |
| **Deployment** | Docker Compose (5 services) + GitHub Actions CI | — |
| **Browser Automation** | Playwright + `browser-use` | — |
| **Code Parsing** | Tree-sitter (AST extraction) | — |
| **Document Ingestion** | MarkItDown (50+ formats, OCR) | — |

### 1.3. Service Architecture

| Service | Port | Role |
|---------|------|------|
| **Nexus** (All-in-One) | 8899 | FastAPI backend + Vite React SPA |
| **Public Gateway** | 18800 | Minimal public API surface (300s proxy timeout) |
| **PostgreSQL** | 5433 | Persistent storage + `pgvector` + Full-Text Search |
| **Redis** | 6380 | Response cache + Pub/Sub message bus |
| **OpenClaw** | 18789 | Sandbox execution & channel bridge (optional) |

---

## 2. Harness Engineering & Design Philosophy

Nexus is built on **Harness Engineering** — shaping the environment around AI agents so they execute reliably over long horizons. The harness sits at the intersection of context engineering, evaluation, observability, orchestration, safe autonomy, and modular software architecture.

### 2.1. Harness Architecture (CAR Decomposition)

Following the **Control-Agency-Runtime (CAR)** framework:

- **Control Layer:**
  - Modular system prompt assembly (`PromptBuilder`, 10 deterministic sections for stable cache prefixes)
  - Role-specific behavioral templates (`app/agents/catalog/*.yaml`, 79 specialists)
  - Mandatory Production Excellence Directive across all agents
  - Strict Response Rules (no filler openers, mandatory relative file paths, no permission-seeking for obvious steps)
  - Intelligence Verification Doctrine for security and research roles
- **Agency Layer:**
  - `GoalEngine`: Autonomous sub-goal decomposition with dependency tracking
  - `SelfReflection`: Domain-calibrated quality thresholds (security `0.80`, research `0.70`, general `0.55`)
  - `MetacognitiveAgent`: 6-point root-cause analysis on stagnation
  - `DivergentThinker`: 3 distinct creative thinking frames for complex/expert tasks
  - `EvolutionAgent`: High-temperature quality advisor (`severity >= 0.8` blocks completion)
- **Runtime Layer:**
  - `NexusExecutionPipeline`: Single entry point for every request
  - `TurnExecutor`: Deterministic `Think → Discuss → Execute → Evaluate` loop
  - `CheckpointPersistence`: PostgreSQL crash recovery (max 3 checkpoints/task)
  - `TaskWatchdog`: Heartbeat monitoring and stale task recovery
  - Infrastructure backoff (`30s → 60s → 120s`, capped at 5 minutes) on consecutive total failures

### 2.2. Context Engineering Principles

Context is treated as a **working memory budget**, never an unbounded dump:

| Principle | Implementation |
|-----------|----------------|
| **Budget-aware allocation** | `ContextBudgetAllocator` scores sections by priority × relevance and distributes budgets proportionally |
| **Smart truncation** | Cuts cleanly at sentence boundaries rather than arbitrary mid-token slices |
| **KV-cache locality** | Deterministic section ordering keeps Anthropic/OpenAI static prefixes cache-hot |
| **Filesystem memory** | Task workspace (`_context/`, `_work/`) acts as durable single source of truth across turns |
| **Context ledger** | Append-only structured JSONL entries per agent per turn |
| **Epoch compression** | Compresses every 10 turns into structured epoch summaries for 100+ turn tasks |
| **Useful failures in-context** | Failed attempts and reasons stay visible so agents avoid repeating mistakes |

### 2.3. Agent Identity & Behavioral Templates

Nexus ships **79 specialist templates** organized declaratively in 6 YAML manifests under `app/agents/catalog/` (`core.yaml`, `engineering.yaml`, `security.yaml`, `business.yaml`, `science_research.yaml`, `creative_humanities.yaml`) loaded by `app/agents/catalog_loader.py`:

- **Core / Foundational (12):** Core, Researcher, Developer, Analyst, Writer, Coordinator, Judge, Critic, Architect, Debugger, Orchestrator, Assistant
- **Security Operations (5):** Pentester, Recon Specialist, Exploit Developer, DevOps, Vulnerability Researcher
- **Specialized Technical (7+):** Frontend Developer, Backend Developer, Database Engineer, Data Scientist, UX Designer, Project Manager, QA Engineer
- **Business & Finance (5+):** Quantitative Trader, Macro Economist, Legal Advisor, Business Strategist, Accountant
- **Creative & Multimodal (5+):** Multimodal Creator, Audio Producer, Linguist, Storyteller, Curriculum Designer
- **Humanities & Social (5+):** Geopolitician, Historian, Psychologist, Philosopher, Sociologist
- **STEM Non-Software (5+):** Medical Researcher, Earth Scientist, Physicist, Mechanical/Civil Engineer, Astronomer
- **Intelligence & Security Operations (13+):** OSINT Collector, Threat Hunter, Forensics Analyst, Counter-Intelligence, Network Analyst, SIGINT, FININT, Cyber Warfare, Social Engineering, Dark Web Analyst, Malware Analyst, Crypto Analyst, Security Reviewer
- **Creative Ideation & Everyday Specialists (10+):** Hypothesis Generator, Scientific Critic, Idea Ranker, Idea Evolver, Proximity Mapper, Meta Reviewer, Educator, Chef, Travel Planner, Crisis Manager

Each template declares authorization posture, operating doctrine, domain methodologies (OWASP, MITRE ATT&CK, NATO source grading, FATF, CVSS), verification hierarchy, prohibited actions, thinking style, expertise tags, and scoped tool sets.

### 2.4. Production Excellence Standards

| Category | Enforced Standards |
|----------|--------------------|
| **Web Applications** | Modern frameworks (React/Next.js/FastAPI), responsive layouts, error boundaries, env config, auth, clean DB schema |
| **Security Audits** | 10-point rubric: reproducible PoCs, exact version fingerprinting, attack chains, concrete remediation |
| **APIs** | OpenAPI schemas, proper HTTP semantics, rate limiting, pagination, versioning |
| **DevOps** | Multi-stage Docker builds, health checks, graceful shutdown, structured logging |
| **Data Analysis** | Statistical rigor, visualization, confidence intervals, reproducible scripts |

### 2.5. Self-Solving Strategy (Roo-Code Pattern)

1. Analyze full requirements before acting
2. Execute incrementally, step by step
3. Verify every step via real tool output
4. Adapt on failure — attempt at least 3 distinct approaches before declaring a blocker
5. Deliver a decisive final outcome without ending in unnecessary follow-up questions

### 2.6. Evaluation & Quality Enforcement

**Deterministic guardrails (non-overridable by LLM):**
- `progress < 80%` → never mark complete
- `progress delta > 5%` → always continue (preserve momentum)
- `evolution severity >= 0.8` → must continue
- Missing LLM credentials → block premature completion
- `empty_turn_count > 2` → force strategy pivot
- Stagnation (`< 3%` variance over 3+ turns) → trigger `MetacognitiveAgent`

**Self-Reflection Checkpoints:**
- Trigger every 3 rounds or 6 tool calls
- Apply domain rubrics (including a 10-criteria security rubric)
- Detect failure loops (same endpoint failing 3+ times, identical tool loops caught by `ToolRepetitionDetector`)

### 2.7. Research Foundations

Informed by industry research including Anthropic's long-running agent harness papers, OpenAI's harness engineering patterns, LangChain's runtime/harness separation, HumanLayer's 12-Factor Agents, Thoughtworks' Harness Engineering, the CAR decomposition model, and Manus.im's KV-cache/filesystem memory lessons.

---

## 3. Orchestration Pipeline

### 3.1. `NexusExecutionPipeline`

Single unified entry point for all tasks:

- **Phase 0 — Smart Context Aggregation:** Parallel fetch via `ContextPipeline` across 7 sources (`memory_layers`, `knowledge_graph`, `RAG`, `XSkill`, `history`, `user_memory`, `active_recall`) with 3s per-source timeout, weighted relevance scoring `(keyword_overlap * 0.4) + (source_priority * 0.4) + (length_factor * 0.2)`, 0.6 token-overlap deduplication, and 8–12 KB budget cap.
- **Phase 0.5 — Evolution Agent Analysis:** Lazily initialized advisor inspecting workspace truth (`TASK_BRIEF`, `TODO`, `DECISIONS`, file tree) and past quality trajectory (deduplicating up to 30 prior suggestions).
- **Phase 1 — Orchestrator Planning:** Selects specialists from the 79-template YAML catalog, builds turn plans with acceptance criteria, and leverages `InfrastructureMap` for live environment awareness.
- **Phase 1.5 — Security Plan Enforcement:** Ensures required specialist coverage on authorized security tasks.
- **Phase 1.6 — Divergent Thinking (Complex/Expert Tasks):** Generates 3 contrasting strategies in parallel (`temperature=1.0`) across `production_excellence`, `unconventional`, and `reverse` frames; selects and injects the winning strategy.
- **Phase 2 — Worker Creation:** Instantiates `AgentWorker` instances from templates and dynamically spawns any newly assigned roles mid-task.
- **Phase 3 — Turn-Based Loop:**
  - *Think*: Parallel reasoning (`temperature=0.4`, `max_tokens=2048`, tools off)
  - *Discuss*: Up to 2 rounds (`Challenge + Support → Rebuttal → Synthesis`)
  - *Execute*: `AgentWorker` tool loop with activity-based timeout, 20 KB LLM output cap (full output in `ACTIVITY.md`), and repetition guards
  - Records `LEDGER.jsonl`, updates `TODO.md` / `DECISIONS.md`, and saves PostgreSQL checkpoints
- **Phase 4 — Evaluation:** Grades turn outcomes, checks guardrails, and invokes `MetacognitiveAgent` on stagnation.
- **Phase 5 — Final Report Generation:** Always runs; reads `TASK_BRIEF`, `ROE`, `TODO`, and full `ACTIVITY.md` in 30 KB chunks with multi-pass verification to write `FINAL_REPORT.md`.
- **Phase 5.5 — Background Processing (Tracked Fire-and-Forget):** L0→L3 memory extraction, XSkill accumulation, GraphRAG entity indexing, and ontology generation.
- **Phase 6 — User Summarization:** Summarizes `FINAL_REPORT.md` (15 KB chunked map-reduce when `> 30K` chars) and streams tokens via SSE.
- **Phase 7 — Checkpoint Persistence:** Stores up to 3 PostgreSQL checkpoints per task for crash-safe resumption.

### 3.2. Structured Discussion Protocol

- **Round 1 (Challenge + Support):** Each agent critiques peer reasoning for blind spots/flaws and affirms sound approaches.
- **Round 2 (Rebuttal):** Challenged agents defend with evidence or accept corrections and adapt.
- **Synthesis:** Distills `agreed_approaches`, `unresolved_disagreements`, and `key_insights`.

### 3.3. Agent Worker Execution

- Unbounded tool rounds with safety ceiling and activity-based timeout
- 20 KB tool output cap in LLM messages (untruncated fidelity in `ACTIVITY.md`)
- `ToolRepetitionDetector` (`max_repetitions=5, window_size=30`) + self-reflection stuck escalation
- Peer visibility: full peer thinking + 5 KB distilled peer results + discussion synthesis

### 3.4. Evolution Agent

Runs at `temperature=1.0` to identify up to 3 blind spots, 3 concrete improvements, and 2 challenge questions per turn. Blocks completion whenever `severity >= 0.8`.

### 3.5. Task Decomposition Architecture

| Level | Scope | Mechanism |
|-------|-------|-----------|
| **L1** | Turn-Based | Orchestrator defines turn count, objectives, and milestones |
| **L2** | Within-Turn | Topologically ordered agent assignments (`parallel` / `sequential`) |
| **L3** | Sub-Delegation | Agents spawn nested subagents via `delegate_task()` (max depth 3) |

**Complexity routing:** Simple (1 agent, 1 turn) · Medium (2–3 agents, 2–4 turns) · Complex (3–7 agents, 3–10 turns) · Expert (3–7+ agents, quality-gated turns + divergent thinking).

### 3.6. Context Ledger & Epochs

- **`LedgerEntry` (per agent per turn):** `turn`, `agent_role`, `agent_name`, `did_what` (≤ 800 chars), `key_data`, `tools_used`, `success`, `output_chars`, `blockers`, `truncated_topics`.
- **`EpochSummary` (every 10 turns):** Role-structured summary, accumulated `key_data`, active roles, and progress trajectory — enabling 100+ turn executions without context collapse.

### 3.7. Context Sharing & Budget Management

| Consumer | Thinking | Results | Tool Outputs |
|----------|----------|---------|--------------|
| **Peer Agents** | Full (typically < 2 KB each) | Capped at 5 KB (tail-priority conclusion extraction) | Not shared |
| **Orchestrator** | Full | Capped at 8 KB | Summary only |
| **`ACTIVITY.md`** | Full | Unlimited | Full |
| **Frontend Events** | Capped at 2 KB | Capped at 500 chars | Tool name + status |

### 3.8. Subagent Delegation

Injects parent `TASK_BRIEF.md`, `TODO.md`, `ACTIVITY.md` tail (12 KB), and ledger summary; prevents duplicate work when token overlap `> 60%`; merges subtask `_work/` files with subtask ID prefixes and appends subtask `ACTIVITY.md` as a blockquote; salvages partial work on failure.

---

## 4. Prompt Engineering & Context Pipeline

### 4.1. Modular Prompt Assembly (`PromptBuilder`)

10 sections assembled in strict deterministic order for prompt-cache stability:

| # | Section | Source | Cacheability |
|---|---------|--------|--------------|
| 1 | **Identity** | YAML catalog templates (`app/agents/catalog/`) | Static (per role) |
| 2 | **System Info** | Current date/time, OS, working directory, hostname | Semi-static |
| 3 | **Tool Catalog** | Deterministically sorted MCP registry definitions | Semi-static |
| 4 | **File Editing Rules** | Read-before-edit and atomic patch conventions | Static |
| 5 | **Behavior Rules** | Role behaviors, deployment rules, production excellence | Static (per role) |
| 6 | **Objective** | 5-step Roo-Code iterative execution framework | Static |
| 7 | **Capabilities** | Task docs, autonomy rules, tool availability | Semi-static |
| 8 | **Response Format** | Strict formatting, citation, and anti-filler rules | Static |
| 9 | **Skills Section** | Lazy-loaded `SKILL.md` catalog | Dynamic |
| 10 | **Dynamic Sections** | `skill_context`, profile, reasoning modifier | Dynamic (always last) |

### 4.2. Agent Context Distribution (7-Phase Pipeline)

- **Phase 0 (Context Aggregation):** Source priorities — `xskill` (90), `prev_task` (85), `active_recall` (70), `kg_context` (60), `memory_layers` (50), `active_memory` (40). Effective score: `priority * 0.6 + relevance * 0.4`, proportional allocation (min 200 chars, max 8,000 chars per section), sentence-boundary truncation.
- **Phase 1 (Planning):** System prompt + user message + agent catalog (~2 KB) + memory context (≤ 8 KB).
- **Phase 2 (Task Docs):** Writes `TASK_BRIEF.md`, `ROE.md`, and `TODO.md`.
- **Phase 3A–3C (Think / Discuss / Execute):** Progressive peer sharing with 20 KB tool caps and full `ACTIVITY.md` logging.
- **Phase 4–7 (Evaluate / Evolution / Final Report / User Summary):** Rubric evaluation (`temp=0.2`), evolution critique (`temp=1.0`), 30 KB chunked final synthesis, and streamed user summary (`temp=0.3`, `max_tokens=32768`).

### 4.3. Strict Response Rules

- Forbidden filler openers (`Great`, `Certainly`, `Sure`, `Of course`, `Absolutely`)
- Relative file paths mandatory in all code references
- Include 3–5 lines of surrounding context for code edits
- Never ask permission for obvious next execution steps
- Ground all findings in verified tool output and real URLs

### 4.4. Reasoning Effort Control

Six session-configurable levels via `/think [level]` (default: `XHIGH`):

| Level | Behavior | Use Case |
|-------|----------|----------|
| `OFF` | Direct answer without explanation | Instant lookups |
| `MINIMAL` | 1-sentence rationale | Simple Q&A |
| `LOW` | 2–3 sentence reasoning | Standard queries |
| `MEDIUM` | Balanced explanation | Everyday work |
| `HIGH` | Detailed step-by-step breakdown | Complex engineering |
| `XHIGH` | Exhaustive trade-off and edge-case analysis | Security audits, research |

### 4.5. Environment & Infrastructure Awareness

Injected into prompts from parallel runtime probes (5s timeout each) and `InfrastructureMap`: Python/Node/Docker/Git versions, available ports, configured LLM/cloud providers, toolset health, execution tier availability (Tier 0–4), and the **Self-Bootstrap Doctrine** (install missing dependencies or scaffold missing tools rather than downgrading to toy demos).

### 4.6. Lazy Skill Loading

Skills are listed by name and one-line summary in the prompt; full `SKILL.md` content is loaded on demand only when relevant, saving ~50 KB of prompt tokens per turn.

---

## 5. Memory System (L0→L3)

### 5.1. Architecture Overview

- **L3 — Persona Synthesis:** Structured Markdown user/agent profiles, versioned with up to 3 backups, refreshed every 50 new atoms.
- **L2 — Scene Aggregation:** Clusters L1 atoms into up to 15 active topical scenes, running 90s after L1 stabilization.
- **L1 — Atom Extraction:** Extracts typed atoms (`PERSONA`, `EPISODIC`, `INSTRUCTION`, `FACTUAL`) every 5 turns (up to 50 messages/batch), scored `0.0–1.0` with `pgvector` embeddings and `0.85` dedup threshold.
- **L0 — Capture Tracker:** Tracks raw session message counts and warmup thresholds.

### 5.2. Multi-Source Parallel Recall

- Modes: `MESSAGE` (current), `RECENT` (current + last 3), `FULL` (entire session with optional LLM query refinement).
- Sources queried in parallel: `pgvector` semantic similarity, PostgreSQL `tsvector` FTS, `MEMORY.md` / `USER.md` file match, and Knowledge Graph entity lookup.
- Filtered (`min_relevance >= 0.3`), deduplicated by content hash, capped at top 5 results / 2,000 chars inside `<recalled_memory>` tags.

### 5.3. Dreaming Engine (Offline Consolidation)

Runs every 6 hours:

| Phase | Role | Algorithm |
|-------|------|-----------|
| **Light Sleep** | Scan past 30 days for candidate memories | `0.3 (base) + 0.2 (preference) + 0.15 (completion) + 0.1 (length) + 0.1 (code)` |
| **Deep Sleep** | Promote high-scoring candidates to `MEMORY.md` | Threshold `> 0.6` (`HIGH_IMPORTANCE`, `REPEATED_REFERENCE`, `USER_PREFERENCE`, `TASK_OUTCOME`) |
| **REM Sleep** | Synthesize dated narrative journal into `DREAMS.md` | Deduplicated via 16-char SHA-256 content hashes |

### 5.4. Active Recall

Before each LLM response, extracts 3–5 search terms, runs parallel 4-source recall with a 3-second graceful timeout, and injects top memories transparently.

### 5.5. Additional Memory Components

`GraphRAG`, `OntologyGenerator`, `UserMemory`, `EntityExtractor`, `GraphUpdater`, `SurgicalEditor` (precision atom updates/deletes), and ephemeral `TaskWorkingMemory`.

---

## 6. XSkill Continual Learning

### 6.1. Engine Architecture

- **Pre-Execution (`retrieve_knowledge`):** Retrieves matching skills (embedding similarity) and experiences (pattern match) and injects them at priority 90.
- **Post-Execution (`accumulate_knowledge`):** Filters via Trivial Task Gate, then invokes `ExperienceManager`, `SkillBuilder`, `ExperienceCritique` (5-dimension LLM-as-judge), and `TrajectoryCompressor` (SFT export).

### 6.2. Core Components

| Component | Responsibility |
|-----------|----------------|
| `SkillBuilder` | Extracts reusable multi-phase task workflows |
| `ExperienceManager` | Captures action-level tactical lessons |
| `ExperienceCritique` | 5-dimension quality grading |
| `TrajectoryCompressor` | Compresses execution trajectories into SFT training data |
| `TreeSearch` | Beam search (`max_depth=3`, `branching_factor=3`, `beam_width=2`) |
| `Embedding` | Semantic similarity indexing |

### 6.3. Trivial Task Gate

Filters greetings (`< 30` chars), short tool-free responses (`< 300` chars), and no-op runs to keep the skill database high-signal.

### 6.4. Built-in Skills Library (40 Skills)

Covers API building, architecture diagrams, browser automation, code review, coding-agent delegation, content writing, data analysis, domain intelligence, GitHub CLI workflows, Himalaya email, Jupyter live kernels, Kanban orchestration, MCP authoring, Node/Python debugging, project deployment, report generation, deep research, SQL engineering, subagent development, system administration, systematic debugging, TDD, webhooks, and implementation planning. Custom skills can be created at runtime via `scaffold_skill()` and loaded immediately with `reload_skills()`.

---

## 7. LLM Provider Layer & Resilience

### 7.1. Multi-Provider Support

Built on LiteLLM + `AsyncOpenAI`, supporting any OpenAI-compatible `/v1/chat/completions` provider:

| Provider | Example Models | Timeout | Free Tier |
|----------|----------------|---------|-----------|
| **AWS Bedrock** | Claude Opus/Sonnet, Llama, Titan | 900s | Paid |
| **OpenAI** | GPT-4o, GPT-4o-mini, GPT-4.1 | 60–120s | Paid |
| **Google Gemini** | `gemini-2.0-flash`, `gemini-2.5-flash` | 90s | Free tier available |
| **OpenRouter** | 100+ hosted models | Variable | Partial |
| **Kilo Gateway** | `kilo-auto/free`, `nemotron-120b` | 900s | Yes (200 req/hr/IP) |
| **Pollinations** | `openai`, `mistral`, `llama`, `qwen` | 900s | Yes (unlimited) |
| **g4f (GPT4Free)** | Multi-provider anonymous | 900s | Yes |
| **Local (Ollama/vLLM)** | Qwen, Llama, Mistral | 900s | Yes (self-hosted) |

### 7.2. LLM Client Architecture

- API key resolution order: explicit → provider-native env var → `CORE_LLM_API_KEY` (60s TTL cache)
- Retry loop (`MAX_RETRIES=3`, exponential backoff `1s → 30s` with 0.25 jitter)
- Global concurrency semaphore (default 5 concurrent calls)
- Deterministic tool sorting, JSON auto-repair, and `tool_use`/`tool_result` pairing sanitization
- Context window detection (`model_context.py`): env override → LiteLLM registry (700+ models) → family patterns → 128K fallback

### 7.3. Per-Provider Circuit Breaker

- `CLOSED → OPEN`: 5 infrastructure errors in 30s (timeout, HTTP 5xx, 429, auth)
- `OPEN → HALF_OPEN`: After 60s cooldown, permits 1 probe request
- `HALF_OPEN → CLOSED / OPEN`: Probe result determines reset or re-open
- Logic/schema errors (HTTP 400, content policy) never trip the breaker

### 7.4. Provider Fallback Chain (`FallbackLLMClient`)

Up to 15 provider attempts per request: respects circuit breaker & stepped cooldown ladder (`30s → 60s → 300s`), flattens tool messages when crossing provider families, rotates credentials on 429, and trims context on overflow.

### 7.5. Credential Pool

Round-robin key rotation with randomized start index, 120s rate-limit cooldown per key, best-effort shortest-cooldown fallback when all keys are cooling, and last-4-character key masking in logs.

### 7.6. Smart Model Routing

Purely structural heuristics (zero LLM latency): messages `≤ 160` chars, `≤ 28` words, single line, without code/URLs, and `< 10%` special characters route to the fast/cheap tier; everything else stays on the primary model.

### 7.7. Cost Optimization

Prompt caching (~75% savings), 60s API key cache, credential pool rotation, emergency context trimming, Tree-sitter smart condensation, model-specific timeouts, and zero-cost free-tier fallback.

### 7.8. Zero-Key Free API Setup

Works out of the box with Kilo Gateway (`https://api.kilo.ai/api/gateway/v1`), Pollinations AI (`https://text.pollinations.ai/openai`), GPT4Free (`g4f`), local `Qwen3-Embedding-0.6B` embeddings, and integrated DuckDuckGo web search.

---

## 8. MCP Tool System

### 8.1. Overview

68 tool modules provide **192+ registered tools** over the Model Context Protocol (63 auto-registered at startup + 5 lazy-loaded via `load_tool_module`: `cloud_exec`, `deployment`, `device_bridge`, `docker_exec`, `interactive`). Tool modules self-register cleanly with import-tolerance so optional dependencies never break startup. Three helper modules (`search_engines`, `search_orchestrator`, `search_scoring`) power 15 search adapters internally, and deprecated `complete_task` is intentionally unregistered.

| Category | Modules | Tools |
|----------|---------|-------|
| **File & Code** | `filesystem`, `file_edit`, `search_patch`, `code_navigation`, `git` | 22 |
| **Search & Web** | `web`, `rag`, `activity_search`, `session_search`, `http_request` | 13 |
| **Execution & Build** | `terminal`, `test_tools`, `project_tools`, `dev_server_tools` | 13 |
| **Browser** | `browser`, `browser_ai` | 8 |
| **Docker & Containers** | `docker_tools`, `deployment`, `docker_exec` (lazy) | 10 |
| **Network & Monitoring** | `network`, `monitoring_tools`, `public_link_setup` | 13 |
| **Cloud & Device (lazy)** | `cloud_exec`, `device_bridge` | 6 |
| **Data & Output** | `data`, `database`, `chart`, `document_converter`, `archive` | 15 |
| **Communication** | `email`, `email_inbox`, `email_diagnostics`, `telegram`, `communication`, `external_channels_tools`, `notify`, `interactive` (lazy) | 11 |
| **Docs & CI/CD** | `documentation_tools`, `cicd_tools` | 6 |
| **GitHub & Bounty** | `github_tools`, `bounty_tools` | 12 |
| **Security & Intelligence** | `security_scan_tools`, `intelligence_tools`, `malware_tools`, `api_testing_tools`, `audit_log` | 15 |
| **Blockchain** | `blockchain_tools` | 3 |
| **Task & Workflow** | `task_docs`, `workflow_tools`, `schedule` | 12 |
| **Todo** | `todo` | 4 |
| **Agent & Skills** | `delegate`, `skill_loader`, `tool_module_loader`, `self_evolve` | 7 + unlimited |
| **Visual & Media** | `vision`, `visual_tools`, `image_gen`, `voice`, `video` | 11 |
| **Memory** | `memory_tool` | 3 |
| **Tunneling** | `tunnel`, `public_link_setup` | 3 |
| **Utilities** | `utility`, `translate` | 5 |

### 8.2. Self-Evolution (Runtime Tool Generation)

- `scaffold_custom_tool_module()`: Generates, validates, dynamically imports, and persists new Python MCP tools under `app/mcp/tools/custom/` without overwriting built-ins.
- `create_execution_capability()`: Wraps Docker command patterns as first-class tools.
- `create_workflow_tool()`: Packages multi-step tool/Docker pipelines into a single reusable tool.

### 8.3. Workflow Tools (Persistent DAG Execution)

Persisted in `.workflows.json`; supports variable substitution (`{{var_name}}`, `{{step.output}}`), Kahn topological sort, parallel batching (max 3 concurrent), step conditions, and `stop` / `continue` / `retry` error modes.

### 8.4. Execution Tiers

| Tier | Environment | Capabilities |
|------|-------------|--------------|
| **0** | In-Process Python | File I/O, HTTP, search, computation |
| **1** | Docker Security Toolkit | `nmap`, `jadx`, `frida-tools`, `nuclei`, `sqlmap`, `mitmproxy` |
| **2** | Remote Device Bridge | ADB/SSH to rooted devices, Frida injection |
| **3** | Cloud Infrastructure | AWS/GCP/Alibaba CLI, ephemeral provisioning (1h TTL) |
| **4** | Self-Evolving Factory | Runtime tool scaffolding & workflow composition |

### 8.5. Agent Spawner & Declarative YAML Catalog

`app/services/agent_spawner.py` spawns specialist agents dynamically from the 79 templates stored in `app/agents/catalog/*.yaml` (loaded via `app/agents/catalog_loader.py`). Every agent receives 42 base tools plus automatic tool enrichment (e.g., `web_search` auto-enables specialized search tools; `browser_navigate` adds browser interaction tools; `docker_run` adds full container lifecycle tools).

---

## 9. RAG Pipeline & Knowledge Graph

### 9.1. Ingestion Pipeline

4 stages: **Chunking** (LangChain splitters) → **Embedding** (Sentence-Transformers / OpenAI / Bedrock Titan / Qwen3-Embedding) → **Multi-Index Storage** (`pgvector` + PostgreSQL `tsvector` + Knowledge Graph) → **Auto-Ontology Generation** (fire-and-forget for documents `> 500` chars).

### 9.2. Hybrid Retrieval with RRF Fusion

| Strategy | Engine | Strength |
|----------|--------|----------|
| **Vector similarity** | `pgvector` (cosine distance) | Semantic recall |
| **Full-text search** | PostgreSQL `tsvector` + `ts_rank` | Exact keyword precision |
| **Graph traversal** | Knowledge Graph (BFS/DFS) | Multi-hop relational context |

Merged via Reciprocal Rank Fusion: `score = sum(1 / (k + rank_i))` (`k = 60`).

### 9.3. Knowledge Graph (GraphRAG)

Stored in `knowledge_nodes` and `knowledge_edges`; auto-populated from indexed documents and task findings; supports typed ontologies and weighted multi-hop traversal.

### 9.4. Light RAG

Ephemeral session-scoped single-document QA for rapid inspection without polluting persistent indices.

---

## 10. Security Architecture (13 Layers)

### 10.1. Defense-in-Depth Matrix

| Layer | Module | Function |
|-------|--------|----------|
| 1 | **CommandGuard** | Dangerous shell command detection and risk classification |
| 2 | **SSRF Guard** | DNS pinning, private/metadata CIDR blocking |
| 3 | **Tool Policy** | Per-role tool authorization rules |
| 4 | **Tool Guard** | Repetition detection (`max_repetitions=5, window_size=30`) & execution safety |
| 5 | **Exfiltration Guard** | Blocks secret leakage in outbound responses |
| 6 | **Secret Redaction** | 20+ masking patterns for keys, tokens, and credentials |
| 7 | **Rate Limiter** | Redis sliding-window rate limiting per IP |
| 8 | **Session Mutex** | Concurrency control preventing session race conditions |
| 9 | **Approval Workflow** | Human-in-the-loop confirmation for critical operations |
| 10 | **Audit Logging** | Crash-safe append-only audit trail |
| 11 | **Atomic Writes** | Transaction-safe file writes |
| 12 | **Circuit Breaker** | Per-provider failure isolation |
| 13 | **Resource Monitor** | Memory/CPU/container resource enforcement |

### 10.2. Authentication & Startup Hardening

- Fail-closed JWT authentication enabled dynamically whenever auth credentials are configured (`is_auth_enabled()`)
- Startup security validation (`app/bootstrap/security.py`) rejects default secrets and missing terminal keys in production
- API key management and OAuth 2.1 PKCE support for external MCP servers

### 10.3. Authorized Security Assessment Capabilities

Scope-gated ROE generation (`pentest_scope.yaml`), MITRE ATT&CK mapping, PTES phase enforcement, forensics evidence tracking, and fail-closed passive downgrade for non-offensive tasks.

---

## 11. Cognitive Upgrade (Self-Awareness, Metacognition, Divergence)

### 11.1. Layer 1: Self-Awareness (`InfrastructureMap`)

Injects live provider connectivity, cloud CLI status, toolset availability, Docker/network status, execution tier capabilities (Tier 0–4), and self-bootstrap instructions directly into agent context.

### 11.2. Layer 2: Metacognitive Loop (`MetacognitiveAgent`)

Triggered on stagnation or repeated failures using a **6-Point Analysis Framework**:
1. *WHAT* is failing?
2. *WHY* is it failing (root blocker)?
3. *WHICH ASSUMPTION* is false?
4. *WHAT PREREQUISITE* is missing?
5. *WHAT ALTERNATIVE FRAME* can break the loop?
6. *SHOULD WE ASK THE USER* (if human input/credentials are required)?

Produces a structured `MetacognitiveInsight` (`root_cause`, `wrong_assumptions`, `missing_prerequisites`, `reframe`, `concrete_next_action`, `should_ask_user`, `verification_criteria`).

### 11.3. Layer 3: Creative Divergence (`DivergentThinker`)

Active on complex/expert tasks (`temperature=1.0`): generates 3 distinct approaches (`Production Excellence`, `Unconventional`, `Reverse`), grades them on Production Quality, Coverage, Modernity, and Feasibility, and injects the winning blueprint into turn assignments.

---

## 12. Frontend Architecture

### 12.1. Technology Stack

React 19 · TypeScript 5.7 · Vite 6 · Zustand 5 · React Router v7 · Tailwind CSS · Vitest · ESLint (0 errors).

### 12.2. Route Structure (20+ Routes)

| Route | Purpose |
|-------|---------|
| `/chat`, `/chat/:sessionId` | Main conversation & resumed sessions |
| `/dashboard` | System overview & live health |
| `/agents` | Agent registry & direct chat |
| `/tasks`, `/tasks/:taskId` | Task list & execution timeline |
| `/graph` | Interactive Knowledge Graph |
| `/xskill` | Continual learning dashboard |
| `/artifacts`, `/artifacts/:taskId` | Workspace explorer (9 format viewers) |
| `/skills` | Skills Hub |
| `/process` | Multi-task live process monitor |
| `/analytics` | Token usage, cost, and hourly patterns |
| `/terminal` | ANSI-colored terminal panel |
| `/admin/cron`, `/admin/plugins`, `/admin/batch` | Administration views |
| `/settings`, `/login` | Preferences and authentication |

### 12.3. Real-Time Communication

Unified backend `EventStream` emits typed `EventEnvelope` records (`lifecycle`, `reasoning`, `tool`, `collaboration`, `output`, `system`) over SSE (`step`, `token`, `tool_start`, `tool_done`, `agent_spawn`, `agent_thinking`, `discussion`, `deep_analysis`, `self_reflection`, `evolution`, `heartbeat`, `usage`, `done`, `error`), paired with WebSocket channels (`/ws/chat/*`, `/ws/monitor`).

### 12.4. Component Architecture (~160+ TSX Files)

Organized by domain: Chat (including modular `ChatPanel`, `ChatWelcomeScreen`, `ChatScrollControls`), Process event cards, 12 Artifact viewers, Dashboard widgets, Project Builder panels, and Admin modules. Performance optimizations include lazy-loaded routes, `@tanstack/react-virtual` virtualization, `React.memo`, client-side LRU file caching (30s refresh), skeleton loaders, and paginated message history.

---

## 13. Infrastructure & Deployment

### 13.1. Docker Compose Topology

5 default services plus an optional `--profile tools` security toolkit container:

| Service | Image | Port Mapping | Role | Health Check |
|---------|-------|--------------|------|--------------|
| **nexus** | `nexus:latest` (built from `Dockerfile`) | `8899→8000` | Backend API + Frontend SPA | `curl /health` |
| **nexus-gateway** | `nexus:latest` (gateway entrypoint) | `18800→18800` | Public API Gateway (300s timeout) | `curl /healthz` |
| **postgres** | `pgvector/pgvector:pg16` | `5433→5432` | PostgreSQL + `pgvector` | `pg_isready` |
| **redis** | `redis:7-alpine` | `6380→6379` | Cache + Pub/Sub | `redis-cli ping` |
| **openclaw** | Node.js execution layer | `18789→18789` | Sandbox + channels (optional) | `curl /healthz` |

Volumes: `postgres_data`, `redis_data`, `workspace_data`.

### 13.2. Database Schema (19 Migrations · 22 Tables)

- **Core:** `agents`, `tasks`, `messages`, `tools`
- **Memory:** `agent_memories`, `memory_atoms`, `memory_scenes`, `memory_personas`, `memory_pipeline_state`
- **Knowledge:** `knowledge_nodes`, `knowledge_edges`, `document_chunks`, `indexed_documents`
- **Learning:** `skills`, `experiences`
- **Chat:** `conversation_messages` (with `tsvector` FTS)
- **Execution:** `task_events`, `task_checkpoints`
- **Security:** `approval_requests`, `tool_policies`, `security_audit_results`

### 13.3. Auto-Scaling & CI/CD

- CPU-aware worker detection (`UVICORN_WORKERS=0`), dynamic rate limiting (`60 × cores` RPM), and resource-aware queue sizing.
- Automated GitHub Actions CI (`.github/workflows/ci.yml`) running backend bytecode compilation, `ruff` lint, unit tests (`tests/`), frontend ESLint, Vitest unit tests, and production TypeScript + Vite builds.

### 13.4. Hardware Requirements

| Requirement | Minimum | Recommended |
|-------------|---------|-------------|
| Docker + Docker Compose | Latest | Latest |
| RAM | 4 GB | 8+ GB |
| CPU | 2 cores | 4+ cores |
| Storage | 10 GB | 50+ GB |
| GPU | Not required | Optional (local LLM) |
| LLM API Key | Optional (free tier built in) | Recommended for production |

> **Production hardening:** Replace all default secrets in `.env` (database password, `APP_SECRET`, JWT secret, `TERMINAL_API_KEY` — production startup fails fast on default values), restrict `CORS_ORIGINS`, and avoid exposing `docker.sock` with write access in shared environments.

---

## 14. API Reference & Multi-Channel

### 14.1. Core Endpoints

- **Chat & Streaming:** `POST /api/v1/chat/stream`, `POST /api/v1/chat/`, `GET /api/v1/chat/profiles`, `GET /api/v1/chat/models`
- **Sessions:** `GET /api/v1/sessions`, `GET /api/v1/sessions/search?q=`, `GET /api/v1/sessions/{id}/messages`, `DELETE /api/v1/sessions/{id}`
- **Tasks:** `GET /api/v1/tasks/`, `GET /api/v1/tasks/{id}`, `GET /api/v1/tasks/{id}/events`, `POST /api/v1/tasks/{id}/cancel`
- **System:** `GET /api/v1/system/info`, `GET /api/v1/system/background-metrics`, `GET /api/v1/doctor`, `GET /api/v1/analytics`
- **Advanced:** `/api/v1/decisions/{id}/answer`, `/api/v1/batch/run`, `/api/v1/session-state/{id}/state|events`, `/api/v1/history`, `/api/v1/project-builder/*`, `/api/v1/terminal`, `/api/v1/hermes/*`, `/api/v1/cron/jobs`, `/api/v1/skill-runner/*`, `/api/v1/plugins/*`, `/api/v1/approvals/*`, `/api/v1/public-inbox`, `/api/v1/xskill`, `/api/v1/skills`
- **OpenAI-Compatible:** `POST /v1/chat/completions`, `GET /v1/models`

### 14.2. Multi-Channel Adapters (9 Platforms)

Each channel activates independently via environment variables; `ChannelManager` connects enabled adapters in parallel (10s per-channel timeout, 15s total): Telegram, Discord, Slack, WhatsApp, Email (IMAP/SMTP), SMS (Twilio), Signal, Matrix (E2EE), and generic HTTP Webhooks.

---

## 15. Performance, Scalability & Observability

### 15.1. Context Budget Matrix

| Boundary | Limit | Strategy |
|----------|-------|----------|
| Tool output to LLM | 20 KB | Cap + full log preserved in `ACTIVITY.md` |
| Peer context sharing | 5 KB | Tail-priority conclusion extraction |
| Orchestrator evaluation | 8 KB | Summary extraction |
| Smart Context budget | 8–12 KB | Priority × relevance + dedup + greedy top-K |
| Long message ingestion | 500K chars | Map-reduce / sequential chunking |
| History compression trigger | 80 KB | Summarize middle messages, retain recent window |
| Epoch compression | Every 10 turns | Structured epoch summaries |

### 15.2. Resilience Mechanisms

PostgreSQL task checkpoint/resume (max 3 per task), per-provider 3-state circuit breakers, round-robin credential pool with 120s cooldowns, emergency context trim, task watchdog, cooperative cancellation tokens, infrastructure failure backoff, 15-attempt fallback chain with message flattening, and stepped cooldown ladder (`30s → 60s → 300s`).

### 15.3. Observability

Background task metrics (`/api/v1/system/background-metrics`), real-time provider health, JSONL action audit trails, Analytics Dashboard, unified SSE `EventStream`, `/ws/monitor`, `structlog` JSON logs, and replayable `task_events`.

### 15.4. Concurrency Controls

Auto-detected Uvicorn workers, Redis sliding-window rate limits (`60 × cores` RPM), bounded FIFO `TaskQueue` (default 3 concurrent heavy tasks), LLM concurrency semaphore (default 5), `MAX_PARALLEL_LLM_AGENTS=5`, and 1-hour safety turn timeout.

---

## 16. Future Development Roadmap

- **Near-Term:** Speculative parallel turn execution, automatic delegation on specialist failure, strategic forecasting during evaluation, cross-turn dependency resolution
- **Platform Expansion:** Multi-tenant isolation, community skill marketplace, third-party plugin ecosystem, privacy-preserving federated learning, live multi-user collaboration
- **Intelligence Amplification:** Hierarchical backtracking planners, cross-domain transfer learning, native multimodal reasoning, long-horizon autonomous research, self-tuning harness parameters
- **Enterprise Readiness:** SSO/SAML, fine-grained RBAC, compliance packs (SOC 2, GDPR, HIPAA), SLA alerting, per-team cost caps

---

## Appendix A: Subsystem Technical Details

### A.1. Agent Worker Parameters

| Constant | Value | Purpose |
|----------|-------|---------|
| `_TOOL_ROUND_SAFETY_CEILING` | 100,000 | Hard safety ceiling (agents stop naturally when done) |
| `_TOOL_TIMEOUT_SECONDS` | 6,000 (100 min) | Per-tool execution ceiling |
| `_MAX_TIMEOUT_RETRIES` | 3 | Retries after tool timeout |
| `_TOOL_OUTPUT_CAP_CHARS` | 20,000 (20 KB) | LLM message cap (full output in `ACTIVITY.md`) |
| `_CONTEXT_COMPRESS_THRESHOLD_CHARS` | 80,000 | Trigger smart history compression |
| `_CONTEXT_KEEP_RECENT_MESSAGES` | 20 | Uncompressed tail window |
| `MAX_STUCK_ESCALATIONS` | 5 | Force-stop threshold (8 for security specialists) |
| `_DEFAULT_ROLE_MAX_ROUNDS` | 500 | Fallback ceiling for unknown roles |

### A.2. Smart Condensation — Tree-Sitter AST Compression

Extracts structural outlines (`{line_number:4d} | {content}`, default 50,000-char fold budget) via Tree-sitter with regex fallback: Python classes/functions/imports/docstrings, TypeScript exports/interfaces/classes, Markdown headings, and top-level JSON/YAML keys.

### A.3. Final Report Generator

Reads `TASK_BRIEF.md`, `ROE.md`, `TODO.md`, and complete `ACTIVITY.md` in 30,000-char chunks with multi-pass deduplicated synthesis and minimal-report fallback.

### A.4. Plugin System

Manifest-driven (`plugin.json`) discovery under `plugins/` and `workspace_data/plugins/`, isolated `importlib.util` loading, lifecycle hooks (`on_start`, `on_stop`, `on_message`, `on_tool_call`).

### A.5. Pentest Phases & ATT&CK Integration

Follows PTES (`RECON → ENUMERATION → VULNERABILITY_SCAN → EXPLOITATION → POST_EXPLOITATION → REPORTING`) with MITRE ATT&CK kill-chain technique tagging.

### A.6. ROE Generator

Extracts targets via regex (domain, Android package, CIDR, IP, wallet, CVE), classifies intent via LLM, and applies fail-closed authorization posture checks.

### A.7. Visual QA Engine

Captures desktop (`1280×800`), tablet (`768×1024`), and mobile (`375×812`) viewports via Playwright, grades UI via vision LLM, and falls back gracefully to HTML text evaluation when headless browsers or vision models are unavailable.

### A.8. Approval Workflow

Human-in-the-loop approval scopes (`ONCE`, `SESSION`, `TOOL`, `PERMANENT`), statuses (`PENDING → APPROVED / DENIED / TIMEOUT / CANCELLED`), 30s default auto-deny timeout, and full audit trail.

### A.9. Cron Scheduler

APScheduler + Redis/in-memory jobstore with croniter schedules and automated channel delivery (`websocket`, `telegram`, `email`).

### A.10. OpenClaw Bridge & A.11. Public Gateway

HTTP bridge to OpenClaw execution layer with retry/health checks; isolated Public Gateway on port 18800 stripping RFC 7230 hop-by-hop headers with 300s proxy timeout.

### A.12. Iteration Budget & Tool Argument Coercion

`IterationBudget.consume()` prevents infinite tool loops; `tool_coercion.py` safely coerces mismatched LLM argument types (stringified numbers, booleans, JSON objects, schema defaults).

### A.13. Prompt Cache Optimizer

Tracks prefix hashes, `cache_read` / `cache_write` metrics, and enforces deterministic static ordering for ~75% repeated-prompt savings.

### A.14. Docker Sandbox Manager

Default container constraints: `python:3.12-slim`, `1g` RAM, 2 CPU cores, `120s` default timeout (`600s` max), `512m` tmpfs, `pids_limit=200`, `no-new-privileges`, `cap-drop ALL`, `user=nobody`.

### A.15. Message Bus (Redis Pub/Sub)

Channels `nexus:direct:{agent_id}`, `nexus:swarm:{swarm_id}`, `nexus:broadcast`, and `nexus:events` with a 500-message offline publish buffer and automatic reconnect replay.

### A.16–A.36. Core Platform Services

- **Webhook System:** HMAC-verified inbound triggers (`github`, `gmail`, custom) routed by regex filters.
- **Hermes Agent Bridge:** Thread-safe stdio/HTTP MCP bridge (`asyncio.Lock`).
- **Session Manager:** 30-minute idle TTL eviction, per-session budgets, interrupt/steer messaging.
- **Workspace Manager:** Thread-safe advisory `FileLock` (600s expiry) over `WORKSPACE_DIR`.
- **Document Processor:** MarkItDown ingestion across 50+ formats (50 MB max upload).
- **Error Classifier:** Structured `FailoverReason` taxonomy routing errors to rotate, compress, flatten, retry, or failover.
- **Multi-Stage Dockerfile:** 4 stages (`frontend-build`, `openclaw-build`, `ironclaw-build`, `python:3.12-slim` final) using only tracked repository files.
- **Coding Engine, Audit Loggers & Tree-Sitter Parser:** Runtime tool scaffolding, crash-safe append-only session logs, JSONL timelines, and AST extraction.
- **AWS Credential Refresher, Background Metrics & Checkpoint Persistence:** Automated credential rotation, in-process background task tracking, and atomic PostgreSQL state snapshots.
- **Model Switcher (`/model [alias]`), Bounded Task Queue, Tool Policy Engine, System Metrics Emitter, ContextVars Execution Context, 6 Conversation Profiles (`coder`, `analyst`, `creative`, `tutor`, `researcher`, `default`), and 7-Phase Project Builder Pipeline.**

---

## Appendix B: Configuration Reference

| Category | Variable | Default | Description |
|----------|----------|---------|-------------|
| **LLM** | `CORE_LLM_PROVIDER` | `bedrock` | Primary LLM provider |
| | `CORE_LLM_MODEL` | `us.anthropic.claude-opus-4-6-v1` | Primary reasoning model |
| | `AGENT_LLM_PROVIDER` | `openrouter` | Specialist agent provider |
| | `AGENT_LLM_MODEL` | `nvidia/nemotron-3-super-120b-a12b:free` | Specialist agent model |
| **Execution** | `AGENT_MAX_ROUNDS` | `0` (unlimited) | Max tool rounds per agent |
| | `AGENT_REASONING_EFFORT` | `xhigh` | `off/minimal/low/medium/high/xhigh` |
| | `PIPELINE_INACTIVITY_TIMEOUT` | `0` (unlimited) | Activity-based timeout |
| | `EVOLUTION_AGENT_ENABLED` | `true` | Continuous quality advisor |
| | `ENABLE_TASK_RESUME` | `true` | Checkpoint & auto-resume |
| | `MAX_PARALLEL_LLM_AGENTS` | `5` | Max concurrent agents per turn |
| **Memory** | `MEMORY_LAYERS_ENABLED` | `true` | 4-layer memory system |
| | `MEMORY_L1_EVERY_N_TURNS` | `5` | Atom extraction cadence |
| | `MEMORY_L3_TRIGGER_EVERY_N_ATOMS` | `50` | Persona synthesis trigger |
| | `MEMORY_RECALL_STRATEGY` | `hybrid` | `hybrid/keyword/embedding` |
| | `MEMORY_RECALL_TIMEOUT_MS` | `3000` | Graceful recall timeout |
| **Resilience** | `CIRCUIT_BREAKER_FAILURE_THRESHOLD` | `5` | Failures to trip breaker |
| | `CIRCUIT_BREAKER_FAILURE_WINDOW` | `30.0` | Failure window (seconds) |
| | `CIRCUIT_BREAKER_RECOVERY_TIMEOUT` | `60.0` | Cooldown before `HALF_OPEN` |
| **Scaling** | `AUTO_SCALE` | `true` | CPU-aware worker/rate scaling |
| | `UVICORN_WORKERS` | `0` (auto) | `0` = CPU core count |
| | `RATE_LIMIT_RPM` | `0` (auto) | `0` = `60 × cores` |

See `.env.example` for the complete parameter reference.

---

## Appendix C: Database Entity Relationship

- **Core:** `agents → tasks` (1:N), `tasks → task_events`, `tasks → task_checkpoints`, `tasks → messages`, `agents → agent_memories`, `agents → skills → experiences`, `agents → conversation_messages` (FTS indexed)
- **Knowledge:** `knowledge_nodes ↔ knowledge_edges` (GraphRAG), `document_chunks → indexed_documents`
- **Memory Layers:** `memory_atoms` (L1) → `memory_scenes` (L2) → `memory_personas` (L3), tracked by `memory_pipeline_state`

---

## Appendix D: Execution Tiers Detail

- **Tier 0 (In-Process Python):** `execute_code`, `read_file`, `write_file`, `web_search`, `http_request`.
- **Tier 1 (Docker Security Toolkit):** `openjdk-17`, `python3`, `nmap`, `masscan`, `sqlmap`, `jadx`, `apktool`, `frida-tools`, `objection`, `mitmproxy`, `nuclei`, `ffuf`, `tcpdump`, `tshark`, `netcat`, `socat`, `dnsutils`, `pwntools`, `impacket` with task `_work/` mounted to `/workspace`.
- **Tier 2 (Remote Device Bridge):** `device_exec`, `device_push`, `device_pull`, `frida_run` configured via `NEXUS_DEVICES`.
- **Tier 3 (Cloud Infrastructure):** `cloud_exec`, `cloud_provision` (1h TTL) across AWS, GCP, and Alibaba Cloud.
- **Tier 4 (Self-Evolving Tool Factory):** `scaffold_custom_tool_module`, `create_execution_capability`, `create_workflow_tool`.

---

## Appendix E: Codebase Metrics

| Metric | Value |
|--------|-------|
| **Backend Python modules** | 300+ |
| **Backend Lines of Code** | 80,000+ |
| **MCP Tool Modules** | 68 (63 auto + 5 lazy) |
| **Registered Tools** | 192+ |
| **API Endpoint Modules** | 25 |
| **Frontend TSX files** | 160+ |
| **Frontend Unit Tests** | 91 (Vitest) |
| **Backend Unit Tests** | 23 (unittest/pytest) |
| **Database Migrations** | 19 |
| **Database Tables** | 22 |
| **Docker Services** | 5 (+ `tools` profile) |
| **Supported LLM Providers** | 8+ |
| **Communication Channels** | 9 |
| **Security Layers** | 13 |
| **Built-in Skills** | 40 |
| **Declarative Agent Templates** | 79 (`app/agents/catalog/*.yaml`) |
| **Memory Layers** | 4 (L0–L3) |

---

*Document updated: June 2026 — Nexus v1.1.0*
