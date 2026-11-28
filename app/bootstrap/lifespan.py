"""
Nexus Bootstrap - FastAPI Application Lifespan Context Manager.

Orchestrates startup and shutdown across security validation, database/Redis,
message bus, task queue, omnichannel adapters, memory layers, and background
workers in deterministic order.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from app import __version__
from app.bootstrap.background import (
    BootstrapHandles,
    auto_resume_interrupted_tasks,
    checkpoint_running_tasks_on_shutdown,
    cleanup_orphaned_tasks,
    elect_worker_leader,
    start_background_services,
    stop_background_services,
)
from app.bootstrap.channels import setup_channels
from app.bootstrap.security import (
    configure_ssrf_guard_from_settings,
    run_startup_security_audit,
    validate_startup_security,
)
from app.channels.manager import get_channel_manager
from app.config import get_settings
from app.core.dependencies import close_db_engine, close_redis, get_redis, init_db_engine
from app.core.logging import setup_logging

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI application lifecycle manager."""
    settings = get_settings()
    setup_logging(debug=settings.app_debug)
    validate_startup_security(settings)

    logger.info(
        "starting_nexus",
        app_name=settings.app_name,
        version=__version__,
        env=settings.app_env,
    )

    handles = BootstrapHandles()

    # 1. Database + orphaned task cleanup
    await init_db_engine()
    logger.info("database_connected")
    await cleanup_orphaned_tasks(settings)

    # 2. Redis + Message Bus + Cross-process cancel subscriber
    redis = await get_redis()
    logger.info("redis_connected")

    from app.communication.message_bus import get_message_bus

    bus = await get_message_bus()
    await bus.start_listening()
    logger.info("message_bus_listening_started")

    try:
        from app.core.cancel_subscriber import register_cancel_subscriber

        await register_cancel_subscriber(bus)
    except Exception as exc:
        logger.warning("cancel_subscriber_failed", error=str(exc))

    # 3. Bounded orchestrator task queue
    from app.core.task_queue import get_orchestrator_queue

    queue_concurrent = settings.effective_queue_concurrent
    queue_size = settings.effective_queue_size
    handles.queue = get_orchestrator_queue(
        max_concurrent=queue_concurrent,
        max_queue_size=queue_size,
    )
    handles.queue.start_workers(num_workers=queue_concurrent)
    logger.info(
        "task_queue_started",
        max_concurrent=queue_concurrent,
        max_queue_size=queue_size,
        auto_scale=settings.auto_scale,
    )

    # Default agent seeding is executed pre-Uvicorn by entrypoint.sh / app.cli_seed
    logger.debug("default_agent_seeding_handled_by_entrypoint")

    # 4. Messaging channels
    await setup_channels(settings)

    # 5. Memory Layers (L0 -> L3)
    try:
        from app.core.dependencies import _session_factory as ml_session_factory
        from app.memory.layers.startup import setup_memory_layers
        from app.services.llm_client import get_core_llm

        if ml_session_factory:
            bridge = await setup_memory_layers(
                llm_client=get_core_llm(),
                session_factory=ml_session_factory,
            )
            if bridge:
                logger.info("memory_layers_initialized")
        else:
            logger.warning("memory_layers_skipped", reason="session_factory not ready")
    except Exception as exc:
        logger.warning("memory_layers_init_failed", error=str(exc))

    # 6. Hermes in-process status
    try:
        from app.hermes.config import get_hermes_settings

        hs = get_hermes_settings()
        if hs.enabled:
            logger.info("hermes_in_process_ready", hermes_path=hs.hermes_abs_path)
        else:
            logger.info("hermes_disabled_in_config")
    except Exception as exc:
        logger.warning("hermes_config_check_failed", error=str(exc))

    # 7. Real-time system metrics emitter
    from app.core.system_metrics import get_metrics_emitter

    handles.metrics_emitter = get_metrics_emitter()
    await handles.metrics_emitter.start(interval=10)
    logger.info("system_metrics_emitter_started")

    # 8. Leader election, auto-resume, background services & bridges
    handles.is_leader = await elect_worker_leader(redis)
    if handles.is_leader:
        await auto_resume_interrupted_tasks(settings)

    await start_background_services(settings, handles)

    # 9. Security guards & optional startup audit
    configure_ssrf_guard_from_settings(settings)
    await run_startup_security_audit(settings)

    yield

    # Graceful Shutdown
    await checkpoint_running_tasks_on_shutdown(settings)
    await stop_background_services(handles)
    await get_channel_manager().disconnect_all()
    await close_redis()
    await close_db_engine()
    logger.info("nexus_shutdown_complete")
