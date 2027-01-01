# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Shared Private-Chat movie/file delivery helper with delivery buttons and persistent auto-delete."""

from __future__ import annotations

import logging
from typing import Any, Callable

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError
from aiogram.types import Message

from config import Settings
from core.remote_guard import resolve_operator_identity
from database.repositories import DatabaseRepositories
from keyboards.user_kb import file_delivery_keyboard
from services.auto_delete import append_auto_delete_notice, schedule_message_deletion
from services.stream_links import build_watch_url
from utils.content_protect import get_protect_content_enabled
from utils.pagination import build_callback_data
from utils.security import escape_html
from utils.telegram_ui import react_with_like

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
        f"<b>🎬 {escape_html(doc.get('title', 'Movie'))}</b>{year_suffix}\n"
        "━━━━━━━━━━━━━━━━\n"
        f"▸ <b>Quality:</b> {escape_html(doc.get('quality', 'Unknown'))}{lang_suffix}\n"
        f"▸ <b>File:</b> <code>{escape_html(doc.get('file_name', ''))}</code>"
    )
    return append_auto_delete_notice(caption, auto_delete_minutes)


async def resolve_auto_delete_minutes(
    repos: DatabaseRepositories,
    settings: Settings,
    user_id: int,
    *,
    is_privileged: bool = False,
) -> int:
    """Return delivered-file auto-delete minutes: 3 min for Free, 220 min for Premium/Admin."""
    free_minutes = max(0, int(getattr(settings, "auto_delete_minutes", 3) or 0))
    if free_minutes <= 0:
        return 0
    premium_minutes = int(getattr(settings, "premium_auto_delete_minutes", 220) or 0)
    if premium_minutes <= 0:
        return free_minutes
    if is_privileged:
        return premium_minutes
    try:
        prem = await repos.get_premium(int(user_id)) if hasattr(repos, "get_premium") else None
        if prem:
            return premium_minutes
    except Exception as exc:
        logger.debug("Auto-delete tier check failed for user=%s: %s", user_id, type(exc).__name__)
    return free_minutes


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def send_file_to_pm(
    bot: Bot,
    *,
    user_id: int,
    doc: dict[str, Any],
    settings: Settings,
    repos: DatabaseRepositories,
) -> dict[str, Any]:
    """Deliver an indexed movie/file strictly to a user's Private Chat (PM).

    Returns {"ok": bool, "reason": "sent" | "forbidden" | "failed", "message_id": int}.
    Never dumps movie files into groups or leaks raw API errors.
    """
    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)
    target_uid = int(user_id)
    stream_url = ""
    stream_callback = ""
    fp = str(doc.get("fingerprint") or "").strip()[:56]
    owner_id = int(getattr(settings, "owner_id", 0) or 0)
    all_admins = {int(aid) for aid in (getattr(settings, "all_admin_ids", ()) or ())}
    is_privileged = (owner_id > 0 and target_uid == owner_id) or target_uid in all_admins
    if is_privileged:
        stream_url = build_watch_url(settings, doc=doc, user_id=target_uid)
    if not stream_url and fp:
        stream_callback = build_callback_data("stream", fp)

    delivery_kb = file_delivery_keyboard(
        movie_group=ident["movie_group"],
        update_channel=ident["update_channel"],
        stream_url=stream_url,
        stream_callback=stream_callback,
    )
    auto_delete_minutes = await resolve_auto_delete_minutes(
        repos,
        settings,
        target_uid,
        is_privileged=is_privileged,
    )
    caption = build_file_caption(doc, auto_delete_minutes=auto_delete_minutes)

    extra_protect = {"protect_content": True} if get_protect_content_enabled() else {}
    sent_msg: Any = None
    try:
        sent_msg = await bot.copy_message(
            chat_id=target_uid,
            from_chat_id=int(doc["channel_id"]),
            message_id=int(doc["message_id"]),
            caption=caption,
            reply_markup=delivery_kb,
            **extra_protect,
        )
    except TelegramForbiddenError:
        logger.info("PM delivery blocked (user=%s has not started bot in PM).", target_uid)
        return {"ok": False, "reason": "forbidden", "message_id": 0}
    except TelegramAPIError:
        try:
            if doc.get("media_type") == "video":
                sent_msg = await bot.send_video(
                    target_uid,
                    str(doc["file_id"]),
                    caption=caption,
                    reply_markup=delivery_kb,
                    **extra_protect,
                )
            else:
                sent_msg = await bot.send_document(
                    target_uid,
                    str(doc["file_id"]),
                    caption=caption,
                    reply_markup=delivery_kb,
                    **extra_protect,
                )
        except TelegramForbiddenError:
            logger.info("PM fallback delivery blocked (user=%s has not started bot in PM).", target_uid)
            return {"ok": False, "reason": "forbidden", "message_id": 0}
        except TelegramAPIError as exc:
            logger.warning("PM file delivery failed for fp=%s: %s", doc.get("fingerprint"), type(exc).__name__)
            return {"ok": False, "reason": "failed", "message_id": 0}

    await repos.increment_file_access(str(doc["fingerprint"]))

    msg_id = int(getattr(sent_msg, "message_id", 0) or 0)
    if msg_id > 0:
        await react_with_like(bot, target_uid, msg_id)
    if msg_id > 0 and auto_delete_minutes > 0:
        try:
            await schedule_message_deletion(
                repos,
                chat_id=target_uid,
                message_id=msg_id,
                minutes=auto_delete_minutes,
            )
        except Exception as exc:
            logger.warning(
                "Failed to persist auto-delete record (chat=%s msg=%s): %s",
                target_uid,
                msg_id,
                type(exc).__name__,
            )
    return {"ok": True, "reason": "sent", "message_id": msg_id}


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
    """Backward-compatible wrapper delivering strictly to PM (chat_id should be user_id)."""
    res = await send_file_to_pm(
        bot,
        user_id=chat_id,
        doc=doc,
        settings=settings,
        repos=repos,
    )
    if not res["ok"] and res["reason"] == "failed" and fallback_message is not None:
        try:
            await fallback_message.answer(t("file_not_found"))
        except TelegramAPIError:
            pass
    return bool(res["ok"])

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
