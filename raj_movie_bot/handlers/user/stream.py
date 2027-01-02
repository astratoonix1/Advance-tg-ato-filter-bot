# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Callback handler gating Stream Online behind Premium Plan or Search Top-Up balance."""

from __future__ import annotations

import re

from typing import Callable

from aiogram import F, Router
from aiogram.types import CallbackQuery

from config import Settings
from database.repositories import DatabaseRepositories
from keyboards.user_kb import stream_access_keyboard
from localization.manager import tr
from services.stream_links import (
    build_watch_url,
    consume_stream_quota,
    format_file_size,
    is_stream_eligible,
)
from utils.security import escape_html

router = Router(name="user_stream")
Translator = Callable[..., str]


STREAM_PREMIUM_REQUIRED_ALERT = (
    "📺 Watch Online aur Top-Up Credits sirf active Premium Plan ke saath hi kaam karte hain. "
    "Pehle /plans se Premium active ya renew karein."
)


def _build_locked_stream_text(*, exhausted: bool = False, t: Translator | None = None) -> str:
    if exhausted:
        return tr(t, "stream_locked_exhausted")
    return tr(t, "stream_locked_text")


def _build_ready_stream_text(
    doc: dict,
    *,
    quota_info: dict | None = None,
    t: Translator | None = None,
) -> str:
    title = escape_html(str(doc.get("title") or doc.get("file_name") or "Video"))
    file_name = escape_html(str(doc.get("file_name") or ""))
    size_label = format_file_size(int(doc.get("file_size") or 0))
    info = quota_info or {}
    source = str(info.get("source") or "")
    if source == "daily_quota":
        balance_line = tr(
            t,
            "stream_quota_daily",
            remaining=info.get("remaining", 0),
            daily_limit=info.get("daily_limit", 0),
        )
    elif source == "extra_searches":
        balance_line = tr(
            t,
            "stream_quota_extra",
            extra_searches=info.get("extra_searches", 0),
        )
    elif source == "admin" or info.get("unlimited"):
        balance_line = tr(t, "stream_quota_unlimited")
    else:
        balance_line = ""
    return tr(
        t,
        "stream_ready_text",
        title=title,
        file_name=file_name,
        size_label=size_label,
        balance_line=balance_line,
    )


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---


@router.callback_query(F.data.startswith("stream:"))
async def cb_stream_online(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
    is_admin: bool = False,
    stream_status_reason: str = "",
    t: Translator | None = None,
) -> None:
    """Re-verify paid status on tap and return either a signed stream link or upgrade prompt."""
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    user_id = int(callback.from_user.id)
    fp = (callback.data or "").split(":", 1)[1].strip()

    stream_enabled = True
    try:
        u_doc = await repos.get_user(user_id) if hasattr(repos, "get_user") and callable(repos.get_user) else None
        if isinstance(u_doc, dict) and "stream_online_enabled" in u_doc:
            stream_enabled = bool(u_doc.get("stream_online_enabled", True))
        elif hasattr(repos, "is_user_stream_online_enabled") and callable(repos.is_user_stream_online_enabled):
            s_val = await repos.is_user_stream_online_enabled(user_id)
            if isinstance(s_val, bool):
                stream_enabled = s_val
    except Exception:
        stream_enabled = True
    if not stream_enabled:
        await callback.answer("🔒 Online streaming is disabled for your account.", show_alert=True)
        return

    eligible = await is_stream_eligible(repos, settings, user_id, is_admin=is_admin)
    if not eligible:
        await callback.answer(STREAM_PREMIUM_REQUIRED_ALERT, show_alert=True)
        await callback.message.answer(
            STREAM_PREMIUM_REQUIRED_ALERT,
            reply_markup=stream_access_keyboard(is_premium_active=False, t=t),
        )
        return

    doc = await repos.get_file_by_fingerprint(fp) if fp else None
    if not doc and fp and hasattr(repos, "db"):
        doc = await repos.db["files"].find_one({"fingerprint": {"$regex": f"^{re.escape(fp)}"}})
    if not doc:
        await callback.answer(
            tr(t, "stream_file_not_found", "File not found. Please request the file again."),
            show_alert=True,
        )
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
                "<b>⚙️ 𝗦𝗧𝗥𝗘𝗔𝗠 𝗦𝗘𝗧𝗨𝗣 𝗜𝗡𝗖𝗢𝗠𝗣𝗟𝗘𝗧𝗘 (𝗔𝗗𝗠𝗜𝗡)</b>\n━━━━━━━━━━━━━━━━\n"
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
            tr(t, "stream_not_configured", "Stream server is not configured yet. Please contact the admin."),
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
            await callback.answer(
                tr(t, "stream_quota_error", "Unable to verify your quota right now. Please try again."),
                show_alert=True,
            )
            return
        if quota_info.get("source") == "locked":
            await callback.answer(STREAM_PREMIUM_REQUIRED_ALERT, show_alert=True)
            await callback.message.answer(
                STREAM_PREMIUM_REQUIRED_ALERT,
                reply_markup=stream_access_keyboard(is_premium_active=False, t=t),
            )
            return
        await callback.answer(
            tr(t, "stream_quota_exhausted_toast", "Quota exhausted for Stream Online."),
            show_alert=False,
        )
        exhausted_text = (
            f"{_build_locked_stream_text(exhausted=True, t=t)}\n\n"
            "⚡ Grab <b>Top-Up Credits</b> — never resets at midnight, works after daily quota &amp; for Watch Online!"
        )
        await callback.message.answer(
            exhausted_text,
            reply_markup=stream_access_keyboard(is_premium_active=True, t=t),
        )
        return

    await callback.answer(tr(t, "stream_ready_toast", "Stream link ready!"))
    await callback.message.answer(
        _build_ready_stream_text(doc, quota_info=quota_info, t=t),
        reply_markup=stream_access_keyboard(watch_url=watch_url, t=t),
    )


def _extract_watch_button_target(reply_markup: object) -> tuple[str, str]:
    """Read existing Watch Online / Stream Online URL or callback_data from a delivered file keyboard."""
    rows = getattr(reply_markup, "inline_keyboard", None) or []
    for row in rows:
        for btn in row:
            cb_data = str(getattr(btn, "callback_data", None) or "")
            url = str(getattr(btn, "url", None) or "")
            text = str(getattr(btn, "text", None) or "")
            if cb_data.startswith("stream:"):
                return "", cb_data
            if url and ("watch" in text.lower() or "stream" in text.lower()):
                return url, ""
    return "", ""


@router.callback_query(F.data.startswith("fmore:"))
async def cb_file_more_toggle(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
    t: Translator | None = None,
) -> None:
    """Toggle delivered file buttons between compact 3-button layout and expanded menu."""
    from aiogram.exceptions import TelegramAPIError
    from core.remote_guard import resolve_operator_identity
    from keyboards.user_kb import file_delivery_keyboard

    raw = str(callback.data or "")
    parts = raw.split(":", 2)
    action = parts[1] if len(parts) >= 2 else "open"
    tok = parts[2].strip() if len(parts) >= 3 else ""
    expand = action == "open"

    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)

    existing_markup = getattr(callback.message, "reply_markup", None) if callback.message else None
    stream_url, stream_callback = _extract_watch_button_target(existing_markup)
    if not stream_url and not stream_callback and tok:
        stream_callback = f"stream:{tok}"

    from utils.vip import is_user_vip

    uid = int(getattr(getattr(callback, "from_user", None), "id", 0) or 0)
    stream_enabled = True
    try:
        u_doc = await repos.get_user(uid) if uid > 0 and hasattr(repos, "get_user") and callable(repos.get_user) else None
        if isinstance(u_doc, dict) and "stream_online_enabled" in u_doc:
            stream_enabled = bool(u_doc.get("stream_online_enabled", True))
    except Exception:
        stream_enabled = True
    if not stream_enabled:
        stream_url = ""
        stream_callback = ""
    vip = await is_user_vip(repos, uid)
    new_kb = file_delivery_keyboard(
        movie_group=ident["movie_group"],
        update_channel=ident["update_channel"],
        stream_url=stream_url,
        stream_callback=stream_callback,
        file_token=tok,
        expanded=expand,
        is_vip=vip,
        t=t,
    )
    if callback.message and hasattr(callback.message, "edit_reply_markup"):
        try:
            await callback.message.edit_reply_markup(reply_markup=new_kb)
        except TelegramAPIError as exc:
            if "message is not modified" not in str(exc).lower():
                pass
    await callback.answer()


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
