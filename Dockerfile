# ============================================================
# Nexus - Production All-in-One Dockerfile
# Multi-stage build: React/Vite Frontend + Python 3.12 FastAPI Backend
#
# Build modes:
#   Fast/Core (default): docker build -t nexus:latest .
#   Full (+Browsers/OCR): docker build --build-arg INSTALL_FULL=true --build-arg INSTALL_BROWSERS=true -t nexus:full .
# ============================================================

# ------------------------------------------------------------
# Stage 1: Build Frontend (React 19 + TypeScript + Vite 6)
# ------------------------------------------------------------
FROM node:22-alpine AS frontend-build
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

# ------------------------------------------------------------
# Stage 2: Runtime (Python 3.12 + FastAPI + Static SPA)
# ------------------------------------------------------------
FROM python:3.12-slim AS runtime

ARG INSTALL_FULL=false
ARG INSTALL_BROWSERS=false

WORKDIR /app

# Core system dependencies + document rendering (WeasyPrint/Pandoc) & diagnostics
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash \
    build-essential \
    ca-certificates \
    curl \
    dnsutils \
    ffmpeg \
    git \
    iproute2 \
    jq \
    libcairo2 \
    libffi-dev \
    libgdk-pixbuf-2.0-0 \
    libharfbuzz0b \
    libpango-1.0-0 \
    libpangoft2-1.0-0 \
    pandoc \
    procps \
    tesseract-ocr \
    tesseract-ocr-vie \
    whois \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast deterministic Python dependency resolution
RUN pip install --no-cache-dir uv

# Copy Python manifest first for optimal Docker layer caching
COPY pyproject.toml .
RUN if [ "$INSTALL_FULL" = "true" ]; then \
        uv pip install --system --no-cache ".[full]"; \
    else \
        uv pip install --system --no-cache "."; \
    fi

# Optional headless browsers (Playwright / Patchright) for web-agent workflows
RUN if [ "$INSTALL_BROWSERS" = "true" ]; then \
        python -m playwright install --with-deps chromium && \
        python -m patchright install chromium || true; \
    fi

# Copy application source (only tracked, portable repository files)
COPY app/ app/
COPY alembic/ alembic/
COPY alembic.ini .
COPY assets/ assets/
COPY skills/ skills/
COPY docker/entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

# Copy compiled frontend static bundle
COPY --from=frontend-build /frontend/dist /app/static

# Create non-privileged workspace directory
RUN mkdir -p /app/workspace_data && chmod 775 /app/workspace_data \
    && ln -sf /app/workspace_data /workspace

EXPOSE 8000 18800 19000-19049

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    NEXUS_SERVE_FRONTEND=true \
    STATIC_DIR=/app/static \
    AUTO_SCALE=true \
    RUNNING_IN_DOCKER=1 \
    WORKSPACE_DIR=/app/workspace_data

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=5 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["/app/entrypoint.sh"]
