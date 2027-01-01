# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Group anti-link detection, admin bypass, auto-delete warning & LOG_CHANNEL_ID alerting."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Any

from aiogram import Bot
from aiogram import exceptions as _aiogram_exceptions

TelegramBadRequest = getattr(_aiogram_exceptions, "TelegramBadRequest", Exception)
TelegramForbiddenError = getattr(_aiogram_exceptions, "TelegramForbiddenError", Exception)

from utils.log_channel import LogChannelService
from utils.security import escape_html

try:
    from services.auto_delete import TEMP_ALERT_AUTO_DELETE_SECONDS
except Exception:
    TEMP_ALERT_AUTO_DELETE_SECONDS = 15

logger = logging.getLogger(__name__)

ANTI_LINK_WARNING_TEXT = "⚠️ Links allowed nahi hain."
ANTI_LINK_WARNING_DELETE_SECONDS = float(TEMP_ALERT_AUTO_DELETE_SECONDS)
_ADMIN_STATUSES = frozenset({"administrator", "creator"})
_ADMIN_CACHE_TTL_SECONDS = 60.0
_ADMIN_CACHE_MAX_SIZE = 2000

_LINK_RE = re.compile(
    r"(?i)(?:"
    r"(?:https?|tg)://\S+"
    r"|(?:^|[\s(\[:;,])(?:"
    r"www\.\S+"
    r"|(?:t|telegram)\.(?:me|dog)/(?:\+|joinchat/)?\S+"
    r"|chat\.whatsapp\.com/\S+"
    r"|discord\.(?:gg|com/invite)/\S+"
    r"|(?:bit\.ly|tinyurl\.com|youtu\.be)/\S+"
    r")"
    r")"
)
_SPAM_MENTION_SUFFIX_RE = re.compile(r"(?i)(?:bot|channel|channels|group|groups|movies?|links?|hub)$")

_admin_cache: dict[tuple[int, int], tuple[bool, float]] = {}
_bg_tasks: set[asyncio.Task[Any]] = set()
_bot_username_cache: dict[int, str] = {}


def clear_anti_link_caches() -> None:
    """Clear in-memory caches (useful for unit tests)."""
    _admin_cache.clear()
    _bot_username_cache.clear()


def detect_link_in_message(message: Any, *, bot_username: str = "") -> tuple[bool, str]:
    """Return (has_link, snippet) inspecting text, caption, and Telegram entities."""
    chat = getattr(message, "chat", None)
    if getattr(chat, "type", "") not in ("group", "supergroup"):
        return False, ""

    clean_bot_uname = (bot_username or "").strip().lstrip("@").lower()
    text = str(getattr(message, "text", None) or "")
    caption = str(getattr(message, "caption", None) or "")
    combined = f"{text}\n{caption}".strip() if (text and caption) else (text or caption)

    # 1. Inspect Telegram entities (url, text_link, spammy mentions)
    pairs = (
        (text, getattr(message, "entities", None) or ()),
        (caption, getattr(message, "caption_entities", None) or ()),
    )
    for body, entities in pairs:
        for ent in entities:
            etype = str(getattr(ent, "type", "") or "").lower()
            if etype == "text_link":
                url = str(getattr(ent, "url", "") or "").strip()
                snippet = f"{body} ({url})" if (body and url) else (url or body)
                return True, snippet[:500]
            if etype == "url":
                return True, (body or combined)[:500]
            if etype == "mention" and body:
                offset = int(getattr(ent, "offset", 0) or 0)
                length = int(getattr(ent, "length", 0) or 0)
                mention = body[offset : offset + length].strip().lstrip("@").lower()
                if not mention:
                    continue
                if clean_bot_uname and mention == clean_bot_uname:
                    continue
                if _SPAM_MENTION_SUFFIX_RE.search(mention):
                    return True, body[:500]

    # 2. Regex check for raw URLs / t.me / www links
    if combined and _LINK_RE.search(combined):
        return True, combined[:500]

    return False, ""


async def _get_bot_username(bot: Bot) -> str:
    key = id(bot)
    cached = _bot_username_cache.get(key)
    if cached is not None:
        return cached
    try:
        me = await bot.get_me()
        uname = str(getattr(me, "username", "") or "").strip().lstrip("@")
        _bot_username_cache[key] = uname
        return uname
    except Exception:
        return ""


async def is_group_link_exempt(
    bot: Bot,
    message: Any,
    *,
    settings: Any | None = None,
    is_bot_admin: bool = False,
) -> bool:
    """Return True for anonymous group admins, bot Owner/Admins, and Telegram group Admins/Creator."""
    # Anonymous group admin / linked channel post
    if getattr(message, "sender_chat", None) is not None:
        return True

    user = getattr(message, "from_user", None)
    if user is None:
        return True

    user_id = int(getattr(user, "id", 0) or 0)
    if user_id <= 0:
        return True

    if is_bot_admin:
        return True

    if settings is not None:
        owner_id = int(getattr(settings, "owner_id", 0) or 0)
        admin_ids = {int(x) for x in (getattr(settings, "admin_ids", ()) or ())}
        if user_id == owner_id or user_id in admin_ids:
            return True

    chat = getattr(message, "chat", None)
    chat_id = int(getattr(chat, "id", 0) or 0)
    if chat_id == 0:
        return False

    now = time.monotonic()
    cache_key = (chat_id, user_id)
    cached = _admin_cache.get(cache_key)
    if cached is not None and cached[1] > now:
        return cached[0]

    try:
        member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
        status = str(getattr(member, "status", "") or "").lower()
        exempt = status in _ADMIN_STATUSES
    except Exception as exc:
        logger.debug(
            "Anti-link get_chat_member failed for chat_id=%s user_id=%s (%s: %s).",
            chat_id,
            user_id,
            type(exc).__name__,
            exc,
        )
        return False

    if len(_admin_cache) >= _ADMIN_CACHE_MAX_SIZE:
        _admin_cache.clear()
    _admin_cache[cache_key] = (exempt, now + _ADMIN_CACHE_TTL_SECONDS)
    return exempt


async def _auto_delete_later(bot: Bot, chat_id: int, message_id: int, delay_seconds: float) -> None:
    try:
        await asyncio.sleep(max(0.0, delay_seconds))
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except Exception as exc:
        logger.debug(
            "Anti-link warning auto-delete skipped chat_id=%s msg_id=%s (%s).",
            chat_id,
            message_id,
            type(exc).__name__,
        )


def _schedule_warning_delete(bot: Bot, chat_id: int, message_id: int, delay_seconds: float) -> None:
    if message_id <= 0 or delay_seconds <= 0:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    task = loop.create_task(_auto_delete_later(bot, chat_id, message_id, delay_seconds))
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)


def _format_log_alert(
    message: Any,
    *,
    snippet: str,
    is_edited: bool = False,
) -> str:
    chat = getattr(message, "chat", None)
    user = getattr(message, "from_user", None)
    chat_title = escape_html(str(getattr(chat, "title", None) or "Group"))
    chat_id = int(getattr(chat, "id", 0) or 0)
    first_name = str(getattr(user, "first_name", "") or "").strip()
    last_name = str(getattr(user, "last_name", "") or "").strip()
    full_name = escape_html(" ".join(p for p in (first_name, last_name) if p) or "User")
    username = str(getattr(user, "username", "") or "").strip().lstrip("@")
    user_id = int(getattr(user, "id", 0) or 0)
    uname_part = f" (@{escape_html(username)})" if username else ""
    action = "🚫 <b>Anti-Link Deleted (Edited)</b>" if is_edited else "🚫 <b>Anti-Link Deleted</b>"
    safe_snippet = escape_html((snippet or "").strip()[:500]) or "(empty)"
    return (
        f"{action}\n"
        f"▸ <b>Group:</b> {chat_title} (<code>{chat_id}</code>)\n"
        f"▸ <b>User:</b> {full_name}{uname_part} (<code>{user_id}</code>)\n"
        f"▸ <b>Deleted Message:</b>\n<code>{safe_snippet}</code>"
    )


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def enforce_group_anti_link(
    bot: Bot,
    message: Any,
    *,
    settings: Any | None = None,
    log_channel: LogChannelService | None = None,
    is_bot_admin: bool = False,
    is_edited: bool = False,
    warning_delete_seconds: float = ANTI_LINK_WARNING_DELETE_SECONDS,
) -> bool:
    """Enforce anti-link on a group message/edited message. Returns True if message was blocked/handled."""
    chat = getattr(message, "chat", None)
    chat_type = getattr(chat, "type", "")
    if chat_type not in ("group", "supergroup"):
        return False

    bot_uname = await _get_bot_username(bot)
    has_link, snippet = detect_link_in_message(message, bot_username=bot_uname)
    if not has_link:
        return False

    if await is_group_link_exempt(bot, message, settings=settings, is_bot_admin=is_bot_admin):
        return False

    chat_id = int(getattr(chat, "id", 0) or 0)
    msg_id = int(getattr(message, "message_id", 0) or 0)

    deleted = False
    try:
        await bot.delete_message(chat_id=chat_id, message_id=msg_id)
        deleted = True
    except (TelegramForbiddenError, TelegramBadRequest) as exc:
        logger.warning(
            "Anti-link could not delete msg_id=%s in chat_id=%s (%s: %s). "
            "Ensure the bot has 'Delete Messages' admin permission.",
            msg_id,
            chat_id,
            type(exc).__name__,
            exc,
        )
    except Exception as exc:
        logger.warning(
            "Anti-link delete_message failed for msg_id=%s in chat_id=%s (%s: %s).",
            msg_id,
            chat_id,
            type(exc).__name__,
            exc,
        )

    if deleted:
        try:
            warn_msg = await bot.send_message(
                chat_id=chat_id,
                text=ANTI_LINK_WARNING_TEXT,
            )
            warn_id = int(getattr(warn_msg, "message_id", 0) or 0)
            _schedule_warning_delete(bot, chat_id, warn_id, warning_delete_seconds)
        except Exception as exc:
            logger.warning(
                "Anti-link warning send failed in chat_id=%s (%s: %s).",
                chat_id,
                type(exc).__name__,
                exc,
            )

        target_log_ch = log_channel
        if target_log_ch is None and settings is not None:
            raw_log_id = int(getattr(settings, "log_channel_id", 0) or 0)
            if raw_log_id != 0:
                target_log_ch = LogChannelService(raw_log_id)
        if target_log_ch is not None and target_log_ch.enabled:
            alert = _format_log_alert(message, snippet=snippet, is_edited=is_edited)
            await target_log_ch.send(bot, alert)

    return True

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
