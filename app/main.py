"""
Nexus - FastAPI Application Entry Point.

Application entrypoint, router mounting, middleware, and lifecycle hooks.
Startup and teardown orchestration lives in ``app/bootstrap/``.
"""

# Load .env into os.environ FIRST — many tools read env vars directly
from dotenv import load_dotenv

load_dotenv(override=False)  # Don't override already-set env vars

import logging
import os
from pathlib import Path

# Suppress noisy LiteLLM debug logs before any litellm import
logging.getLogger("LiteLLM").setLevel(logging.WARNING)
logging.getLogger("LiteLLM Proxy").setLevel(logging.WARNING)
logging.getLogger("litellm").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)

# Suppress noisy HuggingFace/filelock debug logs (model download/cache lock spam)
logging.getLogger("filelock").setLevel(logging.WARNING)
logging.getLogger("transformers").setLevel(logging.WARNING)
logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
logging.getLogger("huggingface_hub").setLevel(logging.WARNING)

# Suppress noisy ddgs/primp/Rust library debug logs (search engine internals)
logging.getLogger("ddgs").setLevel(logging.WARNING)
logging.getLogger("ddgs.ddgs").setLevel(logging.WARNING)
logging.getLogger("primp").setLevel(logging.WARNING)
logging.getLogger("cookie_store").setLevel(logging.WARNING)
logging.getLogger("h2").setLevel(logging.WARNING)
logging.getLogger("hyper_util").setLevel(logging.WARNING)
logging.getLogger("rustls").setLevel(logging.WARNING)
logging.getLogger("reqwest").setLevel(logging.WARNING)

# Force litellm verbose off at module level (before litellm is imported by tools)
try:
    import litellm

    litellm.set_verbose = False
    litellm.suppress_debug_info = True
except ImportError:
    pass

import structlog
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app import __app_name__, __version__
from app.api.v1.endpoints.openai_compat import router as openai_compat_router
from app.api.v1.router import api_router
from app.api.ws import ws_router
from app.bootstrap import lifespan, setup_channels
from app.config import get_settings

# Import tool modules to trigger registry registration at startup
import app.mcp.tools  # noqa: F401

# Register Hermes Agent tools (if enabled)
try:
    from app.hermes.tools import register_hermes_tools

    register_hermes_tools()
except Exception as _hermes_import_err:
    structlog.get_logger("hermes").warning(
        "hermes_tools_import_failed", error=str(_hermes_import_err)
    )

logger = structlog.get_logger(__name__)
settings = get_settings()


async def _setup_channels() -> None:
    """Backward-compatible wrapper delegating to ``app.bootstrap.setup_channels``."""
    await setup_channels(settings)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    application = FastAPI(
        title=__app_name__,
        version=__version__,
        description="Multi-Agent AI Orchestration Platform with MCP Tools, Hybrid Memory & Continual Learning",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
    )

    _cors_default = "http://localhost:3000,http://localhost:3099,http://localhost:8899,http://127.0.0.1:3000"
    cors_origins = [
        o.strip()
        for o in os.environ.get("CORS_ORIGINS", _cors_default).split(",")
        if o.strip()
    ]
    _allow_all = cors_origins == ["*"]
    if _allow_all and settings.is_production:
        logger.critical(
            "cors_wildcard_in_production",
            message="CORS_ORIGINS=* is DANGEROUS in production! Any origin can call your APIs.",
            hint="Set CORS_ORIGINS to explicit origins (e.g., https://yourdomain.com)",
        )
        raise RuntimeError(
            "Cannot start in production with CORS_ORIGINS=* — set explicit origins."
        )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=not _allow_all,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Rate Limiting Middleware (auto-scaled)
    from app.core.rate_limiter import RateLimitMiddleware

    application.add_middleware(
        RateLimitMiddleware,
        rpm=settings.effective_rate_limit_rpm,
        burst=settings.effective_rate_limit_burst,
        enabled=settings.rate_limit_enabled,
    )
    logger.info(
        "rate_limiter_configured",
        rpm=settings.effective_rate_limit_rpm,
        burst=settings.effective_rate_limit_burst,
        auto_scale=settings.auto_scale,
    )

    # Auto-learn public base URL from incoming requests so preview links work
    @application.middleware("http")
    async def _learn_public_base(request: Request, call_next):
        try:
            from app.core.public_base import derive_base_url, remember_base_url

            remember_base_url(derive_base_url(dict(request.headers)))
        except Exception:
            pass
        return await call_next(request)

    # API & WebSocket Routers
    application.include_router(api_router, prefix="/api/v1")
    application.include_router(openai_compat_router, prefix="/v1")
    application.include_router(ws_router)

    # Preview reverse-proxy (public + SSRF-guarded to the dev-server port range)
    from app.api.preview_router import preview_router

    application.include_router(preview_router)

    # OpenClaw inbound webhook router
    from app.openclaw.inbound import router as openclaw_router

    application.include_router(openclaw_router)

    @application.get("/health")
    async def health_check():
        return {
            "status": "healthy",
            "app": __app_name__,
            "version": __version__,
        }

    @application.get("/metrics")
    async def prometheus_metrics():
        """Prometheus text exposition endpoint (0.0.4)."""
        from app.core.circuit_breaker import get_circuit_breaker
        from app.core.metrics_exporter import render_prometheus

        extra_gauges: dict[str, float] = {}
        try:
            from app.core.system_metrics import collect_process_gauges

            extra_gauges = collect_process_gauges()
        except Exception:
            pass

        body = render_prometheus(
            circuit_status=get_circuit_breaker().get_status(),
            extra_gauges=extra_gauges,
        )
        return PlainTextResponse(
            body, media_type="text/plain; version=0.0.4; charset=utf-8"
        )

    # ============================================================
    # Serve Frontend Static Files (All-in-One Docker mode)
    # ============================================================
    static_dir = os.environ.get("STATIC_DIR", "static")
    serve_frontend = os.environ.get("NEXUS_SERVE_FRONTEND", "false").lower() in (
        "true",
        "1",
        "yes",
    )

    if serve_frontend and Path(static_dir).is_dir():
        assets_dir = Path(static_dir) / "assets"
        if assets_dir.is_dir():
            application.mount(
                "/assets", StaticFiles(directory=str(assets_dir)), name="static-assets"
            )

        index_html = Path(static_dir) / "index.html"

        @application.get("/")
        async def serve_root():
            """Serve index.html for the root path."""
            if index_html.is_file():
                return FileResponse(str(index_html))
            return {"error": "Frontend not found"}

        @application.get("/{path:path}")
        async def serve_spa(request: Request, path: str):
            if path.startswith(
                ("api/", "v1/", "ws/", "preview/", "health", "metrics", "openapi.json")
            ):
                raise HTTPException(status_code=404, detail="Not found")
            file_path = Path(static_dir) / path
            if file_path.is_file():
                return FileResponse(str(file_path))
            if index_html.is_file():
                return FileResponse(str(index_html))
            return {"error": "Frontend not found"}

        logger.info("frontend_static_serving_enabled", static_dir=static_dir)

    return application


app = create_app()


def main():
    """CLI entry point."""
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_debug,
        log_level="debug" if settings.app_debug else "info",
    )


if __name__ == "__main__":
    main()
