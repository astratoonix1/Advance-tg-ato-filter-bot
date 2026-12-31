# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Outer middleware enforcing Group Anti-Link protection on messages and edited messages."""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware, Bot
from aiogram.types import Message, TelegramObject

from services.anti_link import enforce_group_anti_link
from utils.log_channel import LogChannelService


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class AntiLinkMiddleware(BaseMiddleware):
    def __init__(
        self,
        settings: Any,
        log_channel: LogChannelService | None = None,
        *,
        is_edited: bool = False,
    ) -> None:
        self._settings = settings
        self._log_channel = log_channel
        self._is_edited = is_edited

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        bot: Bot | None = data.get("bot")
        if isinstance(event, Message) and bot is not None:
            blocked = await enforce_group_anti_link(
                bot,
                event,
                settings=self._settings,
                log_channel=self._log_channel,
                is_bot_admin=bool(data.get("is_admin")),
                is_edited=self._is_edited,
            )
            if blocked:
                return None
        return await handler(event, data)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
