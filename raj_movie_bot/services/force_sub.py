# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Multi-channel force-subscribe verification service (fail-closed + env-synced + trace logs)."""

from __future__ import annotations

import logging
from typing import Any

from aiogram import Bot
from aiogram import exceptions as _aiogram_exceptions

TelegramAPIError = getattr(_aiogram_exceptions, "TelegramAPIError", Exception)

from database.repositories import DatabaseRepositories
from services.cache import CacheService
from utils.security import normalize_tg_link

logger = logging.getLogger(__name__)

MEMBER_STATUSES = {"member", "administrator", "creator"}


def _coerce_channel_ids(raw: Any) -> list[int]:
    """Safely parse channel IDs from tuple/list/string with quotes, spaces, or commas."""
    if not raw:
        return []
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        val = int(raw)
        return [val] if val != 0 else []
    if isinstance(raw, str):
        tokens = raw.strip().strip("'\"").replace(";", ",").replace(" ", ",").split(",")
    else:
        tokens = list(raw)
    out: list[int] = []
    for item in tokens:
        txt = str(item or "").strip().strip("'\"")
        if not txt:
            continue
        try:
            val = int(txt)
        except (TypeError, ValueError):
            logger.warning("Ignoring invalid FORCE_SUB_CHANNELS entry: %r", item)
            continue
        if val != 0 and val not in out:
            out.append(val)
    return out


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class ForceSubscribeService:
    """Checks membership across public and private force-subscribe channels."""

    def __init__(
        self,
        repos: DatabaseRepositories,
        cache: CacheService,
        settings: Any | None = None,
    ) -> None:
        self._repos = repos
        self._cache = cache
        self._settings = settings

    def _env_channel_ids(self) -> tuple[int, ...]:
        raw = getattr(self._settings, "default_force_sub_channels", ()) if self._settings else ()
        return tuple(_coerce_channel_ids(raw))

    async def is_enabled(self) -> bool:
        flags = await self._repos.get_setting("runtime_flags", {}) or {}
        if flags.get("force_sub_manual_off") is True:
            return False
        if bool(flags.get("force_sub_enabled", False)):
            return True
        # Always enforce when FORCE_SUB_CHANNELS env var has channel IDs (even if Migration 001 seeded False)
        return bool(self._env_channel_ids())

    async def get_required_channels(self) -> list[dict[str, Any]]:
        db_channels = list(await self._repos.list_channels(channel_type="force_sub", enabled_only=True) or [])
        seen: set[int] = set()
        merged: list[dict[str, Any]] = []
        for ch in db_channels:
            try:
                cid = int(str(ch["channel_id"]).strip().strip("'\""))
            except (KeyError, TypeError, ValueError):
                continue
            if cid == 0 or cid in seen:
                continue
            seen.add(cid)
            merged.append({**ch, "channel_id": cid})
        for env_cid in self._env_channel_ids():
            if env_cid not in seen:
                seen.add(env_cid)
                merged.append(
                    {
                        "channel_id": env_cid,
                        "title": "Required Channel",
                        "username": "",
                        "invite_link": "",
                        "channel_type": "force_sub",
                        "enabled": True,
                    }
                )
        return merged

    async def inspect_status(self) -> tuple[bool, list[int]]:
        """Return (effective_enabled, required_channel_ids) for diagnostic trace logs."""
        enabled = await self.is_enabled()
        channels = await self.get_required_channels() if enabled else []
        return enabled, [int(ch["channel_id"]) for ch in channels]

    async def missing_channels(
        self,
        bot: Bot,
        user_id: int,
        *,
        bypass_cache: bool = False,
    ) -> list[dict[str, Any]]:
        """Return list of force-subscribe channels the user has not joined yet (fail-closed)."""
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
                status = str(getattr(member, "status", "") or "").lower()
                if status in MEMBER_STATUSES:
                    continue
                # Restricted users who are still members pass check
                if status == "restricted" and getattr(member, "is_member", False):
                    continue
                missing.append(await self._attach_invite_link(bot, ch))
            except TelegramAPIError as exc:
                logger.warning(
                    "Force-sub check failed for channel_id=%d user_id=%d (%s: %s). "
                    "Ensure the bot is an Admin in this FORCE_SUB channel — blocking access (fail-closed).",
                    channel_id,
                    user_id,
                    type(exc).__name__,
                    exc,
                )
                missing.append(await self._attach_invite_link(bot, ch))
            except Exception as exc:
                logger.warning(
                    "Force-sub unexpected check error for channel_id=%d user_id=%d (%s: %s) — blocking access (fail-closed).",
                    channel_id,
                    user_id,
                    type(exc).__name__,
                    exc,
                )
                missing.append(await self._attach_invite_link(bot, ch))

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
                if getattr(chat, "username", None):
                    link = f"https://t.me/{chat.username}"
                elif getattr(chat, "invite_link", None):
                    link = chat.invite_link
                else:
                    link = await bot.export_chat_invite_link(int(ch["channel_id"]))
            except Exception as exc:
                logger.warning(
                    "Could not resolve invite link for FORCE_SUB channel_id=%s (%s: %s).",
                    ch.get("channel_id"),
                    type(exc).__name__,
                    exc,
                )
                link = ""
        return {**ch, "resolved_link": link}

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
