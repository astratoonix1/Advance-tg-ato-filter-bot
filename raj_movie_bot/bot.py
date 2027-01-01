# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Main entrypoint for Advance Auto-Filter Bot.

Boots remote integrity verification, MongoDB (Motor), Redis cache (with memory fallback),
TMDB HTTPX client, APScheduler jobs (including 6-hour remote integrity check),
scoped user/admin/owner bot commands, health server, and Aiogram 3 Dispatcher.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
import logging
import signal
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllGroupChats,
    BotCommandScopeChat,
    BotCommandScopeDefault,
    ErrorEvent,
)

from branding import DEVELOPER_USERNAME
from config import Settings, load_settings
from core.remote_guard import (
    is_bot_blocked,
    load_verified_remote_config,
    send_startup_ping,
)
from database.backup import BackupManager
from database.connection import DatabaseManager
from database.indexes import ensure_indexes
from database.migrations import run_migrations
from database.repositories import DatabaseRepositories
from handlers import build_root_router
from indexing.worker import IndexingWorker
from keyboards.styles import apply_button_style_mode, set_button_style_mode
from localization.manager import LocalizationManager
from middlewares.anti_link import AntiLinkMiddleware
from middlewares.auth import AuthContextMiddleware
from middlewares.chat_mode import ChatModeMiddleware
from middlewares.command_reaction import CommandReactionMiddleware
from middlewares.error_handler import ErrorLoggingMiddleware
from middlewares.force_sub import ForceSubscribeMiddleware
from middlewares.i18n import I18nMiddleware
from middlewares.throttle import ThrottleMiddleware
from payments.workflow import PaymentWorkflow
from services.ai_messages import GeminiMessageService, configure_ai_message_service
from services.ai_support import GeminiSupportService
from services.auto_delete import AUDIO_AUTO_DELETE_SECONDS, schedule_ephemeral_delete
from services.broadcaster import BroadcasterService
from services.cache import CacheService
from services.force_sub import ForceSubscribeService
from services.premium import PremiumService
from services.scheduler import BotScheduler
from services.stats import StatsService
from services.stream_sidecar import StreamSidecar
from tmdb.client import TMDBClient
from utils.content_protect import apply_protect_content, set_protect_content_enabled
from utils.health import HealthServer
from utils.log_channel import LogChannelService
from utils.logging_setup import configure_logging
from utils.time_utils import utc_now

logger = logging.getLogger("raj_movie_bot")


def build_user_commands() -> list[BotCommand]:
    return [
        BotCommand(command="start", description="⚡ Open main menu"),
        BotCommand(command="help", description="❓ Help, rules & command guide"),
        BotCommand(command="about", description="ℹ️ Bot & operator info"),
        BotCommand(command="developer", description="👨‍💻 Creator profile & license"),
        BotCommand(command="search", description="🔍 Search indexed files"),
        BotCommand(command="top", description="🔥 Top searches hub"),
        BotCommand(command="trending", description="📈 Trending releases"),
        BotCommand(command="latest", description="🆕 Latest additions"),
        BotCommand(command="tmdb", description="🎬 Title details & ratings"),
        BotCommand(command="account", description="👤 Profile & daily quota"),
        BotCommand(command="history", description="🕒 Recent search history"),
        BotCommand(command="language", description="🌐 Change bot language"),
        BotCommand(command="settings", description="⚙️ Personal preferences"),
        BotCommand(command="plans", description="💎 Premium plans & status"),
        BotCommand(command="freecredits", description="🎁 Free credits hub"),
        BotCommand(command="invite", description="🤝 Invite & earn searches"),
        BotCommand(command="claim", description="🎯 Daily check-in streak"),
        BotCommand(command="redeem", description="🎟 Redeem promo code"),
    ]


def build_admin_commands(*, is_owner: bool = False) -> list[BotCommand]:
    cmds = build_user_commands() + [
        BotCommand(command="admin", description="🛠 Open Admin Panel"),
        BotCommand(command="stats", description="📊 Live bot & DB stats"),
        BotCommand(command="index", description="📥 Index channel range"),
        BotCommand(command="reindex", description="🔄 Reindex DB channel"),
        BotCommand(command="exportfiles", description="📦 Export files (.json)"),
        BotCommand(command="deleteall", description="🗑 Delete all saved files"),
        BotCommand(command="userinfo", description="🪪 Inspect user details"),
        BotCommand(command="block", description="🚫 Block a user"),
        BotCommand(command="unblock", description="✅ Unblock a user"),
        BotCommand(command="deleteuser", description="⚠️ Delete user & data"),
        BotCommand(command="channels", description="📢 Manage DB channels"),
        BotCommand(command="broadcast", description="📣 Broadcast announcement"),
        BotCommand(command="genpromo", description="🎟 Generate promo code"),
        BotCommand(command="logs", description="🧾 Inspect recent logs"),
    ]
    if is_owner:
        cmds.extend(
            [
                BotCommand(command="addadmin", description="🛡 Add admin (Owner)"),
                BotCommand(command="removeadmin", description="♻️ Remove admin (Owner)"),
                BotCommand(command="backup", description="💾 Backup database (Owner)"),
                BotCommand(command="restore", description="📂 Restore database (Owner)"),
                BotCommand(command="resetdb", description="🧨 Full DB reset (Owner)"),
            ]
        )
    return cmds


async def register_bot_commands(bot: Bot, settings: Settings, repos: DatabaseRepositories) -> None:
    """Register strictly scoped command menus for users, groups, admins, and owner."""
    user_cmds = build_user_commands()
    await bot.set_my_commands(user_cmds, scope=BotCommandScopeDefault())
    await bot.set_my_commands(user_cmds, scope=BotCommandScopeAllGroupChats())

    db_admins = await repos.list_admins()
    admin_ids = set(settings.all_admin_ids)
    for row in db_admins:
        if row.get("user_id"):
            admin_ids.add(int(row["user_id"]))

    for admin_id in sorted(admin_ids):
        if admin_id <= 0:
            continue
        is_owner = admin_id == settings.owner_id
        try:
            await bot.set_my_commands(
                build_admin_commands(is_owner=is_owner),
                scope=BotCommandScopeChat(chat_id=admin_id),
            )
        except TelegramBadRequest as exc:
            logger.warning("Skipping command scope for admin %s (chat unreachable): %s", admin_id, exc)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def main() -> None:
    started_at = utc_now()
    settings = load_settings(validate=True)
    configure_logging(settings.log_level)

    logger.info(
        "Starting %s v%s (%s) — Original Creator: %s",
        settings.bot_name,
        settings.bot_version,
        settings.environment,
        DEVELOPER_USERNAME,
    )
    logger.info("Config summary: %s", settings.redacted_summary())

    # 0. Verify attribution markers + 10-part remote creator config (fail-closed)
    remote_cfg = await load_verified_remote_config(exit_on_failure=True)

    # 1. Database initialization, indexes & versioned migrations
    db_manager = DatabaseManager(settings)
    db = await db_manager.connect()
    await ensure_indexes(db)
    await run_migrations(db, settings)
    repos = DatabaseRepositories(db)
    backup_manager = BackupManager(db, backup_dir=settings.backup_dir)

    if settings.free_daily_search_limit > 3:
        logger.warning(
            "FREE_DAILY_SEARCH_LIMIT env var is set to %s (above recommended limit of 3).",
            settings.free_daily_search_limit,
        )
    _rt_flags = await repos.get_setting("runtime_flags", {}) or {}
    set_button_style_mode(_rt_flags.get("button_style_mode", "colorful"))
    _protect_on = set_protect_content_enabled(_rt_flags.get("protect_content", False))
    _effective_free_limit = int(_rt_flags.get("free_daily_search_limit", settings.free_daily_search_limit or 3) or 3)
    if _effective_free_limit > 3:
        logger.warning(
            "Effective MongoDB runtime_flags.free_daily_search_limit is %s (> 3)! "
            "Run /setlimit free 3 or re-check Migration 005.",
            _effective_free_limit,
        )
    _fsub_manual_off = bool(_rt_flags.get("force_sub_manual_off", False))
    _fsub_db_enabled = bool(_rt_flags.get("force_sub_enabled", False))
    if settings.default_force_sub_channels and not _fsub_manual_off and not _fsub_db_enabled:
        await repos.update_setting_field("runtime_flags", "force_sub_enabled", True)
        _fsub_db_enabled = True
        logger.info(
            "[FSUB_TRACE] startup auto-synced runtime_flags.force_sub_enabled=True from FORCE_SUB_CHANNELS=%s",
            settings.default_force_sub_channels,
        )
    _fsub_effective = (not _fsub_manual_off) and (_fsub_db_enabled or bool(settings.default_force_sub_channels))
    logger.info(
        "[FSUB_TRACE] startup free_limit=%s protect_content=%s fsub_db_enabled=%s "
        "fsub_manual_off=%s fsub_env_channels=%s fsub_effective=%s "
        "(NOTE: Owner/Admin bypass enabled — test with a non-admin user).",
        _effective_free_limit,
        _protect_on,
        _fsub_db_enabled,
        _fsub_manual_off,
        settings.default_force_sub_channels,
        _fsub_effective,
    )

    # 2. Cache (Redis with bounded memory fallback)
    cache = CacheService(redis_url=settings.redis_url, prefix=settings.redis_key_prefix)
    await cache.connect()

    # 3. Localization manager with admin DB overrides
    i18n = LocalizationManager(default_language=settings.default_language)
    overrides = await repos.get_setting("translation_overrides", {})
    i18n.load_overrides(overrides)

    # 4. External API & domain services
    tmdb = TMDBClient(settings, cache)
    await tmdb.start()
    force_sub = ForceSubscribeService(repos, cache, settings=settings)
    premium = PremiumService(repos, settings, cache=cache)
    payment_workflow = PaymentWorkflow(repos, cache=cache, settings=settings)
    indexer = IndexingWorker(repos, tmdb)
    broadcaster = BroadcasterService(repos, delay_seconds=settings.broadcast_delay_seconds)
    log_channel = LogChannelService(settings.log_channel_id)
    ai_messages = GeminiMessageService(
        api_key=settings.gemini_api_key or (settings.gemini_api_keys[0] if settings.gemini_api_keys else ""),
        model=settings.gemini_model,
        timeout_seconds=settings.gemini_timeout_seconds,
    )
    configure_ai_message_service(ai_messages)
    ai_support = GeminiSupportService(
        api_keys=settings.gemini_api_keys,
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        timeout_seconds=max(settings.gemini_timeout_seconds, 6.0),
    )
    stats_service = StatsService(
        repos=repos,
        db_manager=db_manager,
        cache=cache,
        started_at=started_at,
    )

    # 5. Bot & Dispatcher
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
            link_preview_is_disabled=True,
        ),
    )

    async def _outgoing_policy_session_mw(make_request, current_bot, method):
        rm = getattr(method, "reply_markup", None)
        if rm is not None:
            adjusted = apply_button_style_mode(rm)
            if adjusted is not rm:
                if hasattr(method, "model_copy"):
                    method = method.model_copy(update={"reply_markup": adjusted})
                else:
                    setattr(method, "reply_markup", adjusted)
        method = apply_protect_content(method)
        result = await make_request(current_bot, method)
        if type(method).__name__ in ("SendAudio", "SendVoice"):
            res_chat = getattr(result, "chat", None)
            res_chat_id = int(getattr(res_chat, "id", 0) or 0)
            res_msg_id = int(getattr(result, "message_id", 0) or 0)
            if res_chat_id != 0 and res_msg_id > 0:
                schedule_ephemeral_delete(
                    current_bot,
                    res_chat_id,
                    res_msg_id,
                    delay_seconds=AUDIO_AUTO_DELETE_SECONDS,
                )
        return result

    if hasattr(getattr(bot, "session", None), "middleware"):
        bot.session.middleware(_outgoing_policy_session_mw)

    dp = Dispatcher(storage=MemoryStorage())

    dp.workflow_data.update(
        {
            "settings": settings,
            "db_manager": db_manager,
            "repos": repos,
            "backup_manager": backup_manager,
            "cache": cache,
            "i18n": i18n,
            "tmdb": tmdb,
            "force_sub": force_sub,
            "premium": premium,
            "payment_workflow": payment_workflow,
            "indexer": indexer,
            "broadcaster": broadcaster,
            "log_channel": log_channel,
            "ai_messages": ai_messages,
            "ai_support": ai_support,
            "stats_service": stats_service,
            "started_at": started_at,
        }
    )

    error_mw = ErrorLoggingMiddleware(repos, i18n)
    auth_mw = AuthContextMiddleware(repos, settings, i18n, cache=cache, log_channel=log_channel)
    anti_link_mw = AntiLinkMiddleware(settings, log_channel, is_edited=False)
    anti_link_edited_mw = AntiLinkMiddleware(settings, log_channel, is_edited=True)
    cmd_reaction_mw = CommandReactionMiddleware()
    chat_mode_mw = ChatModeMiddleware(repos, settings, cache=cache)
    i18n_mw = I18nMiddleware(i18n)
    throttle_mw = ThrottleMiddleware(cache, settings, i18n)
    fsub_mw = ForceSubscribeMiddleware(force_sub, i18n)

    dp.message.outer_middleware(error_mw)
    dp.message.outer_middleware(anti_link_mw)
    dp.message.outer_middleware(cmd_reaction_mw)
    dp.message.outer_middleware(auth_mw)
    dp.message.outer_middleware(chat_mode_mw)
    dp.message.outer_middleware(i18n_mw)
    dp.message.outer_middleware(throttle_mw)
    dp.message.outer_middleware(fsub_mw)

    dp.edited_message.outer_middleware(error_mw)
    dp.edited_message.outer_middleware(anti_link_edited_mw)
    dp.edited_message.outer_middleware(auth_mw)

    async def _cancel_font_animation_middleware(handler, event, data):
        msg = getattr(event, "message", None)
        if msg is not None:
            chat_obj = getattr(msg, "chat", None)
            chat_id = getattr(chat_obj, "id", None)
            msg_id = getattr(msg, "message_id", None)
            if (
                isinstance(chat_id, int)
                and not isinstance(chat_id, bool)
                and isinstance(msg_id, int)
                and not isinstance(msg_id, bool)
            ):
                from services.auto_delete import (
                    SEARCH_IDLE_RESET_SECONDS,
                    START_IDLE_RESET_SECONDS,
                    reset_if_sliding_active,
                )
                from utils.fonts import cancel_font_animation

                cancel_font_animation(chat_id, msg_id)
                chat_type = str(getattr(chat_obj, "type", "") or "").lower()
                cb_data = str(getattr(event, "data", None) or "")
                if cb_data != "msg:close":
                    delay = (
                        SEARCH_IDLE_RESET_SECONDS
                        if chat_type in ("group", "supergroup")
                        else START_IDLE_RESET_SECONDS
                    )
                    reset_if_sliding_active(
                        event,
                        delay_seconds=delay,
                        bot=data.get("bot") or getattr(event, "bot", None),
                    )
        return await handler(event, data)

    dp.callback_query.outer_middleware(_cancel_font_animation_middleware)
    dp.callback_query.outer_middleware(error_mw)
    dp.callback_query.outer_middleware(auth_mw)
    dp.callback_query.outer_middleware(chat_mode_mw)
    dp.callback_query.outer_middleware(i18n_mw)
    dp.callback_query.outer_middleware(throttle_mw)
    dp.callback_query.outer_middleware(fsub_mw)

    async def _global_error_handler(event: ErrorEvent) -> bool:
        """Catch any unhandled Dispatcher error silently without leaking internals to users."""
        logger.exception("Global dispatcher error: %s", event.exception)
        try:
            await repos.log_activity(
                "dispatcher_error",
                f"{type(event.exception).__name__}: {str(event.exception)[:300]}",
                level="ERROR",
            )
        except Exception:
            pass
        fallback = i18n.translate("en", "error_generic")
        update = getattr(event, "update", None)
        try:
            if update is not None and getattr(update, "callback_query", None) is not None:
                await update.callback_query.answer(fallback, show_alert=True)
            elif update is not None and getattr(update, "message", None) is not None:
                await update.message.answer(fallback)
        except Exception:
            pass
        return True

    dp.errors.register(_global_error_handler)
    dp.include_router(build_root_router())

    stop_event = asyncio.Event()

    async def _on_integrity_failure(reason: str) -> None:
        logger.critical("Stopping bot due to remote integrity failure: %s", reason)
        if log_channel.enabled:
            await log_channel.log_event(bot, "🚨 Remote Integrity Failure", reason=reason[:200])
        stop_event.set()

    # 6. Background scheduler, optional embedded Go MTProto sidecar & HTTP server
    stream_sidecar = StreamSidecar(settings)
    active_stream_url, active_stream_secret, stream_proxy_target = await stream_sidecar.start()
    settings = replace(
        settings,
        stream_base_url=active_stream_url if (active_stream_url and active_stream_secret) else "",
        stream_secret=active_stream_secret if (active_stream_url and active_stream_secret) else "",
    )
    dp.workflow_data["settings"] = settings
    dp.workflow_data["stream_status_reason"] = stream_sidecar.inactive_reason
    logger.info(
        "Stream server status: mode=%s active=%s proxy=%s reason=%s",
        stream_sidecar.mode,
        bool(active_stream_url and active_stream_secret),
        bool(stream_proxy_target),
        stream_sidecar.inactive_reason or "ok",
    )

    scheduler = BotScheduler(
        bot=bot,
        db_manager=db_manager,
        repos=repos,
        cache=cache,
        timezone=settings.scheduler_timezone,
        on_integrity_failure=_on_integrity_failure,
    )
    scheduler.start()

    async def readiness_probe() -> dict[str, object]:
        db_h = await db_manager.health_check()
        cache_h = await cache.health_check()
        return {
            "database_ok": bool(db_h.get("ok")),
            "database_latency_ms": db_h.get("latency_ms"),
            "cache_backend": cache_h.get("backend"),
            "tmdb_configured": tmdb.is_configured,
            "stream_server_active": bool(active_stream_url and active_stream_secret),
            "stream_mode": stream_sidecar.mode,
            "stream_proxy_enabled": bool(stream_proxy_target),
            "stream_status_reason": stream_sidecar.inactive_reason or "ok",
        }

    health_server = HealthServer(
        host=settings.health_bind_host,
        port=settings.port,
        bot_name=settings.bot_name,
        bot_version=settings.bot_version,
        started_at=started_at,
        readiness_probe=readiness_probe,
        stream_proxy_url=stream_proxy_target,
        stream_status_reason=stream_sidecar.inactive_reason,
    )
    await health_server.start()

    def _signal_handler(*_args: object) -> None:
        logger.info("Shutdown signal received; initiating graceful stop...")
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _signal_handler)
        except NotImplementedError:
            pass

    try:
        me = await bot.get_me()
        blocked, block_reason = is_bot_blocked(
            bot_id=me.id,
            bot_username=me.username,
            cfg=remote_cfg,
        )
        if blocked:
            logger.critical(
                "Remote kill-switch activated — refusing to start polling: %s",
                block_reason,
            )
            return

        scheduler.set_bot_identity(bot_id=me.id, bot_username=me.username or "")
        await bot.delete_webhook(drop_pending_updates=True)
        await register_bot_commands(bot, settings, repos)
        logger.info("Bot authenticated as @%s (id=%s)", me.username, me.id)
        await scheduler.run_startup_auto_delete_sweep()
        await send_startup_ping(
            bot_username=me.username or "",
            bot_id=me.id,
            owner_id=settings.owner_id,
            cfg=remote_cfg,
        )
        if log_channel.enabled:
            await log_channel.log_event(
                bot,
                "🚀 Bot Started",
                bot_username=f"@{me.username}",
                version=settings.bot_version,
                env=settings.environment,
            )

        polling_task = asyncio.create_task(
            dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
        )
        wait_stop_task = asyncio.create_task(stop_event.wait())
        done, pending = await asyncio.wait(
            {polling_task, wait_stop_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        if polling_task in done:
            polling_task.result()
    finally:
        logger.info("Cleaning up resources...")
        scheduler.stop()
        await health_server.stop()
        await stream_sidecar.stop()
        await tmdb.close()
        await cache.close()
        await db_manager.close()
        await bot.session.close()
        logger.info("Shutdown complete.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
