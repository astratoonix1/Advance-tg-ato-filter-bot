# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Authentication, profile upsert, role resolution, and cached block enforcement middleware."""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from config import Settings
from database.repositories import DatabaseRepositories
from keyboards.styles import sync_button_style_mode
from localization.manager import LocalizationManager
from services.cache import CacheService
from utils.log_channel import LogChannelService

BLOCK_NOTICE = "⛔ Your account has been restricted by an administrator."


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class AuthContextMiddleware(BaseMiddleware):
    """Attaches user_doc, is_admin, is_owner, and enforces block status with TTL cache."""

    def __init__(
        self,
        repos: DatabaseRepositories,
        settings: Settings,
        i18n: LocalizationManager,
        cache: CacheService | None = None,
        log_channel: LogChannelService | None = None,
    ) -> None:
        self._repos = repos
        self._settings = settings
        self._i18n = i18n
        self._cache = cache
        self._log_channel = log_channel

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user is None or user.is_bot:
            return await handler(event, data)

        await sync_button_style_mode(self._repos, self._cache)
        existing = await self._repos.get_user(user.id)
        is_new_user = existing is None

        user_doc = await self._repos.upsert_user(
            user_id=user.id,
            first_name=user.first_name or "User",
            last_name=user.last_name or "",
            username=user.username or "",
            default_language=self._settings.default_language,
        )
        is_owner = user.id == self._settings.owner_id
        is_admin = is_owner or user.id in self._settings.all_admin_ids or await self._repos.is_admin(user.id)

        data["user_doc"] = user_doc
        data["is_owner"] = is_owner
        data["is_admin"] = is_admin
        data["user_lang"] = self._i18n.normalize_lang(user_doc.get("language"))

        # Track active groups/supergroups automatically for group broadcasts (throttled via cache)
        chat = getattr(event, "chat", None) or getattr(getattr(event, "message", None), "chat", None)
        chat_type = str(getattr(chat, "type", "") or "")
        if chat is not None and chat_type in ("group", "supergroup") and hasattr(self._repos, "upsert_group"):
            chat_id = int(getattr(chat, "id", 0) or 0)
            if chat_id != 0:
                grp_key = f"grpseen:{chat_id}"
                already_seen = False
                if self._cache is not None:
                    already_seen = bool(await self._cache.get_json(grp_key))
                if not already_seen:
                    try:
                        await self._repos.upsert_group(
                            chat_id,
                            title=str(getattr(chat, "title", "") or ""),
                            chat_type=chat_type,
                        )
                        if self._cache is not None:
                            await self._cache.set_json(grp_key, True, ttl=300)
                    except Exception:
                        pass

        if is_new_user and self._log_channel and self._log_channel.enabled and data.get("bot"):
            await self._log_channel.log_event(
                data["bot"],
                "👤 New User Joined",
                user_id=user.id,
                name=user.first_name or "User",
                username=f"@{user.username}" if user.username else "N/A",
            )

        if not is_admin:
            blocked: bool | None = None
            cache_key = f"usrblk:{user.id}"
            if self._cache is not None:
                cached = await self._cache.get_json(cache_key)
                if isinstance(cached, bool):
                    blocked = cached
            if blocked is None:
                blocked = bool(user_doc.get("is_blocked") or user_doc.get("is_banned"))
                if self._cache is not None:
                    await self._cache.set_json(cache_key, blocked, ttl=60)

            if blocked:
                notice = self._i18n.translate(data["user_lang"], "blocked_notice")
                if isinstance(event, Message):
                    await event.answer(notice)
                elif isinstance(event, CallbackQuery):
                    await event.answer(notice, show_alert=True)
                return None

        return await handler(event, data)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
