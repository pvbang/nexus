<div align="center">

# NEXUS

**Autonomous Multi-Agent Orchestration Platform with Layered Memory, Structured Debate, Continual Learning & Universal MCP Tooling**

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript 5.7](https://img.shields.io/badge/TypeScript-5.7-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL 16 + pgvector](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![MCP Ready](https://img.shields.io/badge/Protocol-MCP%20(stdio%20%7C%20HTTP%20%7C%20OAuth%202.1)-8A2BE2?style=flat-square)](https://modelcontextprotocol.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E?style=flat-square)](LICENSE)

[Quick Start](#-quick-start-60-seconds) · [Architecture](#-architecture) · [Features](#-core-capabilities) · [Providers](#-llm-providers) · [API & CLI](#-api--cli) · [Docs](docs/README.md) · [Blueprint](docs/ARCHITECTURE_BLUEPRINT.md)

</div>

---

## Why Nexus?

Modern open-source AI agent frameworks each solve one piece of the puzzle well, yet leave teams stitching together fragmented stacks. **Nexus** synthesizes the strongest architectural patterns across the open-source agent ecosystem into a single, self-hostable, production-grade platform:

| Pattern | Inspired By | How Nexus Implements It |
|---|---|---|
| **Stateful Turn Orchestration & Recovery** | LangGraph | `NexusExecutionPipeline` with PostgreSQL checkpoints, crash auto-recovery, cooperative cancellation, and deterministic event replay |
| **Sandboxed Autonomous Runtime** | OpenHands | Isolated Docker execution sandbox with CPU/RAM/network budgets, workspace confinement, and project-builder visual QA |
| **Harness Engineering & Portable Skills** | Claude Code / Anthropic | Cache-stable modular `PromptBuilder`, progressive `SKILL.md` loading, context compaction, and `TokenGovernor` loop monitors |
| **Verification Integrity & Middleware** | DeerFlow | `LedgerVerifier`, `GoalComplianceChecker`, `TautologyDetector`, and Confidence × Severity critic gates |
| **Collaborative Role Personas & Debate** | CrewAI / AutoGen | 79+ domain specialist templates executing structured `Think → Discuss (Challenge/Rebuttal/Synthesis) → Execute → Report` cycles |
| **Session Memory, Routing & Fallbacks** | Hermes / OpenClaw | 4-layer memory (`L0 → L3`), Dreaming consolidation, FTS session search, smart model routing, credential pool rotation, and 13-layer security |
| **Universal Tool Interoperability** | Model Context Protocol | 68 built-in MCP tool modules (192 tools) + external `stdio`/HTTP/OAuth 2.1 MCP server bridge + runtime `self_evolve` tool creation |

---

## 🚀 Quick Start (60 Seconds)

Nexus includes **zero-config free fallback providers** (Kilo Gateway, Pollinations, g4f), so you can boot and chat **without any API key** — or plug in OpenAI, Anthropic, Gemini, OpenRouter, AWS Bedrock, DeepSeek, Groq, or local Ollama.

### Option 1: One-Command Bootstrap (Recommended)

```bash
git clone https://github.com/<your-org>/nexus.git && cd nexus
bash scripts/quickstart.sh
```

This automatically creates `.env` with freshly generated cryptographic secrets (`APP_SECRET_KEY`, `JWT_SECRET_KEY`), builds and starts PostgreSQL (`pgvector`), Redis, and the Nexus all-in-one container, and verifies `/health`.

- **Web Dashboard**: `http://localhost:8899`
- **Interactive API Docs (Swagger)**: `http://localhost:8899/api/docs`
- **Health Endpoint**: `http://localhost:8899/health`

### Option 2: Docker Compose (Manual / Custom Profiles)

```bash
cp .env.example .env
# Optional: edit .env to add your LLM API key(s)

# Core stack (Postgres + pgvector + Redis + Nexus App)
docker compose up -d --build

# Optional profiles:
docker compose --profile gateway up -d      # Add Public Gateway on :18800
docker compose --profile local-llm up -d    # Add local Ollama on :11434
docker compose --profile tools build        # Build isolated security-toolkit image
```

> **Fast vs. Full Docker Image**: By default, `Dockerfile` builds the lean core image (~2 min). To include headless browsers (Playwright/Patchright) and full extras, run:
> `NEXUS_INSTALL_FULL=true NEXUS_INSTALL_BROWSERS=true docker compose up -d --build`

### Option 3: Local Development (Hot Reload)

Requires **Python 3.12+** (`uv` recommended), **Node.js 20+**, and Docker (for Postgres + Redis):

```bash
# 1. Start Postgres + Redis only
make dev-infra

# 2. Setup & start FastAPI backend (:8000)
cp .env.example .env
make install-backend
source .venv/bin/activate
make migrate && make seed
make dev-backend

# 3. In a second terminal, start Vite React frontend (:3000)
make install-frontend
make dev-frontend
```

### Option 4: Lightweight UI Preview (Zero Docker / Zero Postgres)

```bash
npm install && npm run build && npm start
# Opens Nexus dashboard on http://localhost:3000 with in-memory Node.js preview API
```

> Full deployment recipes (Production HTTPS, Ollama, AWS Bedrock, troubleshooting) are in [`docs/QUICKSTART.md`](docs/QUICKSTART.md).

---

## 🏗 Architecture

```mermaid
flowchart TB
    subgraph PRES["Presentation & Omnichannel Layer"]
        direction LR
        WEB["React 19 Dashboard<br/>TypeScript 5.7 · Vite 6 · Zustand 5 · Tailwind"]
        CLI["Nexus CLI<br/>nexus chat / doctor / skills"]
        CH["9 Channels<br/>Telegram · Discord · Slack · WhatsApp<br/>Email · SMS · Signal · Matrix · Webhook"]
    end

    subgraph API["API & Realtime Gateway"]
        direction LR
        REST["REST API (/api/v1)<br/>JWT Auth · Rate Limiter"]
        RT["SSE + WebSocket<br/>Token Stream · Event Replay"]
        OAI["OpenAI-Compatible (/v1)<br/>Drop-in /chat/completions"]
    end

    subgraph CORE["Nexus Core Engine (Python 3.12 / FastAPI)"]
        direction TB
        PIPE["Unified Turn Pipeline<br/>Plan → Think → Discuss → Execute → Verify → Report"]
        MEM["4-Layer Memory + RAG<br/>L0 Capture → L1 Atoms → L2 Scenes → L3 Persona<br/>pgvector + FTS + GraphRAG + Reranker"]
        XS["XSkill Continual Learning<br/>Skills · Experiences · Critique · Trajectory"]
        MCP["MCP Tool Ecosystem<br/>68 Modules (192 Tools) · External MCP Bridge"]
        SEC["13-Layer Security Guard<br/>Tool Policy · HITL Approval · SSRF · Secret Scanner"]
        LLM["Resilient LLM Router<br/>LiteLLM · Circuit Breaker · Smart Routing · Fallback Chain"]
    end

    subgraph DATA["Persistence & Sandboxed Runtime"]
        direction LR
        PG[("PostgreSQL 16 + pgvector<br/>19 Migrations · Checkpoints · FTS")]
        RD[("Redis 7<br/>Cache · Pub/Sub · Rate Limits")]
        SB["Docker Sandbox<br/>Isolated Code & Project Builder"]
    end

    WEB & CLI & CH --> API
    API --> CORE
    CORE --> PG & RD & SB
```

### Modular Repository Highlights

- `app/bootstrap/` — Modular FastAPI lifespan, security, background worker, and channel startup hooks
- `app/agents/catalog/` + `catalog_loader.py` — Declarative specialist agent catalog manifests
- `app/core/event_stream.py` & `app/core/context_pipeline.py` — Unified typed event envelopes and multi-stage context pipeline
- `tests/` & `.github/workflows/ci.yml` — Backend & frontend automated test, lint, and type-check gates
- `scripts/generate-api-types.sh` — OpenAPI-to-TypeScript contract generator (`frontend/src/types/api.generated.ts`)

### Turn-Based Execution Lifecycle

```mermaid
flowchart LR
    CTX["1. Smart Context<br/>7 parallel sources<br/>(Memory · RAG · KG · XSkill)"] --> PLAN["2. Plan & Anchor<br/>Goal Anchor + DoD<br/>Agent Selection"]
    PLAN --> THINK["3. Think<br/>Parallel reasoning<br/>Divergent framing"]
    THINK --> DISC["4. Discuss<br/>Challenge → Rebuttal<br/>→ Synthesis"]
    DISC --> EXEC["5. Execute<br/>Sandboxed MCP tools<br/>Self-Reflection"]
    EXEC --> VERIFY["6. Verify & Report<br/>Ledger Verifier<br/>Final Report + Summary"]
    VERIFY -. "More turns needed?" .-> THINK
```

---

## ✨ Core Capabilities

<details open>
<summary><strong>Orchestration & Cognitive Harness</strong></summary>

- **Unified Execution Pipeline (`NexusExecutionPipeline`)**: Every request runs through planning, structured multi-agent turns, verification, and final report synthesis.
- **Structured Multi-Agent Debate**: Agents challenge assumptions, rebut counter-arguments, and produce a consensus synthesis (`agreed`, `unresolved`, `insights`).
- **Token Governor & Anti-Runaway Loop Guards**: Per-agent and per-task token ceilings, repetition/stagnation detectors, and AST-aware smart context compaction.
- **Checkpoint & Crash Resume**: Execution state persists to PostgreSQL (`task_checkpoints`) for deterministic recovery and manual/automatic resume.
- **Evolution & Metacognition**: Continuous per-turn quality scoring (`EvolutionAgent`) and multi-frame creative exploration (`DivergentThinker`).
- **Project Builder**: Automated `Blueprint → Scaffold → Implement → Test → Visual QA` pipeline with managed dev-server preview proxies.

</details>

<details>
<summary><strong>4-Layer Memory, Hybrid RAG & XSkill Learning</strong></summary>

- **Hierarchical Memory (`L0 → L3`)**: Raw capture (`L0`) → typed, deduplicated atoms (`L1`) → multi-keyword scenes (`L2`) → evolving persona synthesis (`L3`).
- **Dreaming Engine**: Background memory consolidation every 6 hours to prune noise and strengthen durable knowledge.
- **Hybrid RAG + GraphRAG**: Combines `pgvector` semantic search, PostgreSQL `tsvector` FTS, knowledge graph traversal, Reciprocal Rank Fusion (RRF), Anthropic-style contextual retrieval, and cross-encoder reranking.
- **XSkill Continual Learning**: Distills completed tasks into reusable workflows (`skills`) and tactical lessons (`experiences`) scored by real-world effectiveness.

</details>

<details>
<summary><strong>68 MCP Tool Modules (192 Tools) + External MCP Bridge</strong></summary>

| Domain | Included Modules |
|---|---|
| **Code & Workspace** | `filesystem`, `file_edit`, `code_navigation` (Tree-sitter), `git`, `search_patch`, `project_tools` |
| **Search & Knowledge** | `search_orchestrator` (15 engines: DDG, Tavily, Brave, Serper, ArXiv, GitHub, NVD…), `web`, `rag`, `memory_tool`, `session_search` |
| **Terminal & DevOps** | `terminal`, `docker_tools`, `cicd_tools`, `test_tools`, `dev_server_tools`, `deployment`, `tunnel` |
| **Web & Browser** | `browser`, `browser_ai` (`browser-use`), `http_request`, stealth engine (`curl_cffi` / `patchright` / `camoufox`) |
| **Documents & Data** | `data`, `database`, `chart`, `document_converter` (MarkItDown + OCR + WeasyPrint PDF + Pandoc DOCX + OpenPyXL) |
| **Security & Recon** | `security_scan_tools`, `monitoring_tools`, `api_testing_tools`, `intelligence_tools`, `malware_tools`, `blockchain_tools`, `network` |
| **Media & Channels** | `vision`, `visual_tools`, `image_gen`, `voice`, `video`, `email`, `telegram`, `external_channels_tools`, `notify` |
| **Meta & Extensibility** | `delegate`, `self_evolve` (runtime tool creation), `skill_loader`, `workflow_tools`, `schedule`, `todo`, `github_tools` |

Connect any external MCP server via `MCP_SERVERS` in `.env` (supports `stdio`, HTTP/SSE, and OAuth 2.1 PKCE).

</details>

<details>
<summary><strong>13-Layer Defense-in-Depth Security</strong></summary>

- **Authentication**: Strict JWT access/refresh separation, constant-time credential & API-key verification, token revocation (`JWT_TOKEN_VERSION`), WebSocket JWT enforcement, and production fail-fast guards.
- **Execution Guards**: `CommandGuard`, `ToolPolicyEngine` (allow/deny/ask/sandbox + workspace confinement), Human-in-the-Loop approval queues, `SSRFGuard` (DNS pinning + private IP blocking), `ExfiltrationGuard`, and `SecretScanner` (20+ credential patterns redacted before logs/DB/LLM).
- See [`SECURITY.md`](SECURITY.md) for the complete threat model and production hardening checklist.

</details>

<details>
<summary><strong>Modern React 19 Control Plane</strong></summary>

- **20+ Views**: Chat with inline process cards & live debate streams, System Dashboard, Agent Monitor, Task Manager & Subtask Tree, Knowledge Graph, XSkill Explorer, Artifacts Viewer (9 native formats: PDF, DOCX, XLSX, Code, Markdown, HTML, Image, Audio, Video), Terminal (ANSI), Analytics (token/cost charts), Skills Hub, Cron Manager, Plugin Manager, Batch Runner, and Settings.
- **Pure English UI & Themeable**: Consistent English interface + Dark / Light / System themes + keyboard shortcuts (`Ctrl+K`, `Ctrl+N`, `Ctrl+/`).

</details>

---

## 🔌 LLM Providers

Nexus routes through **LiteLLM + AsyncOpenAI**, supporting **any OpenAI-compatible `/v1/chat/completions` endpoint**:

| Provider | Configuration Example | Notes |
|---|---|---|
| **Free Tier (Zero Key)** | `KILO_GATEWAY_ENABLED=true` | Automatic fallback: Kilo → Pollinations → g4f |
| **OpenRouter** | `CORE_LLM_PROVIDER=openrouter` | 100+ models (Claude, GPT, Gemini, DeepSeek, Llama) |
| **OpenAI** | `CORE_LLM_PROVIDER=openai` | GPT-4.1, GPT-4o, o3/o4-mini |
| **Google Gemini** | `CORE_LLM_PROVIDER=gemini` | Gemini 2.5 Pro / Flash |
| **AWS Bedrock** | `CORE_LLM_PROVIDER=bedrock` | Claude Opus/Sonnet, Titan Embeddings |
| **Local (Ollama / vLLM)** | `LOCAL_LLM_ENABLED=true` | Fully offline & private (`--profile local-llm`) |
| **Other Compatible** | DeepSeek, Groq, Mistral, Together, Fireworks, Cerebras, xAI | Configure via `CORE_LLM_BASE_URL` + `CORE_LLM_API_KEY` |

Includes **Provider Circuit Breakers** (`CLOSED → OPEN → HALF_OPEN`), **API-Key Credential Pool Rotation**, **Smart Wait on Rate Limits**, and **Prompt Caching**.

---

## 📡 API & CLI

### CLI (`nexus`)

```bash
# Install editable package with CLI entry point
pip install -e .

nexus status                       # Check backend version & active models
nexus doctor                       # Run full system diagnostics
nexus chat "Audit this codebase"   # One-shot prompt (add --stream or --free)
nexus chat -i                      # Interactive terminal REPL
nexus models                       # List configured LLM models
nexus skills list                  # Browse installed skills
nexus tools                        # List registered MCP tools
nexus security audit --deep        # Run security posture audit
```

### REST, OpenAI-Compatible & WebSocket API

| Surface | Endpoint Prefix | Auth | Description |
|---|---|---|---|
| **Health & Discovery** | `GET /health`, `GET /api/v1/system/info` | Public | Liveness, version, active mode |
| **Authentication** | `/api/v1/auth/*` | Public | JWT login, refresh, auth status |
| **Chat & Sessions** | `/api/v1/chat/*`, `/api/v1/sessions/*`, `/api/v1/history/*` | JWT | Streaming SSE chat, profiles, FTS search |
| **Agents & Tasks** | `/api/v1/agents/*`, `/api/v1/tasks/*`, `/api/v1/decisions/*` | JWT | Agent lifecycle, task replay, HITL decisions |
| **Tools, MCP & Skills** | `/api/v1/tools/*`, `/api/v1/mcp/*`, `/api/v1/skills/*`, `/api/v1/xskill/*` | JWT | Dynamic registry, external MCP, continual learning |
| **Artifacts & Builder** | `/api/v1/artifacts/*`, `/api/v1/project-builder/*` | JWT | File browser, downloads, app builder |
| **Admin & Telemetry** | `/api/v1/system/*`, `/api/v1/analytics/*`, `/api/v1/cron/*`, `/api/v1/batch/*`, `/metrics` | JWT | Graph, circuit breakers, Prometheus metrics |
| **OpenAI Drop-In** | `POST /v1/chat/completions`, `GET /v1/models` | Optional/JWT | Use Nexus from any OpenAI SDK client |
| **WebSocket** | `/ws/chat/{session_id}`, `/ws/monitor` | JWT (when enabled) | Real-time events, cancel/steer/interrupt |

Interactive OpenAPI documentation is always served at `/api/docs` and `/api/redoc`.

---

## 🛠 Operations & Maintenance

```bash
make up              # Build and start core stack
make logs            # Follow Nexus container logs
make restart         # Restart Nexus without touching Postgres/Redis
make backup-db       # Dump PostgreSQL database to backups/nexus_<timestamp>.sql
make down            # Stop containers (SAFE: preserves database & workspace volumes)
make doctor          # Run system diagnostics

# Quality, testing & typed API contracts
make test            # Run both backend (unittest/pytest) and frontend (Vitest) test suites
make test-backend    # Run Python backend unit & regression tests (tests/)
make test-frontend   # Run React/TypeScript Vitest suite
make lint            # Run frontend ESLint and backend ruff (if installed)
make generate-types  # Sync frontend/src/types/api.generated.ts from FastAPI OpenAPI schema

# Destructive full reset (WIPES ALL DATABASE & WORKSPACE VOLUMES):
# docker compose down -v && docker compose up -d --build
```

---

## 📚 Documentation

| Document | Description |
|---|---|
| [`docs/QUICKSTART.md`](docs/QUICKSTART.md) | Step-by-step setup, LLM provider recipes, Docker profiles, production hardening & FAQ |
| [`docs/ARCHITECTURE_BLUEPRINT.md`](docs/ARCHITECTURE_BLUEPRINT.md) | Full codebase audit, best-of-breed agent synthesis, and Nexus v2 modular architecture roadmap |
| [`docs/TECHNICAL_DOCUMENTATION.md`](docs/TECHNICAL_DOCUMENTATION.md) | Deep-dive technical specification of every subsystem |
| [`docs/FUNCTIONAL_DOCUMENTATION.md`](docs/FUNCTIONAL_DOCUMENTATION.md) | End-user features, workflows, and screen reference |
| [`docs/HARNESS_ENGINEERING.md`](docs/HARNESS_ENGINEERING.md) | Control-Agency-Runtime harness philosophy |
| [`docs/ENGINEERING_DOCTRINE.md`](docs/ENGINEERING_DOCTRINE.md) | Teeth tests, safety boundaries, critic gates, batch synthesis |
| [`AGENTS.md`](AGENTS.md) | Repository guide for AI coding agents working on Nexus |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Contributor setup, conventions, and PR checklist |
| [`SECURITY.md`](SECURITY.md) | Vulnerability reporting & 13-layer security model |

---

## 🤝 Contributing & License

Contributions are welcome! Read [`CONTRIBUTING.md`](CONTRIBUTING.md) to get started.

Licensed under the **[MIT License](LICENSE)** — free for personal, academic, and commercial use.
