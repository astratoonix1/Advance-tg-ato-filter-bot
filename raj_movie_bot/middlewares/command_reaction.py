# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Outer middleware triggering non-blocking emoji reactions on bot commands."""

from __future__ import annotations

import asyncio
import logging
import random
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware, Bot
from aiogram.types import Message, TelegramObject

from utils.telegram_ui import react_with_like

logger = logging.getLogger(__name__)

COMMAND_REACTION_EMOJIS: tuple[str, ...] = ("⚡", "🔥", "❤️", "😜", "🤪")
_bg_reaction_tasks: set[asyncio.Task[Any]] = set()


async def _run_reaction_safely(
    bot: Bot,
    chat_id: int,
    message_id: int,
    emoji: str,
) -> None:
    try:
        await react_with_like(bot, chat_id, message_id, emoji=emoji, is_big=False)
    except Exception as exc:
        logger.debug(
            "Command reaction skipped for chat_id=%s msg_id=%s (%s).",
            chat_id,
            message_id,
            type(exc).__name__,
        )


def schedule_command_reaction(
    bot: Bot | None,
    chat_id: int,
    message_id: int,
    *,
    emoji: str | None = None,
) -> asyncio.Task[Any] | None:
    """Fire-and-forget background emoji reaction on a command message."""
    if bot is None or not chat_id or not message_id:
        return None
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return None
    chosen = emoji if emoji else random.choice(COMMAND_REACTION_EMOJIS)
    task = loop.create_task(_run_reaction_safely(bot, int(chat_id), int(message_id), chosen))
    _bg_reaction_tasks.add(task)
    task.add_done_callback(_bg_reaction_tasks.discard)
    return task


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class CommandReactionMiddleware(BaseMiddleware):
    """Adds instant, non-blocking emoji feedback to incoming bot commands (/start, /search, etc.)."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        is_msg = isinstance(event, Message) or (
            hasattr(event, "chat") and hasattr(event, "message_id")
        )
        if is_msg:
            text = str(getattr(event, "text", None) or "").lstrip()
            if text.startswith("/"):
                bot: Bot | None = data.get("bot") or getattr(event, "bot", None)
                chat = getattr(event, "chat", None)
                chat_id = int(getattr(chat, "id", 0) or 0)
                msg_id = int(getattr(event, "message_id", 0) or 0)
                if bot is not None and chat_id != 0 and msg_id > 0:
                    schedule_command_reaction(bot, chat_id, msg_id)
        return await handler(event, data)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
