"""
Nexus Bootstrap - Background Services, Leader Election & Graceful Teardown.

Manages leader election across multi-worker Uvicorn processes, background loops
(embedding preload, cron scheduler, dreaming, watchdog, resource monitor,
stale-task & dead-WebSocket cleanup), external MCP & OpenClaw bridges, and
graceful checkpointing on shutdown.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Optional

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class BootstrapHandles:
    """Mutable handle bag for services started during lifespan."""

    is_leader: bool = False
    queue: Any = None
    metrics_emitter: Any = None
    cron_scheduler: Any = None
    resource_monitor: Any = None
    task_watchdog: Any = None
    dreaming_task: Optional[asyncio.Task] = None
    openclaw_bridge: Any = None
    openclaw_lifecycle: Any = None
    stale_cleanup_task: Optional[asyncio.Task] = None
    ws_cleanup_task: Optional[asyncio.Task] = None


async def cleanup_orphaned_tasks(settings: Any) -> None:
    """Mark tasks stuck in executing/planning from a prior crash as suspended or failed."""
    try:
        from sqlalchemy import update

        from app.core.dependencies import _session_factory
        from app.models.database import TaskModel

        if not _session_factory:
            return
        async with _session_factory() as db:
            if settings.enable_task_resume:
                result = await db.execute(
                    update(TaskModel)
                    .where(TaskModel.status.in_(["executing", "planning", "decomposing"]))
                    .values(status="suspended", error="Server restarted — awaiting resume")
                )
            else:
                result = await db.execute(
                    update(TaskModel)
                    .where(TaskModel.status.in_(["executing", "planning", "decomposing"]))
                    .values(status="failed", error="Server restarted while task was running")
                )
            if result.rowcount > 0:
                await db.commit()
                logger.info(
                    "orphaned_tasks_cleaned",
                    count=result.rowcount,
                    resume_enabled=settings.enable_task_resume,
                )
    except Exception as exc:
        logger.warning("orphaned_task_cleanup_failed", error=str(exc))


async def elect_worker_leader(redis: Any) -> bool:
    """Elect a single leader worker across multi-worker Uvicorn via Redis SET NX."""
    try:
        if redis:
            is_leader = bool(await redis.set("nexus:worker_leader", "1", ex=600, nx=True))
            if is_leader:
                logger.info("worker_leader_elected")
            else:
                logger.debug("worker_follower_mode")
            return is_leader
        return True  # No Redis -> single-worker assumption
    except Exception as exc:
        logger.warning("leader_election_failed", error=str(exc))
        return True


async def auto_resume_interrupted_tasks(settings: Any) -> None:
    """Resume interrupted tasks from their latest checkpoint (leader only)."""
    if not settings.enable_task_auto_resume:
        return
    try:
        from app.core.dependencies import _session_factory

        if not _session_factory:
            return
        from app.core.checkpoint_persistence import CheckpointPersistence
        from app.core.task_runner import get_task_runner

        checkpoint_svc = CheckpointPersistence(_session_factory)
        resumable = await checkpoint_svc.get_resumable_tasks()
        if not resumable:
            logger.debug("no_resumable_tasks_found")
            return

        logger.info(
            "auto_resuming_tasks",
            count=len(resumable),
            tasks=[
                {"task_id": t["task_id"][:8], "turn": t["turn_number"]}
                for t in resumable[:5]
            ],
        )
        runner = get_task_runner()
        for task_info in resumable[:3]:
            try:
                await runner.resume_task(
                    session_id=task_info.get("session_id", task_info["task_id"]),
                    user_id=task_info.get("user_id", "default_user"),
                    task_id=task_info["task_id"],
                    checkpoint={
                        "turn_number": task_info["turn_number"],
                        "state_json": task_info["state_json"],
                    },
                )
                logger.info(
                    "task_auto_resumed",
                    task_id=task_info["task_id"][:8],
                    from_turn=task_info["turn_number"],
                )
            except Exception as exc:
                logger.warning(
                    "task_auto_resume_failed",
                    task_id=task_info["task_id"][:8],
                    error=str(exc),
                )
    except Exception as exc:
        logger.warning("auto_resume_check_failed", error=str(exc))


async def connect_external_mcp_servers(settings: Any) -> None:
    """Auto-connect configured external MCP servers and bridge their tools."""
    try:
        from app.mcp.client import get_mcp_client_manager, parse_mcp_server_configs

        mcp_configs = parse_mcp_server_configs(settings.mcp_servers)
        if not mcp_configs:
            logger.info("mcp_servers_skipped", reason="MCP_SERVERS not configured")
            return
        mcp_manager = get_mcp_client_manager()
        mcp_results = await asyncio.wait_for(mcp_manager.connect_all(mcp_configs), timeout=20.0)
        from app.mcp.external_bridge import register_mcp_tools
        from app.mcp.tool_registry import registry as tool_registry

        bridged = register_mcp_tools(mcp_manager, tool_registry)
        logger.info(
            "mcp_servers_auto_connected",
            connected=sum(1 for ok in mcp_results.values() if ok),
            total=len(mcp_configs),
            tools_bridged=bridged,
        )
    except asyncio.TimeoutError:
        logger.warning("mcp_servers_connect_timeout", msg="continuing without external MCP tools")
    except Exception as exc:
        logger.warning("mcp_servers_connect_failed", error=str(exc))


async def start_background_services(settings: Any, handles: BootstrapHandles) -> None:
    """Start leader-only and per-worker background services and bridges."""
    # Pre-load embedding model in background (leader only to avoid multi-worker OOM)
    if handles.is_leader:
        async def _load_embedding_background() -> None:
            try:
                from app.xskill.embedding import init_embedding_model

                ok = await init_embedding_model()
                if ok:
                    logger.info("embedding_model_ready")
                else:
                    logger.warning("embedding_model_not_available", fallback="keyword_search")
            except Exception as exc:
                logger.warning("embedding_init_failed_background", error=str(exc))

        asyncio.create_task(_load_embedding_background())
        logger.info("embedding_model_loading_background")
    else:
        logger.info("embedding_model_skipped_follower_worker")

    # Cron scheduler (leader only)
    if handles.is_leader:
        try:
            from app.cron.scheduler import CronScheduler

            scheduler = CronScheduler()
            started = await scheduler.start()
            if started:
                logger.info("cron_scheduler_auto_started")
            else:
                await scheduler.start_background_loop(interval=60.0)
                logger.info("cron_scheduler_background_loop_started")
            handles.cron_scheduler = scheduler
        except Exception as exc:
            logger.warning("cron_scheduler_auto_start_failed", error=str(exc))

    # Bounty PR Monitor (leader only)
    if handles.is_leader:
        try:
            from app.cron.bounty_pr_monitor import get_bounty_pr_monitor

            await get_bounty_pr_monitor().start()
            logger.info("bounty_pr_monitor_started")
        except Exception as exc:
            logger.warning("bounty_pr_monitor_start_failed", error=str(exc))

    # AWS Credential Refresher (leader only)
    if handles.is_leader:
        try:
            from app.core.aws_refresher import get_aws_refresher, should_run_aws_refresh

            if should_run_aws_refresh(settings):
                get_aws_refresher().start()
                logger.info("aws_credential_refresher_started")
            else:
                logger.info(
                    "aws_credential_refresher_skipped",
                    enabled=settings.aws_token_refresh_enabled,
                    core_provider=settings.core_llm_provider,
                    agent_provider=settings.agent_llm_provider,
                )
        except Exception as exc:
            logger.warning("aws_credential_refresher_init_failed", error=str(exc))

    # Resource monitor (all workers)
    try:
        from app.core.resource_monitor import get_resource_monitor

        resource_monitor = get_resource_monitor()
        await resource_monitor.start()
        handles.resource_monitor = resource_monitor
        logger.info("resource_monitor_started")
    except Exception as exc:
        logger.warning("resource_monitor_start_failed", error=str(exc))

    # Task watchdog (leader only)
    if handles.is_leader:
        try:
            from app.core.task_watchdog import get_task_watchdog

            watchdog = get_task_watchdog()
            await watchdog.start()
            handles.task_watchdog = watchdog
            logger.info("task_watchdog_started")
        except Exception as exc:
            logger.warning("task_watchdog_start_failed", error=str(exc))

    # Dreaming memory consolidation cycle (leader only, every 6h)
    if handles.is_leader:
        try:
            from app.memory.dreaming import DreamingEngine

            async def _dreaming_periodic() -> None:
                while True:
                    await asyncio.sleep(6 * 3600)
                    try:
                        from app.core.dependencies import _session_factory

                        if _session_factory:
                            async with _session_factory() as dream_db:
                                engine = DreamingEngine(dream_db)
                                result = await engine.run_cycle()
                                logger.info("dreaming_cycle_completed", result=str(result)[:200])
                    except Exception as exc:
                        logger.warning("dreaming_cycle_failed", error=str(exc))

            handles.dreaming_task = asyncio.create_task(_dreaming_periodic())
            logger.info("dreaming_engine_periodic_scheduled", interval_hours=6)
        except Exception as exc:
            logger.warning("dreaming_engine_setup_failed", error=str(exc))

    # OpenClaw Gateway Bridge
    try:
        from app.openclaw.bridge import get_openclaw_bridge
        from app.openclaw.config import get_openclaw_config

        oc_config = get_openclaw_config()
        if oc_config.gateway_url and oc_config.gateway_token:
            bridge = get_openclaw_bridge()
            handles.openclaw_bridge = bridge
            try:
                await asyncio.wait_for(bridge.start(), timeout=10.0)
                logger.info(
                    "openclaw_bridge_started",
                    url=oc_config.gateway_url,
                    healthy=bridge.is_healthy,
                )
            except asyncio.TimeoutError:
                logger.warning(
                    "openclaw_bridge_start_timeout",
                    url=oc_config.gateway_url,
                    msg="Gateway unreachable, bridge will retry in background",
                )
        else:
            logger.info("openclaw_bridge_skipped", reason="no gateway_url or token configured")
    except Exception as exc:
        logger.warning("openclaw_bridge_start_failed", error=str(exc))

    # External MCP Servers
    await connect_external_mcp_servers(settings)

    # OpenClaw subprocess (leader only)
    if handles.is_leader:
        try:
            from app.openclaw.lifecycle import get_openclaw_lifecycle

            lifecycle = get_openclaw_lifecycle()
            if lifecycle._config.subprocess_enabled:
                if await lifecycle.start():
                    handles.openclaw_lifecycle = lifecycle
                    logger.info("openclaw_subprocess_started")
        except Exception as exc:
            logger.warning("openclaw_subprocess_failed", error=str(exc))

    # Approval notifications via OpenClaw
    try:
        from app.core.approval import get_approval_manager

        async def _notify_approval_via_openclaw(request: Any) -> None:
            if handles.openclaw_bridge and handles.openclaw_bridge.is_healthy:
                await handles.openclaw_bridge.send_chat(
                    session_id=request.session_id,
                    messages=[{"role": "assistant", "content": request.format_for_channel()}],
                )

        get_approval_manager().register_notify_callback(_notify_approval_via_openclaw)
        logger.debug("approval_notifications_wired_to_openclaw")
    except Exception as exc:
        logger.warning("approval_notify_wire_failed", error=str(exc))

    # Plugin auto-discovery
    try:
        from app.plugins.registry import get_plugin_registry

        loaded_plugin_ids = await get_plugin_registry().load_all()
        logger.info("plugins_discovered", count=len(loaded_plugin_ids))
    except Exception as exc:
        logger.warning("plugin_discovery_failed", error=str(exc))

    # Periodic stale-task cleanup (every 2 minutes)
    try:
        from app.core.task_runner import get_task_runner

        async def _periodic_stale_task_cleanup() -> None:
            while True:
                await asyncio.sleep(120)
                try:
                    await get_task_runner().cleanup_stale_tasks(max_idle_seconds=600)
                except Exception as exc:
                    logger.debug("stale_task_cleanup_error", error=str(exc))

        handles.stale_cleanup_task = asyncio.create_task(_periodic_stale_task_cleanup())
        logger.info("stale_task_cleanup_started", interval_s=120, max_idle_s=600)
    except Exception as exc:
        logger.warning("stale_task_cleanup_setup_failed", error=str(exc))

    # Periodic dead WebSocket connection pruning (every 60 seconds)
    try:
        from app.api.ws import manager as ws_manager

        async def _periodic_ws_cleanup() -> None:
            while True:
                await asyncio.sleep(60)
                try:
                    removed = await ws_manager.cleanup_dead_connections()
                    if removed:
                        logger.debug("ws_periodic_cleanup", removed=removed)
                except Exception as exc:
                    logger.debug("ws_cleanup_error", error=str(exc))

        handles.ws_cleanup_task = asyncio.create_task(_periodic_ws_cleanup())
        logger.info("ws_periodic_cleanup_started", interval_s=60)
    except Exception as exc:
        logger.warning("ws_cleanup_setup_failed", error=str(exc))


async def checkpoint_running_tasks_on_shutdown(settings: Any) -> None:
    """Persist best-effort checkpoints for in-flight tasks before shutdown."""
    if not settings.enable_task_resume:
        return
    try:
        from app.core.dependencies import _session_factory
        from app.core.task_runner import get_task_runner

        if not _session_factory:
            return
        from app.core.checkpoint_persistence import CheckpointPersistence
        from app.orchestration.models import ExecutionState

        ckpt_svc = CheckpointPersistence(_session_factory)
        running = getattr(get_task_runner(), "_running_tasks", {})
        ckpt_count = 0

        for session_id, rtask in list(running.items()):
            if rtask.status != "running":
                continue
            try:
                ckpt_state = ExecutionState(
                    task_id=rtask.task_id,
                    user_message=rtask.message,
                    status="executing",
                )
                saved = await ckpt_svc.save_checkpoint(
                    task_id=rtask.task_id,
                    turn_number=0,
                    state=ckpt_state,
                    reason="graceful_shutdown",
                )
                if saved:
                    await ckpt_svc.mark_task_suspended(rtask.task_id)
                    ckpt_count += 1
                else:
                    logger.warning(
                        "shutdown_checkpoint_not_persisted",
                        task_id=rtask.task_id[:8],
                        session_id=session_id[:8],
                    )
            except Exception as exc:
                logger.debug(
                    "shutdown_checkpoint_failed",
                    task_id=rtask.task_id[:8],
                    error=str(exc),
                )
        if ckpt_count > 0:
            logger.info("shutdown_checkpoints_saved", count=ckpt_count)
    except Exception as exc:
        logger.warning("graceful_shutdown_checkpoint_failed", error=str(exc))


async def _cancel_task(task: Optional[asyncio.Task]) -> None:
    if task and not task.done():
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):
            pass


async def stop_background_services(handles: BootstrapHandles) -> None:
    """Drain pending persists and shut down all background tasks cleanly."""
    try:
        from app.core.task_runner import get_task_runner

        await get_task_runner().drain_pending_persists(timeout=5.0)
    except Exception as exc:
        logger.warning("drain_pending_persists_failed", error=str(exc))

    await _cancel_task(handles.stale_cleanup_task)
    await _cancel_task(handles.ws_cleanup_task)
    await _cancel_task(handles.dreaming_task)

    try:
        from app.core.aws_refresher import get_aws_refresher

        get_aws_refresher().stop()
    except Exception:
        pass

    try:
        from app.cron.bounty_pr_monitor import get_bounty_pr_monitor

        await get_bounty_pr_monitor().stop()
    except Exception:
        pass

    if handles.cron_scheduler:
        try:
            await handles.cron_scheduler.stop()
        except Exception:
            pass

    if handles.openclaw_bridge:
        await handles.openclaw_bridge.stop()
    if handles.openclaw_lifecycle:
        await handles.openclaw_lifecycle.stop()

    try:
        from app.mcp.client import get_mcp_client_manager

        await get_mcp_client_manager().disconnect_all()
    except Exception as exc:
        logger.warning("mcp_servers_disconnect_failed", error=str(exc))

    if handles.metrics_emitter:
        await handles.metrics_emitter.stop()

    if handles.resource_monitor:
        try:
            await handles.resource_monitor.stop()
        except Exception:
            pass

    if handles.task_watchdog:
        try:
            await handles.task_watchdog.stop()
        except Exception:
            pass

    if handles.queue:
        await handles.queue.stop_workers()
