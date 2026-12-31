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

    async def _deliver_payload(
        self,
        *,
        bot: Bot,
        chat_id: int,
        photo_file_id: str | None = None,
        video_file_id: str | None = None,
        text: str = "",
        reply_markup: Any | None = None,
        parse_mode: str | None = "DEFAULT",
    ) -> None:
        extra: dict[str, Any] = {"reply_markup": reply_markup}
        if parse_mode is None:
            extra["parse_mode"] = None
        try:
            if photo_file_id:
                await bot.send_photo(chat_id=chat_id, photo=photo_file_id, caption=text or None, **extra)
            elif video_id := video_file_id:
                await bot.send_video(chat_id=chat_id, video=video_id, caption=text or None, **extra)
            else:
                await bot.send_message(chat_id=chat_id, text=text, **extra)
        except TelegramBadRequest as exc:
            msg = str(exc).lower()
            if parse_mode is not None and ("parse" in msg or "entit" in msg):
                logger.warning("Broadcast parse error for %d (%s); retrying with parse_mode=None.", chat_id, exc)
                await self._deliver_payload(
                    bot=bot,
                    chat_id=chat_id,
                    photo_file_id=photo_file_id,
                    video_file_id=video_file_id,
                    text=text,
                    reply_markup=reply_markup,
                    parse_mode=None,
                )
                return
            raise

    async def _deliver_to_targets(
        self,
        *,
        bot: Bot,
        chat_ids: list[int],
        is_group: bool,
        photo_file_id: str | None = None,
        video_file_id: str | None = None,
        text: str = "",
        reply_markup: Any | None = None,
    ) -> tuple[int, int, int]:
        sent = 0
        failed = 0
        blocked = 0
        for cid in chat_ids:
            try:
                await self._deliver_payload(
                    bot=bot,
                    chat_id=cid,
                    photo_file_id=photo_file_id,
                    video_file_id=video_file_id,
                    text=text,
                    reply_markup=reply_markup,
                )
                sent += 1
            except TelegramRetryAfter as exc:
                await asyncio.sleep(float(getattr(exc, "retry_after", 1) or 1) + 0.5)
                try:
                    await self._deliver_payload(
                        bot=bot,
                        chat_id=cid,
                        photo_file_id=photo_file_id,
                        video_file_id=video_file_id,
                        text=text,
                        reply_markup=reply_markup,
                    )
                    sent += 1
                except TelegramForbiddenError:
                    blocked += 1
                    if is_group and hasattr(self._repos, "mark_group_inactive"):
                        try:
                            await self._repos.mark_group_inactive(cid)
                        except Exception:
                            pass
                except TelegramAPIError:
                    failed += 1
            except TelegramForbiddenError:
                blocked += 1
                if is_group and hasattr(self._repos, "mark_group_inactive"):
                    try:
                        await self._repos.mark_group_inactive(cid)
                    except Exception:
                        pass
            except TelegramBadRequest:
                failed += 1
            except Exception as exc:
                logger.warning("Broadcast payload send error for %s %d: %s", "group" if is_group else "user", cid, exc)
                failed += 1
            await asyncio.sleep(self._delay_seconds)
        return sent, failed, blocked

    async def broadcast_payload(
        self,
        *,
        bot: Bot,
        admin_id: int,
        target: str = "users",
        photo_file_id: str | None = None,
        video_file_id: str | None = None,
        text: str = "",
        reply_markup: Any | None = None,
    ) -> dict[str, Any]:
        """Deliver a composed photo/video/text + inline keyboard broadcast to users and/or groups."""
        norm_target = target if target in ("users", "groups", "both") else "users"
        user_ids: list[int] = []
        group_ids: list[int] = []

        if norm_target in ("users", "both"):
            user_ids = await self._repos.iter_broadcast_user_ids()
        if norm_target in ("groups", "both") and hasattr(self._repos, "iter_broadcast_group_ids"):
            group_ids = await self._repos.iter_broadcast_group_ids()

        total_targets = len(user_ids) + len(group_ids)
        record = await self._repos.create_broadcast(
            admin_id=admin_id,
            mode=f"wizard:{norm_target}",
            total_targets=total_targets,
        )

        users_sent, users_failed, users_blocked = (
            await self._deliver_to_targets(
                bot=bot,
                chat_ids=user_ids,
                is_group=False,
                photo_file_id=photo_file_id,
                video_file_id=video_file_id,
                text=text,
                reply_markup=reply_markup,
            )
            if user_ids
            else (0, 0, 0)
        )
        groups_sent, groups_failed, groups_blocked = (
            await self._deliver_to_targets(
                bot=bot,
                chat_ids=group_ids,
                is_group=True,
                photo_file_id=photo_file_id,
                video_file_id=video_file_id,
                text=text,
                reply_markup=reply_markup,
            )
            if group_ids
            else (0, 0, 0)
        )

        sent = users_sent + groups_sent
        failed = users_failed + groups_failed
        blocked = users_blocked + groups_blocked

        await self._repos.finish_broadcast(record["broadcast_id"], sent, failed, blocked)
        await self._repos.log_activity(
            "broadcast_completed",
            f"Wizard broadcast {record['broadcast_id']} target={norm_target} "
            f"users={users_sent}/{users_failed} groups={groups_sent}/{groups_failed}.",
            actor_id=admin_id,
        )
        return {
            "broadcast_id": record["broadcast_id"],
            "target": norm_target,
            "total": total_targets,
            "sent": sent,
            "failed": failed,
            "blocked": blocked,
            "users_total": len(user_ids),
            "users_sent": users_sent,
            "users_failed": users_failed,
            "users_blocked": users_blocked,
            "groups_total": len(group_ids),
            "groups_sent": groups_sent,
            "groups_failed": groups_failed,
            "groups_blocked": groups_blocked,
        }

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
