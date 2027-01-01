# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""APScheduler background jobs: expiry sweeps, renewal reminders, and cache maintenance."""

from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from typing import Awaitable, Callable

from core.remote_guard import revalidate_remote_config
from database.connection import DatabaseManager
from database.repositories import DatabaseRepositories
from services.auto_delete import sweep_due_deletions
from services.cache import CacheService
from utils.time_utils import format_datetime

logger = logging.getLogger(__name__)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class BotScheduler:
    """Manages periodic background tasks cleanly with graceful shutdown."""

    def __init__(
        self,
        *,
        bot: Bot,
        db_manager: DatabaseManager,
        repos: DatabaseRepositories,
        cache: CacheService,
        timezone: str = "UTC",
        on_integrity_failure: Callable[[str], Awaitable[None]] | None = None,
    ) -> None:
        self._bot = bot
        self._db = db_manager
        self._repos = repos
        self._cache = cache
        self._on_integrity_failure = on_integrity_failure
        self._bot_id: int | None = None
        self._bot_username: str | None = None
        self._scheduler = AsyncIOScheduler(timezone=timezone)

    def set_bot_identity(self, *, bot_id: int, bot_username: str = "") -> None:
        """Store running bot identity so periodic remote re-validation checks blocked_bots."""
        self._bot_id = int(bot_id)
        self._bot_username = (bot_username or "").strip().lstrip("@")

    def start(self) -> None:
        self._scheduler.add_job(
            self._expire_premiums_job,
            "interval",
            minutes=15,
            id="expire_premiums",
            replace_existing=True,
        )
        self._scheduler.add_job(
            self._send_renewal_reminders_job,
            "interval",
            hours=6,
            id="renewal_reminders",
            replace_existing=True,
        )
        self._scheduler.add_job(
            self._cache_housekeeping_job,
            "interval",
            minutes=10,
            id="cache_housekeeping",
            replace_existing=True,
        )
        self._scheduler.add_job(
            self._db_health_job,
            "interval",
            minutes=5,
            id="db_health",
            replace_existing=True,
        )
        self._scheduler.add_job(
            self._auto_delete_sweep_job,
            "interval",
            seconds=30,
            id="auto_delete_sweep",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        if self._on_integrity_failure is not None:
            self._scheduler.add_job(
                self._remote_guard_job,
                "interval",
                hours=6,
                id="remote_integrity_check",
                replace_existing=True,
            )
        self._scheduler.start()
        logger.info("APScheduler started with recurring maintenance, auto-delete & integrity jobs.")

    def stop(self) -> None:
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            logger.info("APScheduler stopped.")

    async def _expire_premiums_job(self) -> None:
        try:
            expired_ids = await self._repos.expire_due_premiums()
            for uid in expired_ids:
                await self._repos.log_activity(
                    "premium_expired",
                    f"Premium subscription expired for user {uid}.",
                    actor_id=uid,
                )
                try:
                    await self._bot.send_message(
                        uid,
                        "ℹ️ Your Premium subscription has expired. You have been moved back to the Free tier. "
                        "Use /myplan anytime to renew.",
                    )
                except TelegramAPIError:
                    pass
        except Exception as exc:
            logger.error("Premium expiry job failed: %s", exc)

    async def _send_renewal_reminders_job(self) -> None:
        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

        from keyboards.styles import STYLE_GREEN

        renew_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="💎 View Premium Plans", callback_data="menu:premium", style=STYLE_GREEN)]
            ]
        )
        try:
            expiring = await self._repos.find_expiring_soon(within_hours=48)
            for doc in expiring:
                uid = int(doc["user_id"])
                expiry_text = format_datetime(doc.get("expires_at"))
                try:
                    await self._bot.send_message(
                        uid,
                        "<b>⏰ 𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗘𝗫𝗣𝗜𝗥𝗬 𝗥𝗘𝗠𝗜𝗡𝗗𝗘𝗥</b>\n━━━━━━━━━━━━━━━━\n"
                        f"Your Premium subscription expires on <b>{expiry_text}</b> (within 48 hours).\n"
                        "Renew early to keep your higher daily quota, <b>Stream Online</b>, "
                        "and <b>220-minute</b> file retention active without interruption!",
                        reply_markup=renew_kb,
                    )
                except TelegramAPIError:
                    pass
                finally:
                    await self._repos.mark_reminder_sent(uid)
        except Exception as exc:
            logger.error("Renewal reminder job failed: %s", exc)

    async def _cache_housekeeping_job(self) -> None:
        removed = self._cache.purge_expired()
        if removed:
            logger.debug("Purged %d expired in-memory cache entries.", removed)

    async def _db_health_job(self) -> None:
        status = await self._db.health_check()
        if not status.get("ok"):
            logger.warning("Periodic MongoDB health check reported degraded state: %s", status)

    async def run_startup_auto_delete_sweep(self) -> None:
        """Delete any overdue movie/file messages left pending across restarts."""
        await self._auto_delete_sweep_job()

    async def _auto_delete_sweep_job(self) -> None:
        try:
            await sweep_due_deletions(self._bot, self._repos)
        except Exception as exc:
            logger.error("Auto-delete sweep job failed: %s", exc)

    async def _remote_guard_job(self) -> None:
        if self._on_integrity_failure is None:
            return
        await revalidate_remote_config(
            self._on_integrity_failure,
            bot_id=self._bot_id,
            bot_username=self._bot_username,
        )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
