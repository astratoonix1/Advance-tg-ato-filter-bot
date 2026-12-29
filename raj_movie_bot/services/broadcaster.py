# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Rate-limited broadcast and authorized announcement forwarding service."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import Message

from database.repositories import DatabaseRepositories

logger = logging.getLogger(__name__)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class BroadcasterService:
    """Safely copies or forwards admin announcements with RetryAfter handling."""

    def __init__(self, repos: DatabaseRepositories, *, delay_seconds: float = 0.06) -> None:
        self._repos = repos
        self._delay_seconds = max(0.02, delay_seconds)

    async def broadcast_message(
        self,
        *,
        bot: Bot,
        source_message: Message,
        admin_id: int,
        forward: bool = False,
    ) -> dict[str, Any]:
        """Deliver a copy or forward of source_message to all non-banned users."""
        user_ids = await self._repos.iter_broadcast_user_ids()
        record = await self._repos.create_broadcast(
            admin_id=admin_id,
            mode="forward" if forward else "copy",
            total_targets=len(user_ids),
        )

        sent = 0
        failed = 0
        blocked = 0

        for uid in user_ids:
            try:
                if forward:
                    await bot.forward_message(
                        chat_id=uid,
                        from_chat_id=source_message.chat.id,
                        message_id=source_message.message_id,
                    )
                else:
                    await bot.copy_message(
                        chat_id=uid,
                        from_chat_id=source_message.chat.id,
                        message_id=source_message.message_id,
                    )
                sent += 1
            except TelegramRetryAfter as exc:
                await asyncio.sleep(exc.retry_after + 0.5)
                try:
                    await bot.copy_message(
                        chat_id=uid,
                        from_chat_id=source_message.chat.id,
                        message_id=source_message.message_id,
                    )
                    sent += 1
                except TelegramAPIError:
                    failed += 1
            except TelegramForbiddenError:
                blocked += 1
            except TelegramBadRequest:
                failed += 1
            except Exception as exc:
                logger.warning("Broadcast send error for %d: %s", uid, exc)
                failed += 1

            await asyncio.sleep(self._delay_seconds)

        await self._repos.finish_broadcast(record["broadcast_id"], sent, failed, blocked)
        await self._repos.log_activity(
            "broadcast_completed",
            f"Broadcast {record['broadcast_id']} sent={sent}, blocked={blocked}, failed={failed}.",
            actor_id=admin_id,
        )
        return {
            "broadcast_id": record["broadcast_id"],
            "total": len(user_ids),
            "sent": sent,
            "blocked": blocked,
            "failed": failed,
        }

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
