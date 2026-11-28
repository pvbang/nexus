# Nexus — Quick Start & Deployment Guide

This guide covers the fastest, most reliable ways to run **Nexus** locally, via Docker, or in hardened production environments.

---

## 1. Prerequisites

| Mode | Requirements |
|---|---|
| **Docker All-in-One (Recommended)** | Docker + Docker Compose v2 (`docker compose`) |
| **Local Hot-Reload Development** | Docker (Postgres + Redis), Python 3.12+ (`uv` recommended), Node.js 20+ |
| **Lightweight UI Preview** | Node.js 20+ only (no database, in-memory preview backend) |

> **No API Key Required to Try Nexus**: Free fallback providers (`KILO_GATEWAY_ENABLED`, `POLLINATION_ENABLED`, `G4F_ENABLED`) are enabled by default. Add your own LLM provider keys whenever you want frontier models.

---

## 2. Fastest Start: One-Command Docker Bootstrap

```bash
git clone https://github.com/<your-org>/nexus.git
cd nexus
bash scripts/quickstart.sh
```

What `scripts/quickstart.sh` does automatically:
1. Verifies Docker & Docker Compose v2 availability.
2. Copies `.env.example` → `.env` if not already present.
3. Generates unique 256-bit cryptographic secrets for `APP_SECRET_KEY` and `JWT_SECRET_KEY`.
4. Starts **PostgreSQL 16 + pgvector**, **Redis 7**, and **Nexus** (`FastAPI + React SPA`).
5. Polls `http://localhost:8899/health` until ready.

Once ready:
- **Web Dashboard**: [http://localhost:8899](http://localhost:8899)
- **OpenAPI / Swagger Docs**: [http://localhost:8899/api/docs](http://localhost:8899/api/docs)

### Optional Docker Compose Profiles

```bash
# Add Public Gateway (:18800) for external tokenized inbox
docker compose --profile gateway up -d

# Add local Ollama container (:11434) for 100% offline LLM execution
docker compose --profile local-llm up -d
docker exec -it nexus-ollama ollama pull qwen2.5:14b

# Build isolated security toolkit image (nmap, nuclei, sqlmap, etc.)
docker compose --profile tools build

# Build full Nexus image including Playwright/Patchright browsers
NEXUS_INSTALL_FULL=true NEXUS_INSTALL_BROWSERS=true docker compose up -d --build
```

---

## 3. Local Hot-Reload Development (Backend + Frontend)

Best for hacking on Python orchestration or React components with instant reload.

```bash
# Step 1: Start Postgres + Redis containers
make dev-infra

# Step 2: Configure .env (already pre-wired to localhost:5433 & localhost:6380)
cp .env.example .env

# Step 3: Install Python backend & run migrations
make install-backend
source .venv/bin/activate
make migrate
make seed
make dev-backend
# FastAPI now listening on http://localhost:8000

# Step 4 (new terminal): Install & start Vite frontend
make install-frontend
make dev-frontend
# React UI now listening on http://localhost:3000 (auto-proxies /api, /v1, /ws to :8000)
```

---

## 4. LLM Provider Configuration Recipes

Edit `.env` and pick any provider (or combine them via `LLM_FALLBACK_PROVIDERS`):

### A. OpenRouter (Recommended — 100+ Models, Single Key)
```env
CORE_LLM_PROVIDER=openrouter
CORE_LLM_API_KEY=sk-or-v1-...
CORE_LLM_BASE_URL=https://openrouter.ai/api/v1
CORE_LLM_MODEL=anthropic/claude-sonnet-4

AGENT_LLM_PROVIDER=openrouter
AGENT_LLM_API_KEY=sk-or-v1-...
AGENT_LLM_BASE_URL=https://openrouter.ai/api/v1
AGENT_LLM_MODEL=google/gemini-2.5-flash
```

### B. Google Gemini
```env
CORE_LLM_PROVIDER=gemini
CORE_LLM_API_KEY=AIza...
CORE_LLM_MODEL=gemini-2.5-pro

AGENT_LLM_PROVIDER=gemini
AGENT_LLM_API_KEY=AIza...
AGENT_LLM_MODEL=gemini-2.5-flash
```

### C. OpenAI
```env
CORE_LLM_PROVIDER=openai
CORE_LLM_API_KEY=sk-...
CORE_LLM_MODEL=gpt-4.1

AGENT_LLM_PROVIDER=openai
AGENT_LLM_API_KEY=sk-...
AGENT_LLM_MODEL=gpt-4o-mini
```

### D. Local & Private (Ollama / vLLM / LM Studio)
```env
LOCAL_LLM_ENABLED=true
LOCAL_LLM_BASE_URL=http://host.docker.internal:11434/v1   # or http://ollama:11434/v1 with --profile local-llm
LOCAL_LLM_MODEL=qwen2.5:14b

CORE_LLM_PROVIDER=local
CORE_LLM_BASE_URL=http://host.docker.internal:11434/v1
CORE_LLM_MODEL=qwen2.5:14b
```

### E. AWS Bedrock
```env
CORE_LLM_PROVIDER=bedrock
CORE_LLM_MODEL=us.anthropic.claude-opus-4-6-v1
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1
```

> Apply `.env` updates without restarting via `POST /api/v1/system/reload-config` (authenticated) or `make restart`.

---

## 5. Production Deployment Checklist

Use `docker-compose.prod.yml` behind a TLS reverse proxy (Caddy, Nginx, or Cloudflare Tunnel):

1. Set `APP_ENV=production` and `APP_DEBUG=false`.
2. Generate strong secrets (`openssl rand -hex 32`):
   - `APP_SECRET_KEY`
   - `JWT_SECRET_KEY`
   - `TERMINAL_API_KEY`
   - `POSTGRES_PASSWORD`
3. Enable admin login using a bcrypt hash (`ADMIN_PASSWORD_HASH`) rather than plaintext `ADMIN_PASSWORD`:
   ```bash
   python3 -c 'from passlib.hash import bcrypt; print(bcrypt.hash("your-strong-password"))'
   ```
4. Restrict `CORS_ORIGINS` to your exact HTTPS domain (e.g. `https://nexus.example.com`). Production boot intentionally fails fast if `CORS_ORIGINS=*` or default secrets are detected.
5. Launch:
   ```bash
   docker compose -f docker-compose.prod.yml up -d
   ```

---

## 6. Troubleshooting

| Symptom | Cause & Fix |
|---|---|
| `Port 5433` or `8899` already in use | Override `NEXUS_PG_PORT`, `NEXUS_REDIS_PORT`, or `NEXUS_BACKEND_PORT` in `.env`. |
| `Cannot start in production with default APP_SECRET_KEY` | Expected fail-fast protection. Run `openssl rand -hex 32` and update `APP_SECRET_KEY` + `JWT_SECRET_KEY` in `.env`. |
| `Cannot start in production without TERMINAL_API_KEY` | Set a strong random `TERMINAL_API_KEY` in `.env`. |
| `alembic upgrade head` fails locally | Verify Postgres is running (`docker compose ps`) and `DATABASE_URL` in `.env` matches `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` / `NEXUS_PG_PORT`. |
| WebSocket closes with code `4001` | Auth is enabled (`ADMIN_PASSWORD` or custom `JWT_SECRET_KEY` is set); log in via `/login` so the frontend attaches `?token=<access_jwt>`. |
| Slow first Docker build | Default build skips Chromium/Patchright (`NEXUS_INSTALL_BROWSERS=false`). Enable browsers only when you need stealth web automation. |
