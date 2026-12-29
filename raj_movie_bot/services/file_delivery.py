# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Shared movie/file delivery helper with delivery buttons and persistent auto-delete."""

from __future__ import annotations

import logging
from typing import Any, Callable

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from config import Settings
from core.remote_guard import resolve_operator_identity
from database.repositories import DatabaseRepositories
from keyboards.user_kb import file_delivery_keyboard
from services.auto_delete import append_auto_delete_notice, schedule_message_deletion
from utils.security import escape_html

logger = logging.getLogger(__name__)
Translator = Callable[..., str]


def build_file_caption(doc: dict[str, Any], *, auto_delete_minutes: int = 0) -> str:
    """Build polished HTML caption for a delivered movie/file with optional auto-delete notice."""
    year_val = doc.get("year")
    year_suffix = f" ({year_val})" if year_val else ""
    langs_list = doc.get("languages") or []
    lang_text = ", ".join(str(lang).title() for lang in langs_list)
    lang_suffix = f" · Languages: {escape_html(lang_text)}" if lang_text else ""
    caption = (
        f"<b>{escape_html(doc.get('title', 'Movie'))}</b>{year_suffix}\n"
        f"Quality: <b>{escape_html(doc.get('quality', 'Unknown'))}</b>{lang_suffix}\n"
        f"File: <code>{escape_html(doc.get('file_name', ''))}</code>"
    )
    return append_auto_delete_notice(caption, auto_delete_minutes)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def deliver_indexed_file(
    bot: Bot,
    *,
    chat_id: int,
    doc: dict[str, Any],
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
    fallback_message: Message | None = None,
) -> bool:
    """Send an indexed movie/file with Operator buttons and schedule persistent auto-delete."""
    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)
    delivery_kb = file_delivery_keyboard(
        movie_group=ident["movie_group"],
        update_channel=ident["update_channel"],
    )
    caption = build_file_caption(doc, auto_delete_minutes=settings.auto_delete_minutes)

    sent_msg: Any = None
    try:
        sent_msg = await bot.copy_message(
            chat_id=chat_id,
            from_chat_id=int(doc["channel_id"]),
            message_id=int(doc["message_id"]),
            caption=caption,
            reply_markup=delivery_kb,
        )
    except TelegramAPIError:
        try:
            if doc.get("media_type") == "video":
                sent_msg = await bot.send_video(
                    chat_id,
                    str(doc["file_id"]),
                    caption=caption,
                    reply_markup=delivery_kb,
                )
            else:
                sent_msg = await bot.send_document(
                    chat_id,
                    str(doc["file_id"]),
                    caption=caption,
                    reply_markup=delivery_kb,
                )
        except TelegramAPIError as exc:
            logger.warning("File delivery failed for fp=%s: %s", doc.get("fingerprint"), exc)
            if fallback_message is not None:
                await fallback_message.answer(t("file_not_found"))
            return False

    await repos.increment_file_access(str(doc["fingerprint"]))

    msg_id = int(getattr(sent_msg, "message_id", 0) or 0)
    if msg_id > 0 and settings.auto_delete_minutes > 0:
        try:
            await schedule_message_deletion(
                repos,
                chat_id=chat_id,
                message_id=msg_id,
                minutes=settings.auto_delete_minutes,
            )
        except Exception as exc:
            logger.warning(
                "Failed to persist auto-delete record (chat=%s msg=%s): %s",
                chat_id,
                msg_id,
                exc,
            )
    return True

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
