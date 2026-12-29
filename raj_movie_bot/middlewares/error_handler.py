# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Global middleware catching unexpected exceptions and logging them cleanly."""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from database.repositories import DatabaseRepositories
from localization.manager import LocalizationManager

logger = logging.getLogger(__name__)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class ErrorLoggingMiddleware(BaseMiddleware):
    def __init__(self, repos: DatabaseRepositories, i18n: LocalizationManager) -> None:
        self._repos = repos
        self._i18n = i18n

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except Exception as exc:
            user = getattr(event, "from_user", None)
            actor_id = user.id if user else None
            logger.exception("Unhandled handler error (user=%s): %s", actor_id, exc)
            try:
                await self._repos.log_activity(
                    "handler_error",
                    f"{type(exc).__name__}: {str(exc)[:300]}",
                    level="ERROR",
                    actor_id=actor_id,
                )
            except Exception:
                pass
            lang = data.get("user_lang", "en")
            fallback = self._i18n.translate(lang, "error_generic")
            try:
                if isinstance(event, CallbackQuery):
                    await event.answer(fallback, show_alert=True)
                elif isinstance(event, Message):
                    await event.answer(fallback)
            except Exception:
                pass
            return None

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
