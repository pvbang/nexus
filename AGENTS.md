# AGENTS.md — AI Coding Agent Guide for Nexus

This file provides repository-specific context, boundaries, and verification commands for autonomous coding agents (Claude Code, Codex, OpenHands, Cursor, Windsurf, Kilo, etc.) working on Nexus.

---

## Repository Map

```text
nexus/
├── app/                     # Python 3.12+ FastAPI backend (~413 modules)
│   ├── api/v1/              # REST API routers, schemas, WebSocket (/ws/*), preview proxy
│   ├── orchestration/       # Unified Turn Pipeline (Think → Discuss → Execute → Report)
│   ├── core/                # Auth, context engine, token governor, circuit breaker, task runner
│   ├── mcp/                 # Dynamic MCP tool registry, executor, external MCP bridge, 68 tool modules
│   ├── memory/              # 4-layer memory (L0→L3), dreaming consolidation, active recall
│   ├── rag/                 # Hybrid pgvector + FTS + GraphRAG + cross-encoder reranker
│   ├── xskill/              # Continual learning (skills, experiences, critique, trajectory)
│   ├── security/            # SSRF guard, secret scanner, audit runner, authorization gate
│   ├── channels/            # 9 omnichannel adapters (Telegram, Discord, Slack, Email, etc.)
│   ├── project_builder/     # Blueprint → Scaffold → Implement → Test → Visual QA
│   ├── models/              # SQLAlchemy 2.0 async ORM models (PostgreSQL + pgvector)
│   └── services/            # LLM multi-provider client, agent spawner, report agent
├── frontend/                # React 19 + TypeScript 5.7 + Vite 6 + Zustand 5 + Tailwind CSS
│   └── src/
│       ├── api/             # HTTP client, SSE streaming handlers, WebSocket clients
│       ├── components/      # Chat, Process Timeline, Artifacts, Dashboard, Terminal, Admin
│       ├── stores/          # Zustand state stores (session, execution, process, auth)
│       └── __tests__/       # Vitest unit tests
├── alembic/                 # PostgreSQL schema migrations (19 revisions)
├── skills/                  # Portable SKILL.md agent skill packages
├── docker/                  # Entrypoints & specialized Dockerfiles
├── scripts/                 # Developer bootstrap & operational scripts
├── docs/                    # Architecture blueprints, quickstart, technical & functional docs
└── server.mjs               # Lightweight Node.js preview server (port 3000)
```

---

## Commands

| Task | Command |
|------|---------|
| Frontend type-check & build | `npm run build --prefix frontend` |
| Frontend unit tests | `npm run test --prefix frontend` |
| Frontend lint | `npm run lint --prefix frontend` |
| Backend syntax verification | `python3 -m py_compile $(find app -name '*.py')` |
| Backend lint (if ruff installed) | `ruff check app` |
| Run migrations | `alembic upgrade head` |
| Run backend locally | `uvicorn app.main:app --reload --port 8000` |
| Run frontend locally | `npm run dev --prefix frontend` |
| Start full Docker stack | `docker compose up -d --build` |

---

## Hard Boundaries & Rules

1. **Authentication Boundary**: Never mount mutating or sensitive endpoints on public routers in `app/api/v1/router.py`. WebSocket endpoints (`/ws/chat/*`, `/ws/monitor`) must reject unauthenticated clients whenever `is_auth_enabled()` is True.
2. **No Hardcoded Identities or Secrets**: Never hardcode personal emails, GitHub usernames, internal company URLs, or database passwords. Read all configuration from `app/config.py` (`get_settings()`).
3. **Docker Portability**: `Dockerfile` must only `COPY` tracked repository files — never reference gitignored files (like `developer_profile.json`) or external unvendored subrepos.
4. **Python Compatibility**: Target Python 3.12+ (avoid unnecessary 3.12-only syntax pitfalls where simple 3.11-compatible idioms are equally clean).
5. **Frontend Build Integrity**: Always keep `npm run build --prefix frontend` and `npm run test --prefix frontend` green after UI changes.
6. **Surgical Edits**: Prefer targeted module edits over giant rewrites; when modifying God files (`agent_spawner.py`, `nexus_orchestrator.py`, `pipeline.py`, `ChatPanel.tsx`), extract cohesive helpers instead of growing the monolith further.
