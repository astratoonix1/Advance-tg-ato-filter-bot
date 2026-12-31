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
from services.auto_delete import FSUB_PROMPT_AUTO_DELETE_SECONDS, schedule_object_delete
from services.force_sub import ForceSubscribeService
from utils.welcome_media import send_local_welcome_asset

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
        uid = getattr(user, "id", 0)
        chat = getattr(event, "chat", None) or getattr(getattr(event, "message", None), "chat", None)
        chat_type = str(getattr(chat, "type", "") or "")
        is_admin_flag = bool(data.get("is_admin"))

        if is_admin_flag:
            logger.info(
                "[FSUB_TRACE] layer=middleware chat_type=%s user_id=%s is_admin_bypass=True "
                "fsub_enabled=N/A channels=N/A result=ALLOW_ADMIN_BYPASS",
                chat_type,
                uid,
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

        fsub_enabled = False
        fsub_channels: list[int] = []
        inspect_fn = getattr(self._force_sub, "inspect_status", None)
        if callable(inspect_fn):
            try:
                fsub_enabled, fsub_channels = await inspect_fn()
            except Exception:
                pass

        missing = await self._force_sub.missing_channels(bot, user.id)
        if not missing:
            logger.info(
                "[FSUB_TRACE] layer=middleware chat_type=%s user_id=%s is_admin_bypass=False "
                "fsub_enabled=%s channels=%s result=%s",
                chat_type,
                uid,
                fsub_enabled,
                fsub_channels,
                "ALLOW_FSUB_DISABLED" if not fsub_enabled else ("ALLOW_NO_CHANNELS" if not fsub_channels else "ALLOW_MEMBER"),
            )
            return await handler(event, data)

        missing_ids = [ch.get("channel_id") for ch in missing]
        logger.info(
            "[FSUB_TRACE] layer=middleware chat_type=%s user_id=%s is_admin_bypass=False "
            "fsub_enabled=%s channels=%s result=BLOCK_MISSING:%s",
            chat_type,
            uid,
            fsub_enabled,
            fsub_channels,
            missing_ids,
        )

        lang = data.get("user_lang", "en")
        prompt = self._i18n.translate(lang, "force_sub_title")
        verify_label = self._i18n.translate(lang, "btn_verify_join") or "🔄 Verify / Try Again"
        kb = force_sub_keyboard(missing, verify_label)

        sent_prompt = None
        if isinstance(event, Message):
            sent_prompt = await send_local_welcome_asset(
                event,
                caption=prompt,
                reply_markup=kb,
                fallback_to_text=True,
            )
        elif isinstance(event, CallbackQuery):
            await event.answer(self._i18n.translate(lang, "force_sub_missing"), show_alert=False)
            if event.message:
                sent_prompt = await send_local_welcome_asset(
                    event.message,
                    caption=prompt,
                    reply_markup=kb,
                    fallback_to_text=True,
                )
        if sent_prompt is not None:
            schedule_object_delete(
                sent_prompt,
                delay_seconds=FSUB_PROMPT_AUTO_DELETE_SECONDS,
                bot=bot,
            )
        return None

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
