"""Main entrypoint for Raj Movie Bot — Ultimate Pro Max Edition.

Boots MongoDB (Motor), Redis cache (with memory fallback), TMDB HTTPX client,
APScheduler jobs, lightweight aiohttp health server, Aiogram 3 Dispatcher,
and registers graceful shutdown hooks.
"""

from __future__ import annotations

import asyncio
import logging
import signal
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeDefault

from config import load_settings
from database.backup import BackupManager
from database.connection import DatabaseManager
from database.indexes import ensure_indexes
from database.migrations import run_migrations
from database.repositories import DatabaseRepositories
from handlers import build_root_router
from indexing.worker import IndexingWorker
from localization.manager import LocalizationManager
from middlewares.auth import AuthContextMiddleware
from middlewares.error_handler import ErrorLoggingMiddleware
from middlewares.force_sub import ForceSubscribeMiddleware
from middlewares.i18n import I18nMiddleware
from middlewares.throttle import ThrottleMiddleware
from payments.workflow import PaymentWorkflow
from services.broadcaster import BroadcasterService
from services.cache import CacheService
from services.force_sub import ForceSubscribeService
from services.premium import PremiumService
from services.scheduler import BotScheduler
from services.stats import StatsService
from tmdb.client import TMDBClient
from utils.health import HealthServer
from utils.logging_setup import configure_logging
from utils.time_utils import utc_now

logger = logging.getLogger("raj_movie_bot")


async def register_bot_commands(bot: Bot) -> None:
    """Register clean Telegram command menu hints for users."""
    commands = [
        BotCommand(command="start", description="Open main menu & bot status"),
        BotCommand(command="search", description="Search indexed movies"),
        BotCommand(command="trending", description="Trending movies (TMDB)"),
        BotCommand(command="top", description="Top rated movies (TMDB)"),
        BotCommand(command="latest", description="Latest indexed files"),
        BotCommand(command="history", description="View search history"),
        BotCommand(command="account", description="View account & daily quota"),
        BotCommand(command="myplan", description="Premium plans & status"),
        BotCommand(command="language", description="Switch language (EN/HI/BN/AS)"),
        BotCommand(command="settings", description="User settings"),
        BotCommand(command="help", description="Help & search tips"),
        BotCommand(command="about", description="Bot & developer details"),
        BotCommand(command="developer", description="Developer profile & photo (@raj_dev_01)"),
    ]
    await bot.set_my_commands(commands, scope=BotCommandScopeDefault())


async def main() -> None:
    started_at = utc_now()
    settings = load_settings(validate=True)
    configure_logging(settings.log_level)

    logger.info(
        "Starting %s v%s (%s) — Creator: @raj_dev_01",
        settings.bot_name,
        settings.bot_version,
        settings.environment,
    )
    logger.info("Config summary: %s", settings.redacted_summary())

    # 1. Database initialization, indexes & versioned migrations
    db_manager = DatabaseManager(settings)
    db = await db_manager.connect()
    await ensure_indexes(db)
    await run_migrations(db, settings)
    repos = DatabaseRepositories(db)
    backup_manager = BackupManager(db, backup_dir=settings.backup_dir)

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
    force_sub = ForceSubscribeService(repos, cache)
    premium = PremiumService(repos, settings)
    payment_workflow = PaymentWorkflow(repos)
    indexer = IndexingWorker(repos, tmdb)
    broadcaster = BroadcasterService(repos, delay_seconds=settings.broadcast_delay_seconds)
    stats_service = StatsService(
        repos=repos,
        db_manager=db_manager,
        cache=cache,
        started_at=started_at,
    )

    # 5. Bot & Dispatcher
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # Shared dependency injection for handlers & filters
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
            "stats_service": stats_service,
            "started_at": started_at,
        }
    )

    # Register outer middlewares in deterministic order
    error_mw = ErrorLoggingMiddleware(repos, i18n)
    auth_mw = AuthContextMiddleware(repos, settings, i18n)
    i18n_mw = I18nMiddleware(i18n)
    throttle_mw = ThrottleMiddleware(cache, settings, i18n)
    fsub_mw = ForceSubscribeMiddleware(force_sub, i18n)

    for observer in (dp.message, dp.callback_query):
        observer.outer_middleware(error_mw)
        observer.outer_middleware(auth_mw)
        observer.outer_middleware(i18n_mw)
        observer.outer_middleware(throttle_mw)
        observer.outer_middleware(fsub_mw)

    dp.include_router(build_root_router())

    # 6. Background scheduler & HTTP health server
    scheduler = BotScheduler(
        bot=bot,
        db_manager=db_manager,
        repos=repos,
        cache=cache,
        timezone=settings.scheduler_timezone,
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
        }

    health_server = HealthServer(
        host=settings.health_bind_host,
        port=settings.port,
        bot_name=settings.bot_name,
        bot_version=settings.bot_version,
        started_at=started_at,
        readiness_probe=readiness_probe,
    )
    await health_server.start()

    stop_event = asyncio.Event()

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
        await bot.delete_webhook(drop_pending_updates=True)
        await register_bot_commands(bot)
        me = await bot.get_me()
        logger.info("Bot authenticated as @%s (id=%s)", me.username, me.id)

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
