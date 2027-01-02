# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""User account (live IST quota), search history, language picker, and settings handlers."""

from __future__ import annotations

from typing import Callable

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, LinkPreviewOptions, Message

from database.repositories import DatabaseRepositories
from keyboards.user_kb import (
    account_menu_keyboard,
    history_keyboard,
    language_keyboard,
    quota_exceeded_keyboard,
)
from localization.manager import SUPPORTED_LANGUAGES, LocalizationManager, tr
from services.auto_delete import START_IDLE_RESET_SECONDS, reset_if_sliding_active
from services.premium import (
    QUOTA_ERROR_TEXT,
    QUOTA_RESET_NOTE,
    PremiumService,
    format_quota_exceeded_text,
    is_tier_premium_active,
)
from services.stream_links import resolve_stream_access_from_tier
from utils.fonts import cancel_font_animation
from utils.security import escape_html
from utils.telegram_ui import safe_edit_or_send
from utils.time_utils import ensure_utc, format_datetime, format_duration, utc_now

router = Router(name="user_account")
Translator = Callable[..., str]
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


def _cancel_callback_font_animation(callback: CallbackQuery) -> None:
    msg = getattr(callback, "message", None)
    if msg is None:
        return
    cid = getattr(getattr(msg, "chat", None), "id", None)
    mid = getattr(msg, "message_id", None)
    if (
        isinstance(cid, int)
        and not isinstance(cid, bool)
        and isinstance(mid, int)
        and not isinstance(mid, bool)
    ):
        cancel_font_animation(cid, mid)


def _build_progress_bar(used: int, limit: int, width: int = 10) -> str:
    """Render a compact Unicode progress bar showing remaining credits ratio."""
    safe_limit = max(1, int(limit or 0))
    safe_used = max(0, min(int(used or 0), safe_limit))
    ratio = safe_used / safe_limit
    filled = int(round(ratio * width))
    filled = max(0, min(width, filled))
    return ("▓" * filled) + ("░" * (width - filled))


def _localized_plan_name(tier: dict, t: Translator | None) -> str:
    plan_id = str(tier.get("plan_id") or "free").strip()
    if tier.get("is_trial"):
        return tr(t, "plan_name_free_trial", "Free Trial")
    if tier.get("tier") == "admin":
        return tr(t, "plan_name_admin", "Admin — Unlimited")
    if tier.get("tier") == "free":
        return tr(t, "plan_name_free", "Free Plan")
    known_key = f"plan_name_{plan_id}"
    fallback_name = str(tier.get("plan_name") or "Premium Plan")
    if plan_id in ("plan_7d", "plan_30d", "plan_90d", "plan_180d", "plan_365d"):
        return tr(t, known_key, fallback_name)
    return escape_html(fallback_name)


def _compute_time_left_str(tier: dict) -> str:
    raw_secs = tier.get("time_left_seconds")
    if raw_secs is not None:
        return format_duration(max(0, int(raw_secs)))
    expires_at = ensure_utc(tier.get("expires_at"))
    if expires_at is not None:
        secs = max(0, int((expires_at - utc_now()).total_seconds()))
        return format_duration(secs)
    return "N/A"


async def _build_account_text(
    user_id: int,
    first_name: str,
    username: str,
    lang: str,
    premium: PremiumService,
    *,
    is_admin: bool = False,
    t: Translator | None = None,
) -> str:
    del username
    tier = await premium.get_user_tier_info(user_id, is_admin=is_admin)
    tier_kind = str(tier.get("tier") or "free")
    is_trial = bool(tier.get("is_trial", False))
    used = max(0, int(tier.get("used_today") or 0))
    limit = max(0, int(tier.get("daily_limit") or 0))
    remaining = max(0, int(tier.get("remaining") or 0))
    extra = max(0, int(tier.get("extra_searches") or 0))
    bonus = max(0, int(tier.get("bonus_credits") or 0))
    total_extra = extra + bonus
    reset_note = str(tier.get("reset_note") or QUOTA_RESET_NOTE)
    plan_label = _localized_plan_name(tier, t)
    lang_label = SUPPORTED_LANGUAGES.get(lang, "English")

    lines: list[str] = [
        tr(t, "profile_title", "<b>👤 My Profile</b>"),
        "",
        tr(t, "profile_section_user", "<b>User Details</b>"),
        tr(t, "profile_name", "▸ Name: <b>{name}</b>", name=escape_html(first_name)),
        tr(t, "profile_id", "▸ User ID: <code>{user_id}</code>", user_id=user_id),
        tr(t, "profile_lang", "▸ Language: <b>{lang}</b>", lang=lang_label),
        "",
        tr(t, "profile_section_credits", "<b>⚡ Credits Status</b>"),
    ]

    if tier_kind == "admin":
        lines.append(tr(t, "profile_credits_admin", "▸ Credits: <b>Unlimited</b> (Admin)"))
        lines.append(tr(t, "profile_credits_admin_spent", "▸ Credits Spent Today: <b>{spent}</b>", spent=used))
    else:
        bar = _build_progress_bar(used, limit)
        lines.append(tr(t, "profile_credits_bar", "<code>{bar}</code> <b>{used}/{limit}</b>", bar=bar, used=used, limit=limit))
        lines.append(tr(t, "profile_credits_summary", "⚡ Remaining: <b>{remaining}</b> | Spent: <b>{spent}</b>", remaining=remaining, spent=used))
        if total_extra > 0:
            lines.append(tr(t, "profile_credits_extra", "🎁 Bonus / Top-Up Credits: <b>{extra}</b>", extra=total_extra))

    lines.extend(["", tr(t, "profile_section_plan", "<b>💎 Plan Status</b>")])

    stream_access = resolve_stream_access_from_tier(tier)
    stream_mode = str(stream_access["mode"])

    def _stream_status_line() -> str:
        if stream_mode == "topup":
            return tr(t, "profile_stream_topup", "▸ Stream Online: <b>Unlocked</b> ({extra} bonus credits)", extra=extra)
        if stream_access["allowed"]:
            return tr(t, "profile_stream_unlocked", "▸ Stream Online: <b>Unlocked</b> 📺")
        return tr(t, "profile_stream_locked", "▸ Stream Online: <b>Locked</b> (Premium / Top-Up)")

    if tier_kind == "admin":
        lines.append(tr(t, "profile_plan_name", "▸ Plan: <b>{plan_name}</b>", plan_name=plan_label))
        lines.append(tr(t, "profile_plan_status_admin", "▸ Status: <b>Admin — Unlimited Credits</b> 🛡"))
        lines.append(_stream_status_line())
    elif tier_kind == "premium" and is_trial:
        expiry = format_datetime(tier.get("expires_at")) if tier.get("expires_at") else "N/A"
        time_left = _compute_time_left_str(tier)
        lines.append(tr(t, "profile_plan_name", "▸ Plan: <b>{plan_name}</b>", plan_name=plan_label))
        lines.append(tr(t, "profile_plan_status_trial", "▸ Status: <b>🎁 Free Trial Active</b>"))
        lines.append(tr(t, "profile_plan_time_left", "▸ Time Left: <b>{time_left}</b>", time_left=time_left))
        lines.append(tr(t, "profile_plan_expiry", "▸ Expiry: <b>{expiry}</b>", expiry=expiry))
        lines.append(_stream_status_line())
    elif tier_kind == "premium":
        expiry = format_datetime(tier.get("expires_at")) if tier.get("expires_at") else "N/A"
        time_left = _compute_time_left_str(tier)
        lines.append(tr(t, "profile_plan_name", "▸ Plan: <b>{plan_name}</b>", plan_name=plan_label))
        lines.append(tr(t, "profile_plan_status_active", "▸ Status: <b>Active</b> ✅"))
        lines.append(tr(t, "profile_plan_expiry", "▸ Expiry: <b>{expiry}</b>", expiry=expiry))
        lines.append(tr(t, "profile_plan_time_left", "▸ Time Left: <b>{time_left}</b>", time_left=time_left))
        lines.append(_stream_status_line())
    else:
        exhausted = remaining == 0 and extra == 0
        lines.append(tr(t, "profile_plan_name", "▸ Plan: <b>{plan_name}</b>", plan_name=plan_label))
        if exhausted:
            lines.append(tr(t, "profile_plan_status_exhausted", "▸ Status: <b>Daily Quota Exhausted</b> ⛔"))
        else:
            lines.append(tr(t, "profile_plan_status_free", "▸ Status: <b>Free Plan</b>"))
        lines.append(tr(t, "profile_plan_reset_note", "▸ Daily Credits Reset: <b>{reset_note}</b>", reset_note=reset_note))
        lines.append(_stream_status_line())
        if exhausted:
            lines.append("")
            lines.append(
                tr(
                    t,
                    "profile_exhausted_notice",
                    "<i>Your free daily quota has been exhausted. Please come back tomorrow or purchase credits/upgrade to continue.</i>",
                )
            )

    result = "\n".join(lines)
    from utils.vip import is_user_vip, wrap_vip_royal_ui

    repos = getattr(premium, "_repos", None) or getattr(premium, "repos", None)
    if await is_user_vip(repos, user_id):
        return wrap_vip_royal_ui(result)
    return result


@router.message(Command("account"))
async def cmd_account(
    message: Message,
    premium: PremiumService,
    user_lang: str,
    t: Translator,
    is_admin: bool = False,
) -> None:
    user = message.from_user
    if hasattr(premium, "maybe_activate_free_trial"):
        try:
            await premium.maybe_activate_free_trial(user.id, is_admin=is_admin)
        except Exception:
            pass
    text = await _build_account_text(
        user.id,
        user.first_name or "User",
        user.username or "",
        user_lang,
        premium,
        is_admin=is_admin,
        t=t,
    )
    tier_info = await premium.get_user_tier_info(user.id, is_admin=is_admin)
    await message.answer(
        text,
        reply_markup=account_menu_keyboard(t, is_premium_active=is_tier_premium_active(tier_info)),
        link_preview_options=_NO_PREVIEW,
    )


@router.callback_query(F.data == "menu:account")
async def cb_account(
    callback: CallbackQuery,
    premium: PremiumService,
    user_lang: str,
    t: Translator,
    is_admin: bool = False,
) -> None:
    _cancel_callback_font_animation(callback)
    user = callback.from_user
    if hasattr(premium, "maybe_activate_free_trial"):
        try:
            await premium.maybe_activate_free_trial(user.id, is_admin=is_admin)
        except Exception:
            pass
    text = await _build_account_text(
        user.id,
        user.first_name or "User",
        user.username or "",
        user_lang,
        premium,
        is_admin=is_admin,
        t=t,
    )
    tier_info = await premium.get_user_tier_info(user.id, is_admin=is_admin)
    reset_if_sliding_active(callback, delay_seconds=START_IDLE_RESET_SECONDS)
    await safe_edit_or_send(
        callback,
        text,
        reply_markup=account_menu_keyboard(t, is_premium_active=is_tier_premium_active(tier_info)),
    )
    await callback.answer()


@router.message(Command("history"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cmd_history(
    message: Message,
    repos: DatabaseRepositories,
    premium: PremiumService,
    t: Translator,
    is_admin: bool = False,
) -> None:
    allowed, tier_info = await premium.check_search_allowed(
        message.from_user.id,
        is_admin=is_admin,
        handler="cmd_history",
    )
    if not allowed:
        if tier_info.get("error"):
            await message.answer(tr(t, "quota_error_text", QUOTA_ERROR_TEXT), link_preview_options=_NO_PREVIEW)
            return
        await message.answer(
            format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=getattr(message.chat, "type", "") in ("group", "supergroup"), t=t),
            link_preview_options=_NO_PREVIEW,
        )
        return
    items = await repos.get_user_history(message.from_user.id, limit=int(tier_info["history_limit"]))
    text, has_items = _format_history(items, t)
    await message.answer(text, reply_markup=history_keyboard(t, has_items=has_items), link_preview_options=_NO_PREVIEW)


@router.callback_query(F.data == "menu:history")
async def cb_history(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    premium: PremiumService,
    t: Translator,
    is_admin: bool = False,
) -> None:
    _cancel_callback_font_animation(callback)
    allowed, tier_info = await premium.check_search_allowed(
        callback.from_user.id,
        is_admin=is_admin,
        handler="cb_history",
    )
    if not allowed:
        if tier_info.get("error"):
            await safe_edit_or_send(callback, tr(t, "quota_error_text", QUOTA_ERROR_TEXT))
            await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=False)
            return
        await safe_edit_or_send(
            callback,
            format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=False, t=t),
        )
        await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=False)
        return
    items = await repos.get_user_history(callback.from_user.id, limit=int(tier_info["history_limit"]))
    text, has_items = _format_history(items, t)
    await safe_edit_or_send(callback, text, reply_markup=history_keyboard(t, has_items=has_items))
    await callback.answer()


@router.callback_query(F.data == "hist:clear")
async def cb_clear_history(callback: CallbackQuery, repos: DatabaseRepositories, t: Translator) -> None:
    _cancel_callback_font_animation(callback)
    removed = await repos.clear_user_history(callback.from_user.id)
    await callback.answer(t("history_cleared", count=removed), show_alert=False)
    await safe_edit_or_send(callback, t("history_empty"), reply_markup=history_keyboard(t, has_items=False))


def _format_history(items: list[dict], t: Translator) -> tuple[str, bool]:
    if not items:
        return t("history_empty"), False
    lines = [tr(t, "history_header", "<b>Search History</b>\n")]
    for idx, entry in enumerate(items[:20], start=1):
        q = escape_html(entry.get("query", ""))
        cnt = int(entry.get("results_count", 0))
        lines.append(tr(t, "history_entry", "{idx}. <code>{query}</code> · {count} results", idx=idx, query=q, count=cnt))
    return "\n".join(lines), True


@router.message(Command("language"))
async def cmd_language(message: Message, user_lang: str, t: Translator) -> None:
    await message.answer(t("language_prompt"), reply_markup=language_keyboard(user_lang, t), link_preview_options=_NO_PREVIEW)


@router.callback_query(F.data == "menu:language")
async def cb_language_menu(callback: CallbackQuery, user_lang: str, t: Translator) -> None:
    _cancel_callback_font_animation(callback)
    await safe_edit_or_send(callback, t("language_prompt"), reply_markup=language_keyboard(user_lang, t))
    await callback.answer()


@router.callback_query(F.data.startswith("lang:"))
async def cb_select_language(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    i18n: LocalizationManager,
    t: Translator | None = None,
) -> None:
    _cancel_callback_font_animation(callback)
    code = (callback.data or "").split(":", 1)[1].strip().lower()
    if code not in SUPPORTED_LANGUAGES:
        await callback.answer(tr(t, "lang_unsupported", "Unsupported language."), show_alert=False)
        return
    await repos.set_user_language(callback.from_user.id, code)
    new_t = lambda _k, /, **kw: i18n.translate(code, _k, **kw)
    msg = i18n.translate(code, "language_selected", lang=SUPPORTED_LANGUAGES[code])
    await callback.answer(SUPPORTED_LANGUAGES[code])
    await safe_edit_or_send(callback, msg, reply_markup=language_keyboard(code, new_t))


@router.message(Command("settings"))
async def cmd_settings(message: Message, user_lang: str, t: Translator) -> None:
    text = tr(
        t,
        "settings_text",
        "<b>⚙️ 𝗨𝗦𝗘𝗥 𝗦𝗘𝗧𝗧𝗜𝗡𝗚𝗦</b>\n━━━━━━━━━━━━━━━━\n"
        "▸ Current Language: <b>{lang}</b>\n"
        "▸ Select a language below to update menus and alerts.",
        lang=SUPPORTED_LANGUAGES.get(user_lang, "English"),
    )
    await message.answer(text, reply_markup=language_keyboard(user_lang, t), link_preview_options=_NO_PREVIEW)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
