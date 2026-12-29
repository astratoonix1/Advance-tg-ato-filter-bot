# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Flood protection and per-user rate-limiting middleware."""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from config import Settings
from localization.manager import LocalizationManager
from services.cache import CacheService


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class ThrottleMiddleware(BaseMiddleware):
    def __init__(
        self,
        cache: CacheService,
        settings: Settings,
        i18n: LocalizationManager,
    ) -> None:
        self._cache = cache
        self._limit = settings.rate_limit_messages
        self._window = settings.rate_limit_window_seconds
        self._i18n = i18n

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user is None or data.get("is_admin"):
            return await handler(event, data)

        count = await self._cache.increment_window(f"user:{user.id}", self._window)
        if count > self._limit:
            lang = data.get("user_lang", "en")
            msg = self._i18n.translate(lang, "rate_limited")
            if isinstance(event, Message):
                await event.answer(msg)
            elif isinstance(event, CallbackQuery):
                await event.answer(msg, show_alert=False)
            return None
        return await handler(event, data)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
