# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Persistent auto-delete timer service for delivered movie/file messages."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

from utils.time_utils import utc_now

logger = logging.getLogger(__name__)

AUDIO_AUTO_DELETE_SECONDS = 180
FSUB_VERIFY_DELETE_SECONDS = 5
FSUB_PROMPT_AUTO_DELETE_SECONDS = 30
START_WELCOME_AUTO_DELETE_SECONDS = 15
TEMP_ALERT_AUTO_DELETE_SECONDS = 15
_BACKGROUND_DELETE_TASKS: set[asyncio.Task[None]] = set()
_PENDING_EPHEMERAL_KEYS: set[tuple[int, int]] = set()


def schedule_object_delete(
    target_message: Any,
    *,
    delay_seconds: float,
    bot: Any | None = None,
) -> asyncio.Task[None] | None:
    """Schedule a non-blocking background task to delete a Message object after delay_seconds.

    Tries ``target_message.delete()`` first (works for real aiogram Messages and mocks),
    and falls back to ``bot.delete_message(chat_id, message_id)`` when available.
    Safely ignores all Telegram/permission errors so deleted/restricted chats never break flows.
    """
    if target_message is None:
        return None
    delay = float(delay_seconds or 0)
    if delay <= 0:
        return None

    chat_obj = getattr(target_message, "chat", None)
    cid = int(getattr(chat_obj, "id", 0) or 0) if chat_obj is not None else 0
    mid = int(getattr(target_message, "message_id", 0) or 0)
    del_fn = getattr(target_message, "delete", None)
    can_bot_delete = bot is not None and hasattr(bot, "delete_message") and cid != 0 and mid > 0
    if not callable(del_fn) and not can_bot_delete:
        return None

    dedup_key = (cid, mid) if (cid != 0 and mid > 0) else (0, id(target_message))
    if dedup_key in _PENDING_EPHEMERAL_KEYS:
        return None

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return None

    _PENDING_EPHEMERAL_KEYS.add(dedup_key)

    async def _delete_later() -> None:
        try:
            await asyncio.sleep(delay)
            if callable(del_fn):
                await del_fn()
            elif can_bot_delete:
                await bot.delete_message(chat_id=cid, message_id=mid)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug(
                "Object auto-delete skipped (chat=%s msg=%s): %s: %s",
                cid,
                mid,
                type(exc).__name__,
                exc,
            )
        finally:
            _PENDING_EPHEMERAL_KEYS.discard(dedup_key)

    task = loop.create_task(_delete_later())
    _BACKGROUND_DELETE_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_DELETE_TASKS.discard)
    return task


def schedule_ephemeral_delete(
    bot: Any,
    chat_id: int,
    message_id: int,
    *,
    delay_seconds: int = AUDIO_AUTO_DELETE_SECONDS,
) -> asyncio.Task[None] | None:
    """Schedule a non-blocking background task to delete a message after delay_seconds.

    Safely ignores errors if the user already deleted the message or the bot lacks access.
    Deduplicates by (chat_id, message_id) so a message is never scheduled twice.
    """
    cid = int(chat_id or 0)
    mid = int(message_id or 0)
    delay = float(delay_seconds or 0)
    if bot is None or not hasattr(bot, "delete_message") or cid == 0 or mid <= 0 or delay <= 0:
        return None

    key = (cid, mid)
    if key in _PENDING_EPHEMERAL_KEYS:
        return None

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return None

    _PENDING_EPHEMERAL_KEYS.add(key)

    async def _delete_later() -> None:
        try:
            await asyncio.sleep(delay)
            await bot.delete_message(chat_id=cid, message_id=mid)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug(
                "Ephemeral auto-delete skipped (chat=%s msg=%s): %s: %s",
                cid,
                mid,
                type(exc).__name__,
                exc,
            )
        finally:
            _PENDING_EPHEMERAL_KEYS.discard(key)

    task = loop.create_task(_delete_later())
    _BACKGROUND_DELETE_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_DELETE_TASKS.discard)
    return task


def format_auto_delete_notice(minutes: int) -> str:
    """Return the auto-delete warning line, or empty string when disabled (0)."""
    mins = int(minutes or 0)
    if mins <= 0:
        return ""
    unit = "minute" if mins == 1 else "minutes"
    if mins >= 60:
        hrs, rem = divmod(mins, 60)
        hr_text = f"{hrs}h {rem}m" if rem else f"{hrs}h"
        label = f"{mins} {unit} ({hr_text})"
    else:
        label = f"{mins} {unit}"
    return (
        f"⏳ This file will be automatically deleted in {label}. "
        "Please forward it to your Saved Messages."
    )


def append_auto_delete_notice(caption: str, minutes: int) -> str:
    """Append the auto-delete notice to a file caption when enabled."""
    notice = format_auto_delete_notice(minutes)
    if not notice:
        return caption
    base = (caption or "").rstrip()
    return f"{base}\n\n{notice}" if base else notice


async def schedule_message_deletion(
    repos: Any,
    *,
    chat_id: int,
    message_id: int,
    minutes: int,
    now: datetime | None = None,
) -> datetime | None:
    """Persist (chat_id, message_id, delete_at_utc) into pending_deletes if minutes > 0."""
    mins = int(minutes or 0)
    if mins <= 0 or not chat_id or not message_id:
        return None
    delete_at = (now or utc_now()) + timedelta(minutes=mins)
    await repos.schedule_pending_delete(
        chat_id=int(chat_id),
        message_id=int(message_id),
        delete_at=delete_at,
    )
    return delete_at


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def sweep_due_deletions(
    bot: Any,
    repos: Any,
    *,
    now: datetime | None = None,
    batch_size: int = 100,
) -> dict[str, int]:
    """Delete all due delivered file messages and clean up pending_deletes safely."""
    try:
        from aiogram.exceptions import (
            TelegramAPIError,
            TelegramBadRequest,
            TelegramForbiddenError,
            TelegramNetworkError,
            TelegramRetryAfter,
        )
    except ImportError:  # pragma: no cover - lightweight unit test fallback
        TelegramAPIError = Exception  # type: ignore[assignment,misc]
        TelegramBadRequest = type("TelegramBadRequest", (Exception,), {})  # type: ignore[assignment,misc]
        TelegramForbiddenError = type("TelegramForbiddenError", (Exception,), {})  # type: ignore[assignment,misc]
        TelegramNetworkError = type("TelegramNetworkError", (Exception,), {})  # type: ignore[assignment,misc]
        TelegramRetryAfter = type("TelegramRetryAfter", (Exception,), {})  # type: ignore[assignment,misc]

    stats = {"deleted": 0, "cleaned": 0, "retried": 0}
    due_rows = await repos.list_due_pending_deletes(now=now, limit=batch_size)
    if not due_rows:
        return stats

    for row in due_rows:
        chat_id = int(row["chat_id"])
        message_id = int(row["message_id"])
        try:
            await bot.delete_message(chat_id=chat_id, message_id=message_id)
            await repos.remove_pending_delete(chat_id, message_id)
            stats["deleted"] += 1
        except TelegramBadRequest as exc:
            logger.debug(
                "Auto-delete cleanup (chat=%s msg=%s): %s",
                chat_id,
                message_id,
                exc,
            )
            await repos.remove_pending_delete(chat_id, message_id)
            stats["cleaned"] += 1
        except TelegramForbiddenError as exc:
            logger.debug(
                "Auto-delete forbidden cleanup (chat=%s msg=%s): %s",
                chat_id,
                message_id,
                exc,
            )
            await repos.remove_pending_delete(chat_id, message_id)
            stats["cleaned"] += 1
        except TelegramRetryAfter as exc:
            retry_after = float(getattr(exc, "retry_after", 1.0) or 1.0)
            logger.warning(
                "Auto-delete rate-limited for %.1fs (chat=%s msg=%s); will retry.",
                retry_after,
                chat_id,
                message_id,
            )
            stats["retried"] += 1
            await asyncio.sleep(min(retry_after, 5.0))
        except TelegramNetworkError as exc:
            logger.warning(
                "Auto-delete transient network error (chat=%s msg=%s): %s; will retry.",
                chat_id,
                message_id,
                exc,
            )
            stats["retried"] += 1
        except TelegramAPIError as exc:
            logger.warning(
                "Auto-delete Telegram API error (chat=%s msg=%s): %s; leaving for retry.",
                chat_id,
                message_id,
                exc,
            )
            stats["retried"] += 1

    if stats["deleted"] or stats["cleaned"]:
        logger.info(
            "Auto-delete sweep finished: deleted=%d cleaned=%d retried=%d",
            stats["deleted"],
            stats["cleaned"],
            stats["retried"],
        )
    return stats

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
