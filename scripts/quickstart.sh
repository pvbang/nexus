#!/usr/bin/env bash
# ==============================================================================
# Nexus Quickstart Bootstrapper
# Sets up .env with cryptographic secrets, checks Docker, starts the stack,
# and verifies /health automatically.
#
# Usage:
#   bash scripts/quickstart.sh           # Default: Docker Compose all-in-one
#   bash scripts/quickstart.sh --dev     # Start Postgres + Redis only for local dev
# ==============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

MODE="docker"
if [[ "${1:-}" == "--dev" ]]; then
  MODE="dev"
fi

bold()  { printf "\033[1m%s\033[0m\n" "$*"; }
info()  { printf "\033[36m[nexus]\033[0m %s\n" "$*"; }
ok()    { printf "\033[32m[ok]\033[0m    %s\n" "$*"; }
warn()  { printf "\033[33m[warn]\033[0m  %s\n" "$*"; }
err()   { printf "\033[31m[err]\033[0m   %s\n" "$*" >&2; }

generate_secret() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 32
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c "import secrets; print(secrets.token_hex(32))"
  else
    date +%s%N | sha256sum | cut -d' ' -f1
  fi
}

bold "=== Nexus Quickstart ==="

# 1. Check Docker
if ! command -v docker >/dev/null 2>&1; then
  err "Docker is not installed. Install Docker Desktop or Docker Engine first: https://docs.docker.com/get-docker/"
  exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
  err "Docker Compose v2 plugin is required (docker compose)."
  exit 1
fi

# 2. Create .env from template if absent & populate random secrets
if [[ ! -f .env ]]; then
  info "Creating .env from .env.example..."
  cp .env.example .env

  APP_SEC="$(generate_secret)"
  JWT_SEC="$(generate_secret)"

  # Portable in-place replacement (macOS & Linux compatible)
  if command -v python3 >/dev/null 2>&1; then
    python3 - "$APP_SEC" "$JWT_SEC" <<'PY'
import pathlib, sys
app_sec, jwt_sec = sys.argv[1], sys.argv[2]
p = pathlib.Path(".env")
text = p.read_text(encoding="utf-8")
text = text.replace("APP_SECRET_KEY=change-me-in-production", f"APP_SECRET_KEY={app_sec}")
text = text.replace("JWT_SECRET_KEY=change-me-jwt-secret", f"JWT_SECRET_KEY={jwt_sec}")
p.write_text(text, encoding="utf-8")
PY
    ok "Generated fresh cryptographic APP_SECRET_KEY and JWT_SECRET_KEY in .env"
  else
    warn "python3 not found; please replace change-me-* secrets in .env before production."
  fi
else
  info "Using existing .env file."
fi

# 3. Launch requested mode
if [[ "$MODE" == "dev" ]]; then
  info "Starting PostgreSQL (pgvector) and Redis for local development..."
  docker compose up -d postgres redis
  ok "Infrastructure ready!"
  echo ""
  echo "Next steps for local hot-reload development:"
  echo "  1. Backend:  make install-backend && source .venv/bin/activate && make migrate && make dev-backend"
  echo "  2. Frontend: make install-frontend && make dev-frontend"
  echo "  3. Open UI:  http://localhost:3000"
  exit 0
fi

info "Building and starting Nexus all-in-one stack..."
docker compose up -d --build

PORT="${NEXUS_BACKEND_PORT:-8899}"
HEALTH_URL="http://localhost:${PORT}/health"

info "Waiting for Nexus health check at ${HEALTH_URL}..."
for i in $(seq 1 40); do
  if curl -fsS "$HEALTH_URL" >/dev/null 2>&1; then
    ok "Nexus is healthy and ready!"
    echo ""
    echo "  Web Dashboard:  http://localhost:${PORT}"
    echo "  API Swagger UI: http://localhost:${PORT}/api/docs"
    echo "  Health Check:   ${HEALTH_URL}"
    echo ""
    echo "Tip: Edit .env to add your OpenAI / OpenRouter / Gemini / Bedrock / Ollama keys,"
    echo "     or start chatting right away using the built-in free fallback providers."
    exit 0
  fi
  sleep 3
done

warn "Nexus container started, but health check timed out after 120s."
echo "Inspect logs with: docker compose logs -f nexus"
exit 1
