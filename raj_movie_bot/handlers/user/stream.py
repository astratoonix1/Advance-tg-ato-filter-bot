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
from services.stream_links import (
    build_watch_url,
    consume_stream_quota,
    format_file_size,
    is_stream_eligible,
)
from utils.security import escape_html

router = Router(name="user_stream")


def _build_locked_stream_text(*, exhausted: bool = False) -> str:
    if exhausted:
        return (
            "📺 <b>Stream Online Quota Exhausted</b>\n\n"
            "You have used all your available quota/balance for today.\n"
            "Each stream counts as <b>1 quota use</b> (resets at 12:00 AM IST for Premium plans).\n\n"
            "Upgrade to a higher Premium Plan or add a Search Top-Up pack to keep streaming:"
        )
    return (
        "📺 <b>Stream Online (Premium / Top-Up Only)</b>\n\n"
        "Online streaming works with the fast Go MTProto player (up to <b>4GB</b> files, "
        "no password required, PlayIt &amp; VLC support).\n\n"
        "• <b>Not available for Free users.</b>\n"
        "• Included with 💎 <b>Premium Plans</b> (uses your daily quota — 1 stream = 1 quota).\n"
        "• Included with ⚡ <b>Search Top-Up</b> packs (uses 1 extra balance per stream).\n\n"
        "Tap a button below to upgrade and stream instantly:"
    )


def _build_ready_stream_text(doc: dict, *, quota_info: dict | None = None) -> str:
    title = escape_html(str(doc.get("title") or doc.get("file_name") or "Video"))
    file_name = escape_html(str(doc.get("file_name") or ""))
    size_label = format_file_size(int(doc.get("file_size") or 0))
    info = quota_info or {}
    source = str(info.get("source") or "")
    if source == "daily_quota":
        balance_line = (
            f"Daily Quota Remaining: <b>{info.get('remaining', 0)} / {info.get('daily_limit', 0)}</b> "
            "(1 quota used)\n"
        )
    elif source == "extra_searches":
        balance_line = (
            f"Extra Top-Up Balance: <b>{info.get('extra_searches', 0)}</b> searches left "
            "(1 balance used)\n"
        )
    elif source == "admin" or info.get("unlimited"):
        balance_line = "Quota Remaining: <b>Unlimited</b>\n"
    else:
        balance_line = ""
    return (
        f"📺 <b>Ready to Stream Online</b>\n\n"
        f"Title: <b>{title}</b>\n"
        f"File: <code>{file_name}</code>\n"
        f"Size: <b>{size_label}</b>\n"
        f"{balance_line}\n"
        "Tap below to open the high-speed player (works up to 4GB, no password required):"
    )


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---


@router.callback_query(F.data.startswith("stream:"))
async def cb_stream_online(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
    is_admin: bool = False,
    stream_status_reason: str = "",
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
        owner_id = int(getattr(settings, "owner_id", 0) or 0)
        all_admins = {int(aid) for aid in (getattr(settings, "all_admin_ids", ()) or ())}
        if is_admin or (owner_id > 0 and user_id == owner_id) or user_id in all_admins:
            reason = str(stream_status_reason or "").strip()
            missing: list[str] = []
            if not str(getattr(settings, "stream_base_url", "") or "").strip():
                missing.append("STREAM_BASE_URL")
            if not str(getattr(settings, "stream_secret", "") or "").strip():
                if int(getattr(settings, "api_id", 0) or 0) <= 0:
                    missing.append("API_ID")
                if not str(getattr(settings, "api_hash", "") or "").strip():
                    missing.append("API_HASH")
                if int(getattr(settings, "api_id", 0) or 0) > 0 and str(getattr(settings, "api_hash", "") or "").strip():
                    missing.append("STREAM_SECRET (16+ chars)")
            missing_text = ", ".join(missing) if missing else "STREAM_BASE_URL / API_ID / API_HASH"
            reason_line = f"Sidecar reason: <code>{escape_html(reason)}</code>\n" if reason else ""
            docker_tip = (
                "\n⚠️ <b>Tip:</b> Go binary (<code>stream_server/raj</code>) missing — "
                "deploy on Render/Koyeb/Railway using <b>Docker runtime</b> (not Python runtime), "
                "then redeploy.\n"
                if "binary" in reason.lower()
                else ""
            )
            await callback.answer("Stream setup incomplete.", show_alert=False)
            await callback.message.answer(
                "⚙️ <b>Stream Online Setup Incomplete (Admin Only)</b>\n\n"
                f"{reason_line}"
                f"Missing env var(s): <code>{escape_html(missing_text)}</code>\n"
                f"{docker_tip}\n"
                "Single-container deploy (Render / Koyeb / Railway / Docker): "
                "set <code>API_ID</code> and <code>API_HASH</code> from my.telegram.org "
                "and redeploy — the built-in Go stream engine starts automatically!\n"
                "External Go server: set <code>STREAM_BASE_URL</code> and <code>STREAM_SECRET</code> (16+ chars).",
            )
            return
        await callback.answer(
            "Stream server is not configured yet. Please contact the admin.",
            show_alert=True,
        )
        return

    allowed_quota, quota_info = await consume_stream_quota(
        repos,
        settings,
        user_id,
        is_admin=is_admin,
    )
    if not allowed_quota:
        if quota_info.get("source") == "error":
            await callback.answer("Unable to verify your quota right now. Please try again.", show_alert=True)
            return
        await callback.answer("Quota exhausted for Stream Online.", show_alert=False)
        await callback.message.answer(
            _build_locked_stream_text(exhausted=True),
            reply_markup=stream_access_keyboard(),
        )
        return

    await callback.answer("Stream link ready!")
    await callback.message.answer(
        _build_ready_stream_text(doc, quota_info=quota_info),
        reply_markup=stream_access_keyboard(watch_url=watch_url),
    )


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
