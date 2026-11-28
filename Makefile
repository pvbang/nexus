.PHONY: help quickstart up up-full down restart logs ps build \
        dev dev-infra dev-backend dev-frontend preview \
        install install-backend install-frontend \
        migrate seed doctor test test-frontend lint lint-frontend \
        backup-db clean

# Default target
.DEFAULT_GOAL := help

PYTHON ?= python3
UV ?= uv
COMPOSE ?= docker compose

help: ## Show all available Nexus commands
	@echo ""
	@echo "  Nexus — Multi-Agent Orchestration Platform"
	@echo "  =========================================="
	@echo ""
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'
	@echo ""

# ------------------------------------------------------------------------------
# One-Command Quickstart & Docker Stack
# ------------------------------------------------------------------------------
quickstart: ## Bootstrap .env with secure secrets and launch Nexus via Docker
	@bash scripts/quickstart.sh

up: ## Start Nexus stack (Postgres + pgvector + Redis + Nexus App on :8899)
	$(COMPOSE) up -d --build
	@echo "Nexus running at http://localhost:$${NEXUS_BACKEND_PORT:-8899}"
	@echo "API docs at      http://localhost:$${NEXUS_BACKEND_PORT:-8899}/api/docs"

up-full: ## Start full stack including Public Gateway (:18800) and Ollama (:11434)
	$(COMPOSE) --profile gateway --profile local-llm up -d --build

down: ## Stop all containers (preserves database and workspace volumes)
	$(COMPOSE) down

restart: ## Restart Nexus application container
	$(COMPOSE) restart nexus

logs: ## Tail Nexus application logs
	$(COMPOSE) logs -f nexus

ps: ## Show running container status
	$(COMPOSE) ps

build: ## Build Nexus Docker image (core mode)
	$(COMPOSE) build nexus

# ------------------------------------------------------------------------------
# Local Development (Hot Reload)
# ------------------------------------------------------------------------------
install: install-backend install-frontend ## Install both backend and frontend dependencies

install-backend: ## Create .venv and install Python backend dependencies
	@if command -v $(UV) >/dev/null 2>&1; then \
		$(UV) venv .venv && $(UV) pip install --python .venv/bin/python -e ".[dev]"; \
	else \
		$(PYTHON) -m venv .venv && .venv/bin/pip install -e ".[dev]"; \
	fi

install-frontend: ## Install frontend Node.js dependencies
	npm ci --prefix frontend

dev-infra: ## Start only PostgreSQL + Redis in Docker for local dev
	$(COMPOSE) up -d postgres redis

migrate: ## Run Alembic database migrations
	alembic upgrade head

seed: ## Seed default agent templates into the database
	$(PYTHON) -m app.cli_seed

dev-backend: ## Start FastAPI backend with live reload on :8000
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend: ## Start Vite React frontend dev server on :3000
	npm run dev --prefix frontend

preview: ## Start lightweight Node.js preview server (no Docker/Postgres required)
	npm run build:frontend && node server.mjs

# ------------------------------------------------------------------------------
# Quality, Diagnostics & Maintenance
# ------------------------------------------------------------------------------
doctor: ## Run Nexus system diagnostics via CLI
	$(PYTHON) -m app.cli doctor

test: test-backend test-frontend ## Run backend and frontend test suites

test-backend: ## Run Python backend unit tests (pytest or unittest fallback)
	@if command -v pytest >/dev/null 2>&1; then \
		pytest -v tests; \
	else \
		$(PYTHON) -m unittest discover -s tests -v; \
	fi

test-frontend: ## Run frontend Vitest suite
	npm run test --prefix frontend

lint: lint-frontend ## Run linters across backend and frontend
	@if command -v ruff >/dev/null 2>&1; then ruff check app tests; fi

lint-frontend: ## Run frontend ESLint
	npm run lint --prefix frontend

generate-types: ## Generate frontend/src/types/api.generated.ts from FastAPI OpenAPI schema
	@bash scripts/generate-api-types.sh

backup-db: ## Dump PostgreSQL database to backups/nexus_<timestamp>.sql
	@mkdir -p backups
	@docker exec nexus-postgres pg_dump -U $${POSTGRES_USER:-nexus} $${POSTGRES_DB:-nexus} > backups/nexus_$$(date +%Y%m%d_%H%M%S).sql
	@echo "Backup saved under backups/"

clean: ## Remove local build artifacts and Python caches
	find app -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	rm -rf frontend/dist .pytest_cache .mypy_cache
