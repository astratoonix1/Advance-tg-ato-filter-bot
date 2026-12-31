# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Force-subscribe enforcement middleware with Verify button bypass."""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware, Bot
from aiogram.types import CallbackQuery, Message, TelegramObject

from keyboards.user_kb import force_sub_keyboard
from localization.manager import LocalizationManager
from services.force_sub import ForceSubscribeService

logger = logging.getLogger(__name__)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class ForceSubscribeMiddleware(BaseMiddleware):
    def __init__(self, force_sub: ForceSubscribeService, i18n: LocalizationManager) -> None:
        self._force_sub = force_sub
        self._i18n = i18n

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if data.get("is_admin"):
            logger.info(
                "Force-sub bypassed for admin/owner user_id=%s (test with a non-admin user to verify Force-Sub).",
                getattr(user, "id", 0),
            )
            return await handler(event, data)

        # Allow verify callback and language picker to run without deadlock
        if isinstance(event, CallbackQuery):
            cb_data = event.data or ""
            if cb_data in ("fsub:verify", "menu:language") or cb_data.startswith("lang:"):
                return await handler(event, data)

        if isinstance(event, Message):
            text = (event.text or "").strip()
            if text.startswith("/language") or text.startswith("/help"):
                return await handler(event, data)
            if event.chat.type == "channel":
                return await handler(event, data)

        bot: Bot | None = data.get("bot")
        if user is None or bot is None:
            return await handler(event, data)

        missing = await self._force_sub.missing_channels(bot, user.id)
        if not missing:
            return await handler(event, data)

        lang = data.get("user_lang", "en")
        prompt = self._i18n.translate(lang, "force_sub_title")
        verify_label = self._i18n.translate(lang, "btn_verify_join") or "🔄 Verify / Try Again"
        kb = force_sub_keyboard(missing, verify_label)

        if isinstance(event, Message):
            await event.answer(prompt, reply_markup=kb)
        elif isinstance(event, CallbackQuery):
            await event.answer(self._i18n.translate(lang, "force_sub_missing"), show_alert=True)
            if event.message:
                await event.message.answer(prompt, reply_markup=kb)
        return None

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
