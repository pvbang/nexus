"""
Nexus Bootstrap - Omnichannel Registration & Routing Setup.

Registers configured messaging adapters (Telegram, Discord, Slack, WhatsApp,
Email, SMS, Signal, Matrix, Webhook), connects them with a startup timeout,
and wires inbound messages to ``CoreOrchestrator``.
"""

from __future__ import annotations

import asyncio
from typing import Any, Optional

import structlog

from app.channels.manager import get_channel_manager

logger = structlog.get_logger(__name__)


async def setup_channels(settings: Any) -> None:
    """Register and connect all configured messaging channels."""
    channel_mgr = get_channel_manager()

    # Telegram — background getUpdates polling is gated by TELEGRAM_POLLING_ENABLED
    if settings.telegram_bot_token:
        from app.channels.telegram import TelegramChannel

        channel_mgr.register(
            TelegramChannel(enable_polling=settings.telegram_polling_enabled)
        )
        logger.info(
            "channel_registered",
            type="telegram",
            polling=settings.telegram_polling_enabled,
        )

    # Discord
    if settings.discord_bot_token:
        from app.channels.discord import DiscordChannel

        guild_ids = (
            [int(gid.strip()) for gid in settings.discord_guild_ids.split(",") if gid.strip()]
            if settings.discord_guild_ids
            else []
        )
        channel_mgr.register(
            DiscordChannel(
                bot_token=settings.discord_bot_token,
                guild_ids=guild_ids,
                command_prefix=settings.discord_command_prefix,
            )
        )
        logger.info("channel_registered", type="discord")

    # Slack
    if settings.slack_bot_token:
        from app.channels.slack import SlackChannel

        channel_mgr.register(
            SlackChannel(
                bot_token=settings.slack_bot_token,
                app_token=settings.slack_app_token,
                signing_secret=settings.slack_signing_secret or "",
            )
        )
        logger.info("channel_registered", type="slack")

    # WhatsApp
    if settings.whatsapp_enabled and (settings.whatsapp_api_url or settings.whatsapp_api_token):
        try:
            from app.channels.whatsapp import WhatsAppChannel

            channel_mgr.register(
                WhatsAppChannel(
                    bridge_url=settings.whatsapp_api_url or "http://localhost:3001",
                    phone_number_id=settings.whatsapp_phone_number_id,
                    access_token=settings.whatsapp_api_token,
                    mode=settings.whatsapp_mode,
                )
            )
            logger.info("channel_registered", type="whatsapp")
        except Exception as exc:
            logger.warning("channel_registration_failed", type="whatsapp", error=str(exc))

    # Email — gated by explicit email_channel_enabled flag
    if settings.email_channel_enabled and (settings.email_smtp_host or settings.email_imap_host):
        try:
            from app.channels.email import EmailChannel

            channel_mgr.register(
                EmailChannel(
                    imap_host=settings.email_imap_host,
                    imap_port=settings.email_imap_port,
                    imap_user=settings.email_username,
                    imap_password=settings.email_password,
                    smtp_host=settings.email_smtp_host,
                    smtp_port=settings.email_smtp_port,
                    smtp_user=settings.email_username,
                    smtp_password=settings.email_password,
                    from_address=settings.email_from_address or settings.email_username,
                )
            )
            logger.info("channel_registered", type="email")
        except Exception as exc:
            logger.warning("channel_registration_failed", type="email", error=str(exc))

    # SMS (Twilio)
    if settings.sms_account_sid and settings.sms_auth_token:
        try:
            from app.channels.sms import SMSChannel

            channel_mgr.register(
                SMSChannel(
                    account_sid=settings.sms_account_sid,
                    auth_token=settings.sms_auth_token,
                    phone_number=settings.sms_phone_number,
                )
            )
            logger.info("channel_registered", type="sms")
        except Exception as exc:
            logger.warning("channel_registration_failed", type="sms", error=str(exc))

    # Signal
    if settings.signal_api_url:
        try:
            from app.channels.signal_adapter import SignalChannel

            channel_mgr.register(
                SignalChannel(
                    api_url=settings.signal_api_url,
                    phone_number=settings.signal_phone_number,
                )
            )
            logger.info("channel_registered", type="signal")
        except Exception as exc:
            logger.warning("channel_registration_failed", type="signal", error=str(exc))

    # Matrix
    if settings.matrix_homeserver and settings.matrix_access_token:
        try:
            from app.channels.matrix import MatrixChannel

            channel_mgr.register(
                MatrixChannel(
                    homeserver=settings.matrix_homeserver,
                    user_id=settings.matrix_user_id,
                    access_token=settings.matrix_access_token,
                )
            )
            logger.info("channel_registered", type="matrix")
        except Exception as exc:
            logger.warning("channel_registration_failed", type="matrix", error=str(exc))

    # Webhook
    if settings.webhook_secret:
        try:
            from app.channels.webhook import WebhookChannel

            channel_mgr.register(WebhookChannel(secret=settings.webhook_secret))
            logger.info("channel_registered", type="webhook")
        except Exception as exc:
            logger.warning("channel_registration_failed", type="webhook", error=str(exc))

    # Connect all registered channels with startup timeout
    if channel_mgr.list_channels():
        try:
            connected = await asyncio.wait_for(channel_mgr.connect_all(), timeout=15.0)
            logger.info("channels_connected", channels=connected)
        except asyncio.TimeoutError:
            logger.warning(
                "channels_connect_timeout",
                msg="Some channels timed out during connect, will retry later",
            )

    # Wire MessageRouter -> CoreOrchestrator
    try:
        from app.channels.base import InboundMessage
        from app.channels.routing import get_message_router

        router = get_message_router()

        async def _channel_message_handler(inbound: InboundMessage) -> Optional[str]:
            """Bridge inbound channel messages to CoreOrchestrator."""
            from app.core.dependencies import _session_factory
            from app.services.orchestrator import CoreOrchestrator

            if _session_factory is None:
                logger.error("channel_handler_no_db", msg="DB not initialized")
                return "Database not ready."

            try:
                async with _session_factory() as db:
                    orchestrator = CoreOrchestrator(db)
                    result = await orchestrator.process_user_request(
                        message=inbound.content,
                        user_id=inbound.sender_id or "channel_user",
                        conversation_id=(
                            inbound.metadata.get("session_id") if inbound.metadata else None
                        ),
                    )
                    if db.is_active:
                        await db.commit()
                    if isinstance(result, dict):
                        return result.get("message", str(result))
                    return str(result) if result else None
            except Exception as exc:
                logger.error("channel_handler_error", error=str(exc))
                return f"Error processing message: {str(exc)[:200]}"

        router.set_handler(_channel_message_handler)
        logger.info("message_router_handler_set")
    except Exception as exc:
        logger.warning("message_router_setup_failed", error=str(exc))
