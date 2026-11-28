"""
Nexus Bootstrap - Startup Security Validation & Guards.

Enforces fail-fast production invariants (default secrets, terminal API key),
configures SSRF protection, and optionally runs the startup security audit.
"""

from __future__ import annotations

import asyncio
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

_DEFAULT_SECRETS = frozenset({"change-me-in-production", "change-me-jwt-secret"})


def validate_startup_security(settings: Any) -> None:
    """Validate mandatory security settings at application startup.

    Raises RuntimeError in production if default secrets or an empty
    ``TERMINAL_API_KEY`` are detected. Logs warnings in non-production environments.
    """
    if settings.is_production:
        if settings.app_secret_key in _DEFAULT_SECRETS:
            logger.critical(
                "INSECURE: app_secret_key is still the default value! Set APP_SECRET_KEY in .env"
            )
            raise RuntimeError("Cannot start in production with default APP_SECRET_KEY")
        if settings.jwt_secret_key in _DEFAULT_SECRETS:
            logger.critical(
                "INSECURE: jwt_secret_key is still the default value! Set JWT_SECRET_KEY in .env"
            )
            raise RuntimeError("Cannot start in production with default JWT_SECRET_KEY")
    else:
        if (
            settings.app_secret_key in _DEFAULT_SECRETS
            or settings.jwt_secret_key in _DEFAULT_SECRETS
        ):
            logger.warning(
                "Using default secret keys — change APP_SECRET_KEY and JWT_SECRET_KEY before production!"
            )

    if not settings.terminal_api_key:
        if settings.is_production:
            logger.critical("INSECURE: TERMINAL_API_KEY unset — terminal endpoints open!")
            raise RuntimeError(
                "Cannot start in production without TERMINAL_API_KEY "
                "(terminal endpoints run shell commands)"
            )
        logger.warning(
            "TERMINAL_API_KEY not set — terminal endpoints unprotected (dev only)!"
        )


def configure_ssrf_guard_from_settings(settings: Any) -> None:
    """Apply SSRF guard allowlist flags from application settings."""
    try:
        from app.security.ssrf_guard import SSRFConfig, configure_ssrf_guard

        configure_ssrf_guard(
            SSRFConfig(
                allow_localhost=settings.ssrf_allow_localhost,
                allow_private=settings.ssrf_allow_private,
            )
        )
        logger.info(
            "ssrf_guard_configured",
            allow_localhost=settings.ssrf_allow_localhost,
            allow_private=settings.ssrf_allow_private,
        )
    except Exception as exc:
        logger.warning("ssrf_guard_config_failed", error=str(exc))


async def run_startup_security_audit(settings: Any, timeout: float = 10.0) -> None:
    """Run the quick security audit at startup if enabled in configuration."""
    if not settings.security_audit_on_startup:
        return
    try:
        from app.security.audit import get_security_audit_runner

        audit_runner = get_security_audit_runner()
        report = await asyncio.wait_for(audit_runner.run_audit(deep=False), timeout=timeout)
        logger.info(
            "startup_security_audit",
            passed=report.passed,
            findings=report.total_findings,
            critical=report.critical_count,
        )
    except asyncio.TimeoutError:
        logger.warning(
            "startup_audit_timeout",
            msg=f"Security audit skipped (exceeded {timeout:.0f}s)",
        )
    except Exception as exc:
        logger.warning("startup_audit_failed", error=str(exc))
