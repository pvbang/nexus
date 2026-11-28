# Nexus — Codebase Audit & Next-Gen Architecture Blueprint (v2)

> Comprehensive engineering review of the current Nexus codebase (`413` Python files / `~150K` LOC backend, `278` TS/TSX files / `~64K` LOC frontend) combined with an actionable blueprint synthesizing the strongest patterns from leading open-source agent frameworks (**LangGraph**, **OpenHands**, **Claude Code / MCP**, **DeerFlow**, **CrewAI**, **Hermes**, **OpenClaw**, and **Smolagents**).

---

## Part I — Codebase Audit: Bugs, Security Risks & Technical Debt

### 1. Critical Bugs & Security Vulnerabilities (Fixed in This Audit)

| # | Area | Finding | Impact | Status |
|---|---|---|---|---|
| **B-01** | `app/cli.py:241` | `cmd_chat` referenced undefined variable `use_free` | `nexus chat "..."` crashed immediately with `NameError` | **Fixed** |
| **B-02** | `app/orchestration/preview_url.py:73` | Duplicate function definition `_is_public_tunnel` (lines 68 & 73) | Dead code / shadowed helper | **Fixed** |
| **B-03** | `app/orchestration/divergent_thinker.py:175` | Backslash inside f-string expression | `SyntaxError` on Python 3.11 environments | **Fixed** |
| **S-01** | `app/api/v1/router.py` + `endpoints/system.py` | Entire `/api/v1/system/*` router was mounted publicly | Unauthenticated access to `POST /reload-config`, `POST /cleanup-stale-tasks`, `POST /circuit-breakers/{p}/reset`, and full private `GET /graph` dump even when `AUTH_ENABLED=True` | **Fixed** (split `public_router` for `/info` vs `protected_router` for all admin/data routes) |
| **S-02** | `app/api/ws.py:671,1064` | WebSocket endpoints only verified `?token=` *if provided* | Complete WS auth bypass when omitting `?token=`; `/ws/monitor` leaked all users' live events | **Fixed** (reject with `4001` when `is_auth_enabled()` is True and token absent/invalid) |
| **S-03** | `app/core/auth.py:67,224` | `verify_token()` ignored `type` claim; `get_ws_user()` failed open to `"default_user"` | 7-day refresh tokens accepted as access tokens; WS helper silently authenticated unverified clients | **Fixed** (`expected_type="access"`, fail-closed `get_ws_user()`, dynamic `is_auth_enabled()`) |
| **S-04** | `endpoints/auth.py:146`, `endpoints/terminal.py:33` | Non-constant-time `!=` comparison on secrets | Timing side-channel on API/terminal keys | **Fixed** (`secrets.compare_digest`) |
| **D-01** | `Dockerfile` & `docker-compose.yml` | Referenced missing gitignored `developer_profile.json` and unvendored `src/open-source/{openclaw,ironclaw,hermes-agent,capitol-ai-grafana}` | `docker compose up -d --build` crashed on every fresh clone | **Fixed** (portable multi-stage build + optional Compose profiles) |
| **D-02** | `docker-compose.prod.yml:12,20,47` | Mismatched `POSTGRES_USER` vs healthcheck/DSN credentials and hardcoded default password | Production compose stack failed Postgres healthcheck & auth immediately | **Fixed** (consistent env-driven credentials, mandatory prod password) |
| **O-01** | `app/config.py`, `identity.py`, `agent_spawner.py`, `bounty_tools.py` | Hardcoded internal monitoring URL, personal email address, and personal GitHub handle | Privacy & open-source portability leak | **Fixed** (sanitized to config-driven placeholders) |
| **O-02** | Repo Root & `README.md` | Stray pip log file `/1.1.0`, 36 `.playwright-mcp/*.yml` debug dumps, missing `LICENSE`, space in `HARNESS_ ENGINEERING.md`, `README.md` documented `docker compose down -v` as *"preserves database"* | Broken license link, repo bloat, and data-loss doc bug | **Fixed** |

---

### 2. Resolved Technical Debt & Ongoing Modularization

#### A. Modularized "God Files" & Extracted Subsystems
| Area | Implemented Refactoring | Current Status |
|---|---|---|
| **Declarative Agent Catalog** | Extracted 79 agent templates out of `app/services/agent_spawner.py` into JSON/YAML manifests under `app/agents/catalog/` with loader `app/agents/catalog_loader.py` | **Completed** (`tests/test_agent_catalog.py`) |
| **Modular Lifecycle Bootstrap** | Extracted startup/shutdown logic from `app/main.py` into `app/bootstrap/` (`lifespan.py`, `security.py`, `background.py`, `channels.py`) | **Completed** |
| **Unified Context Pipeline** | Consolidated overlapping context helpers behind `app/core/context_pipeline.py` (`Retrieve -> Rank -> Dedupe -> Budget -> Compact`) | **Completed** (`tests/test_context_pipeline.py`) |
| **Unified Typed EventStream** | Standardized action/observation/state/token envelopes in `app/core/event_stream.py` with monotonic sequence tracking | **Completed** (`tests/test_event_stream.py`) |
| **Tool Guard Consolidation** | Aligned repetition limits and consolidated guard contracts across `app/core/tool_guard.py` and `app/core/tool_guards.py` | **Completed** (`tests/test_tool_guards.py`) |
| **Frontend Asset Cleanup & Lint** | Fixed `frontend/atsets/` typo to `frontend/assets/`, resolved all **108** frontend ESLint errors (`0 errors`), and standardized on a 100% pure-English UI | **Completed** (`91/91` Vitest PASS, `0` lint errors) |

#### B. Quality Gates & Verification Coverage
- **Backend Automated Tests (`tests/`)**: Added `tests/` suite covering `test_agent_catalog.py`, `test_boundaries_and_regressions.py`, `test_context_pipeline.py`, `test_event_stream.py`, `test_security_guards.py`, and `test_tool_guards.py` (**23/23 tests passing** via `python3 -m unittest discover -s tests -v`).
- **Frontend Verification**: `npm run build --prefix frontend` (`tsc` + Vite), `npm run lint --prefix frontend` (**0 errors**), and `npm run test --prefix frontend` (**91/91 passing**).
- **CI/CD & OpenAPI Codegen**: Added `.github/workflows/ci.yml` and `scripts/generate-api-types.sh` for typed frontend-backend contract synchronization.

---

## Part II — Synthesizing the Best Open-Source Agent Architectures

To make Nexus the definitive open-source multi-agent platform, v2 combines the strongest proven primitives from top GitHub projects without inheriting their bloat:

| Capability | Reference Project | Key Architectural Innovation Adopted in Nexus v2 |
|---|---|---|
| **1. Typed Cyclic State Graphs** | **LangGraph** | Model `NexusExecutionPipeline` as an explicit typed `StateGraph` (`Plan -> Think -> Discuss -> Execute -> Verify -> Report`) with deterministic transitions, Postgres checkpoints per turn, replay, and first-class HITL approvals. |
| **2. EventStream & Isolated Runtime** | **OpenHands** | Decouple the **Agent Brain** from the **Execution Runtime** via an immutable, append-only `EventStream` (`app/core/event_stream.py`) — powering live UI streaming, audit logs, replay, and crash resume from ONE source of truth. |
| **3. Progressive Skill & Context Harness** | **Claude Code / Anthropic** | Keep a **cache-stable prefix** (identity + core tools), expose lightweight metadata indexes for skills (`SKILL.md`) and deferred tools, and load full schemas/instructions on demand through `ContextPipeline` (`app/core/context_pipeline.py`). |
| **4. Middleware Chain & Verification Integrity** | **DeerFlow** | Enforce composable guards around every LLM & tool turn (`Auth -> Policy -> LoopDetector -> TokenGovernor -> SecretRedactor -> Telemetry`) plus non-bypassable **Teeth-Tested Verifiers** (`LedgerVerifier`, `GoalComplianceChecker`). |
| **5. Code-First Action Mode** | **Smolagents** | Offer sandboxed code execution for quantitative, data-science, and multi-step transformation tasks inside the Docker sandbox rather than long chains of JSON tool calls. |
| **6. Declarative Role Teams & Handoffs** | **CrewAI / MS Agent Framework** | Externalize all 79 agent templates into schema-validated catalog manifests (`app/agents/catalog/` + `app/agents/catalog_loader.py`) with capability tags, budget caps, and typed handoff contracts. |
| **7. Universal Tool Protocol** | **MCP (Model Context Protocol)** | Standardize internal tools AND external integrations on MCP (`stdio`, Streamable HTTP, OAuth 2.1 PKCE) with automatic payload pruning before context injection. |
| **8. Typed Frontend-Backend Contracts** | **Modern Full-Stack Best Practice** | Auto-generate TypeScript API types from FastAPI's `/openapi.json` via `scripts/generate-api-types.sh` so backend & frontend contracts never drift. |

---

## Part III — Nexus v2 Modular Architecture & Repository Layout

### 1. Modular Repository Layout

```text
nexus/
├── .github/
│   └── workflows/
│       └── ci.yml                     # Pytest/Unittest, py_compile, TSC, ESLint, Vitest
├── app/                               # Python 3.12+ FastAPI Control Plane
│   ├── bootstrap/                     # Modular lifecycle hooks (lifespan, security, background, channels)
│   ├── agents/                        # Declarative agent catalog + catalog_loader.py
│   ├── api/                           # Thin HTTP/WS/SSE routers + OpenAI /v1 surface
│   ├── core/                          # EventStream, ContextPipeline, TaskRunner, Auth, TokenGovernor
│   ├── orchestration/                 # Unified Turn Pipeline: planner, debate, worker, verifier, report
│   ├── memory/                        # L0->L3 memory layers + Dreaming consolidation
│   ├── rag/                           # Hybrid pgvector + FTS + GraphRAG + Reranker
│   ├── xskill/                        # Continual learning & trajectory compression
│   ├── mcp/                           # MCP client/server, dynamic registry, 68 modular toolsets
│   ├── security/                      # 13-layer security (auth, policy, SSRF, scanner, audit)
│   ├── channels/                      # 9 omnichannel adapters + unified MessageRouter
│   └── models/                        # SQLAlchemy 2.0 ORM models + Alembic migrations
├── frontend/                          # React 19 + TypeScript 5.7 + Vite 6 Control Plane
│   └── src/
│       ├── api/                       # HTTP client, SSE/WS streams, generated OpenAPI types
│       ├── components/                # Chat, Process Timeline, Artifacts, Dashboard, Terminal, Admin
│       ├── stores/                    # Zustand 5 state stores
│       └── __tests__/                 # Vitest unit tests (91 tests)
├── tests/                             # Backend unit & regression suite (23 tests)
├── skills/                            # Portable SKILL.md skill packages (loaded on demand)
├── docker/                            # Entrypoints & specialized Dockerfiles
├── scripts/                           # quickstart.sh, generate-api-types.sh, setup_stealth_browser.py
├── docs/                              # Architecture, Quickstart, Technical & Functional docs
├── AGENTS.md                          # Instructions for AI coding agents
├── Makefile                           # Unified developer task runner
├── docker-compose.yml                 # Default dev/self-host stack with modular profiles
└── docker-compose.prod.yml            # Hardened production deployment
```

### 2. Unified EventStream Data Flow

```mermaid
flowchart LR
    USER["User / Channel / Cron / API"] --> GW["API & Auth Layer<br/>(JWT · Rate Limit · Mutex)"]
    GW --> GRAPH["Typed StateGraph Orchestrator<br/>(Plan → Think → Discuss → Execute → Verify)"]
    GRAPH <--> CTX["Unified ContextPipeline<br/>(L0-L3 Memory · Hybrid RAG · XSkill · Progressive Skills)"]
    GRAPH --> BUS["Immutable EventStream<br/>(Action / Observation / State / Token)"]
    BUS --> RT["Sandboxed Runtime & MCP Gateway<br/>(Policy → HITL Approval → SSRF → Execute → SecretScan)"]
    BUS --> STORE[("PostgreSQL Checkpoints & Replay<br/>+ Redis Pub/Sub")]
    BUS --> UI["Live UI / WebSocket / SSE / Channels"]
```

---

## Part IV — Phased Refactoring Roadmap Status

| Phase | Goal | Key Deliverables | Status |
|---|---|---|---|
| **Phase 1** | **Stability, Security & 1-Command DX** | Fixed CLI/syntax/duplicate bugs; closed `/system` & WebSocket auth bypasses; sanitized personal/internal leaks; fixed `Dockerfile` & `docker-compose*.yml`; added `Makefile`, `quickstart.sh`, `LICENSE`, `AGENTS.md`, `SECURITY.md`, `CONTRIBUTING.md`, modern `README.md` & docs. | **Completed** |
| **Phase 2** | **Testing Foundation & CI/CD** | Created `tests/` backend test suite (23 unit & regression tests covering auth, boundaries, tool guards, security guards, catalog, context pipeline, event stream); resolved all 108 frontend ESLint errors (`0 errors`); added `.github/workflows/ci.yml`. | **Completed** |
| **Phase 3** | **Modularization & Deduplication** | Externalized 79 agent templates into `app/agents/catalog/` + `catalog_loader.py`; extracted `app/bootstrap/` lifecycle modules; unified `app/core/context_pipeline.py`; aligned tool guards; fixed `frontend/assets/` path; converted entire repo & docs to 100% pure English. | **Completed** |
| **Phase 4** | **EventStream & Typed Contracts** | Added typed `app/core/event_stream.py` unified envelope + sequence tracking; added `scripts/generate-api-types.sh` OpenAPI -> TypeScript contract codegen; hardened lightweight preview server (`server.mjs`) with non-blocking frontend builds. | **Completed** |
