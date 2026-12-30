# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Callback handler gating Stream Online behind Premium Plan or Search Top-Up balance."""

from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.types import CallbackQuery

from config import Settings
from database.repositories import DatabaseRepositories
from keyboards.user_kb import stream_access_keyboard
from services.stream_links import build_watch_url, format_file_size, is_stream_eligible
from utils.security import escape_html

router = Router(name="user_stream")


def _build_locked_stream_text() -> str:
    return (
        "📺 <b>Stream Online (Members Only)</b>\n\n"
        "Online streaming works with the fast Go MTProto player (up to <b>4GB</b> files, "
        "no password required, PlayIt &amp; VLC support).\n\n"
        "To unlock <b>Stream Online</b>, activate either:\n"
        "• 💎 Any <b>Premium Plan</b>, or\n"
        "• ⚡ Any <b>Search Top-Up</b> pack\n\n"
        "Tap a button below to upgrade and stream instantly:"
    )


def _build_ready_stream_text(doc: dict) -> str:
    title = escape_html(str(doc.get("title") or doc.get("file_name") or "Video"))
    file_name = escape_html(str(doc.get("file_name") or ""))
    size_label = format_file_size(int(doc.get("file_size") or 0))
    return (
        f"📺 <b>Ready to Stream Online</b>\n\n"
        f"Title: <b>{title}</b>\n"
        f"File: <code>{file_name}</code>\n"
        f"Size: <b>{size_label}</b>\n\n"
        "Tap below to open the high-speed player (works up to 4GB, no password required):"
    )


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---


@router.callback_query(F.data.startswith("stream:"))
async def cb_stream_online(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
    is_admin: bool = False,
) -> None:
    """Re-verify paid status on tap and return either a signed stream link or upgrade prompt."""
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    user_id = int(callback.from_user.id)
    fp = (callback.data or "").split(":", 1)[1].strip()

    eligible = await is_stream_eligible(repos, settings, user_id, is_admin=is_admin)
    if not eligible:
        await callback.answer("Premium Plan or Search Top-Up required for Stream Online.", show_alert=False)
        await callback.message.answer(
            _build_locked_stream_text(),
            reply_markup=stream_access_keyboard(),
        )
        return

    doc = await repos.get_file_by_fingerprint(fp) if fp else None
    if not doc and fp and hasattr(repos, "db"):
        doc = await repos.db["files"].find_one({"fingerprint": {"$regex": f"^{re.escape(fp)}"}})
    if not doc:
        await callback.answer("File not found. Please request the file again.", show_alert=True)
        return

    watch_url = build_watch_url(settings, doc=doc, user_id=user_id)
    if not watch_url:
        await callback.answer(
            "Stream server is not configured yet. Please contact the admin.",
            show_alert=True,
        )
        return

    await callback.answer("Stream link ready!")
    await callback.message.answer(
        _build_ready_stream_text(doc),
        reply_markup=stream_access_keyboard(watch_url=watch_url),
    )


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
