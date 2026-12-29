# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Dedicated activity log sender targeting LOG_CHANNEL_ID (disabled when 0)."""

from __future__ import annotations

import logging
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import LinkPreviewOptions

logger = logging.getLogger(__name__)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class LogChannelService:
    """Publishes concise operational audit events to LOG_CHANNEL_ID."""

    def __init__(self, log_channel_id: int = 0) -> None:
        self._channel_id = int(log_channel_id or 0)

    @property
    def enabled(self) -> bool:
        return self._channel_id != 0

    async def send(self, bot: Bot, text: str) -> bool:
        if not self.enabled:
            return False
        try:
            await bot.send_message(
                chat_id=self._channel_id,
                text=text[:3950],
                link_preview_options=LinkPreviewOptions(is_disabled=True),
            )
            return True
        except TelegramAPIError as exc:
            logger.warning("Failed sending event to LOG_CHANNEL_ID=%s: %s", self._channel_id, exc)
            return False
        except Exception as exc:
            logger.warning("Unexpected LOG_CHANNEL_ID error: %s", exc)
            return False

    async def log_event(self, bot: Bot, title: str, /, **details: Any) -> bool:
        lines = [f"<b>{title}</b>"]
        for key, value in details.items():
            label = key.replace("_", " ").title()
            lines.append(f"• {label}: <code>{value}</code>")
        return await self.send(bot, "\n".join(lines))

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
