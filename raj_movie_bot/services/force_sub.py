# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Multi-channel force-subscribe verification service."""

from __future__ import annotations

import logging
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from database.repositories import DatabaseRepositories
from services.cache import CacheService
from utils.security import normalize_tg_link

logger = logging.getLogger(__name__)

MEMBER_STATUSES = {"member", "administrator", "creator"}


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class ForceSubscribeService:
    """Checks membership across public and private force-subscribe channels."""

    def __init__(self, repos: DatabaseRepositories, cache: CacheService) -> None:
        self._repos = repos
        self._cache = cache

    async def is_enabled(self) -> bool:
        flags = await self._repos.get_setting("runtime_flags", {}) or {}
        return bool(flags.get("force_sub_enabled", False))

    async def get_required_channels(self) -> list[dict[str, Any]]:
        return await self._repos.list_channels(channel_type="force_sub", enabled_only=True)

    async def missing_channels(
        self,
        bot: Bot,
        user_id: int,
        *,
        bypass_cache: bool = False,
    ) -> list[dict[str, Any]]:
        """Return list of force-subscribe channels the user has not joined yet."""
        if not await self.is_enabled():
            return []

        channels = await self.get_required_channels()
        if not channels:
            return []

        cache_key = f"fsub:ok:{user_id}"
        if not bypass_cache:
            cached = await self._cache.get_json(cache_key)
            if cached is True:
                return []

        missing: list[dict[str, Any]] = []
        for ch in channels:
            channel_id = int(ch["channel_id"])
            try:
                member = await bot.get_chat_member(chat_id=channel_id, user_id=user_id)
                status = getattr(member, "status", "")
                if status in MEMBER_STATUSES:
                    continue
                # Restricted users who are still members pass check
                if status == "restricted" and getattr(member, "is_member", False):
                    continue
                missing.append(await self._attach_invite_link(bot, ch))
            except TelegramAPIError as exc:
                logger.warning("Force-sub check error for channel %d: %s", channel_id, exc)
                # Do not lock out users permanently if bot lost admin rights on a channel
                continue

        if not missing:
            await self._cache.set_json(cache_key, True, ttl=90)
        else:
            await self._cache.delete(cache_key)
        return missing

    async def _attach_invite_link(self, bot: Bot, ch: dict[str, Any]) -> dict[str, Any]:
        link = normalize_tg_link(ch.get("invite_link", "")) or normalize_tg_link(
            f"@{ch['username']}" if ch.get("username") else ""
        )
        if not link:
            try:
                chat = await bot.get_chat(int(ch["channel_id"]))
                if chat.username:
                    link = f"https://t.me/{chat.username}"
                elif chat.invite_link:
                    link = chat.invite_link
                else:
                    link = await bot.export_chat_invite_link(int(ch["channel_id"]))
            except TelegramAPIError:
                link = ""
        return {**ch, "resolved_link": link}

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
