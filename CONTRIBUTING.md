# Contributing to Nexus

Thank you for your interest in contributing to **Nexus**! We welcome bug fixes, architecture improvements, new MCP tool modules, portable `SKILL.md` skills, frontend UX enhancements, and documentation updates.

---

## Development Setup

```bash
# 1. Fork & clone
git clone https://github.com/<your-org>/nexus.git && cd nexus

# 2. Start PostgreSQL (pgvector) + Redis
bash scripts/quickstart.sh --dev

# 3. Backend setup (Python 3.12+ recommended, uv for fast installs)
make install-backend
source .venv/bin/activate
make migrate
make seed
make dev-backend   # http://localhost:8000

# 4. Frontend setup (Node.js 20+)
make install-frontend
make dev-frontend  # http://localhost:3000 (proxies /api and /ws to :8000)
```

---

## Engineering Standards

1. **Fix Root Causes, Not Symptoms**: Address underlying design or algorithmic issues instead of fragile regex patches or hardcoded workarounds.
2. **Surgical Pull Requests**: Keep diffs focused on a single feature or fix. Avoid mixing unrelated refactors with bug fixes.
3. **Zero Secret Leaks**: Never commit `.env`, API keys, personal emails, usernames, `developer_profile.json`, or `pentest_scope.yaml`.
4. **Teeth Tests for Guards**: Every security guard, verifier, or regression fix must include a test that fails when the bug is reintroduced and passes with the fix.
5. **Typed Contracts**:
   - Backend: Pydantic v2 schemas, `async`/`await` I/O, structured `structlog` logging, Ruff formatting (`line-length = 100`).
   - Frontend: Strict TypeScript (avoid `any`), Zustand selectors, accessible UI primitives, Vitest unit tests.

---

## Verification Checklist Before Opening a PR

```bash
# Backend syntax & lint
python3 -m py_compile $(find app -name '*.py')
ruff check app

# Frontend type-check, build, lint, and tests
npm run build --prefix frontend
npm run lint --prefix frontend
npm run test --prefix frontend
```

---

## Commit Convention

We follow [Conventional Commits](https://www.conventionalcommits.org/):

- `feat(orchestration): add parallel sub-goal verification gate`
- `fix(auth): reject refresh tokens on protected access endpoints`
- `docs(architecture): add Nexus v2 modular blueprint`
- `refactor(chat): extract streaming trace renderer from ChatPanel`
- `chore(docker): support slim core build target`

---

## Adding New Capabilities

- **New MCP Tool**: Place module under `app/mcp/tools/` and self-register via `registry.register(...)`. Follow the SSRF, Tool Policy, and Secret Scanner guards.
- **New Portable Skill**: Create `skills/<skill-name>/SKILL.md` with clear frontmatter (`name`, `description`) and optional helper scripts under `scripts/`.
- **Database Changes**: Create a new Alembic migration (`alembic revision --autogenerate -m "..."`) and never edit already-shipped migrations.
