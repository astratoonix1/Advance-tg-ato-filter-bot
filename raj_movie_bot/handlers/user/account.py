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
from services.premium import QUOTA_ERROR_TEXT, QUOTA_RESET_NOTE, PremiumService, format_quota_exceeded_text
from utils.security import escape_html
from utils.telegram_ui import safe_edit_or_send
from utils.time_utils import format_datetime

router = Router(name="user_account")
Translator = Callable[..., str]
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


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
    tier = await premium.get_user_tier_info(user_id, is_admin=is_admin)
    expiry = format_datetime(tier["expires_at"]) if tier["expires_at"] else "N/A"
    uname = f"@{escape_html(username)}" if username else tr(t, "account_not_set", "Not set")
    reset_line = tr(t, "account_quota_resets", "• Quota Resets: <b>{reset_note}</b>", reset_note=tier.get("reset_note", QUOTA_RESET_NOTE))
    if tier["tier"] == "admin":
        stream_line = tr(t, "account_stream_admin", "• Stream Online: <b>Unlimited (Admin)</b>")
    elif tier["tier"] == "premium":
        stream_line = tr(
            t,
            "account_stream_premium",
            "• Stream Online: <b>Included</b> (up to {limit}/day · uses daily quota)",
            limit=tier["daily_limit"],
        )
    elif int(tier.get("extra_searches", 0) or 0) > 0:
        stream_line = tr(
            t,
            "account_stream_topup",
            "• Stream Online: <b>Included</b> (uses Top-Up balance: {balance} left)",
            balance=tier["extra_searches"],
        )
    else:
        stream_line = tr(t, "account_stream_locked", "• Stream Online: <b>Locked</b> (Premium / Top-Up only)")
    return "\n".join(
        [
            tr(t, "account_title", "<b>My Account</b>\n"),
            tr(t, "account_name", "• Name: <b>{name}</b>", name=escape_html(first_name)),
            tr(t, "account_username", "• Username: {username}", username=uname),
            tr(t, "account_user_id", "• User ID: <code>{user_id}</code>", user_id=user_id),
            tr(t, "account_plan_tier", "• Plan Tier: <b>{badge}</b>", badge=tier["badge"]),
            tr(t, "account_used_today", "• Used Today: <b>{used} / {limit}</b>", used=tier["used_today"], limit=tier["daily_limit"]),
            tr(t, "account_remaining", "• Remaining: <b>{remaining}</b>", remaining=tier["remaining"]),
            tr(t, "account_extra_balance", "• Extra Top-Up Balance: <b>{balance}</b> searches", balance=tier.get("extra_searches", 0)),
            stream_line,
            reset_line,
            tr(t, "account_premium_expiry", "• Premium Expiry: <b>{expiry}</b>", expiry=expiry),
            tr(t, "account_language", "• Language: <b>{lang}</b>", lang=SUPPORTED_LANGUAGES.get(lang, "English")),
        ]
    )


@router.message(Command("account"))
async def cmd_account(
    message: Message,
    premium: PremiumService,
    user_lang: str,
    t: Translator,
    is_admin: bool = False,
) -> None:
    user = message.from_user
    text = await _build_account_text(
        user.id,
        user.first_name or "User",
        user.username or "",
        user_lang,
        premium,
        is_admin=is_admin,
        t=t,
    )
    await message.answer(text, reply_markup=account_menu_keyboard(t), link_preview_options=_NO_PREVIEW)


@router.callback_query(F.data == "menu:account")
async def cb_account(
    callback: CallbackQuery,
    premium: PremiumService,
    user_lang: str,
    t: Translator,
    is_admin: bool = False,
) -> None:
    user = callback.from_user
    text = await _build_account_text(
        user.id,
        user.first_name or "User",
        user.username or "",
        user_lang,
        premium,
        is_admin=is_admin,
        t=t,
    )
    await safe_edit_or_send(callback, text, reply_markup=account_menu_keyboard(t))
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
    allowed, tier_info = await premium.check_search_allowed(
        callback.from_user.id,
        is_admin=is_admin,
        handler="cb_history",
    )
    if not allowed:
        if tier_info.get("error"):
            await safe_edit_or_send(callback, tr(t, "quota_error_text", QUOTA_ERROR_TEXT))
            await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=True)
            return
        await safe_edit_or_send(
            callback,
            format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=False, t=t),
        )
        await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=True)
        return
    items = await repos.get_user_history(callback.from_user.id, limit=int(tier_info["history_limit"]))
    text, has_items = _format_history(items, t)
    await safe_edit_or_send(callback, text, reply_markup=history_keyboard(t, has_items=has_items))
    await callback.answer()


@router.callback_query(F.data == "hist:clear")
async def cb_clear_history(callback: CallbackQuery, repos: DatabaseRepositories, t: Translator) -> None:
    removed = await repos.clear_user_history(callback.from_user.id)
    await callback.answer(t("history_cleared", count=removed), show_alert=True)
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
    await safe_edit_or_send(callback, t("language_prompt"), reply_markup=language_keyboard(user_lang, t))
    await callback.answer()


@router.callback_query(F.data.startswith("lang:"))
async def cb_select_language(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    i18n: LocalizationManager,
    t: Translator | None = None,
) -> None:
    code = (callback.data or "").split(":", 1)[1].strip().lower()
    if code not in SUPPORTED_LANGUAGES:
        await callback.answer(tr(t, "lang_unsupported", "Unsupported language."), show_alert=True)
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
        "<b>User Settings</b>\n\n"
        "• Current Language: <b>{lang}</b>\n"
        "• Select a language below to update menus and alerts.",
        lang=SUPPORTED_LANGUAGES.get(user_lang, "English"),
    )
    await message.answer(text, reply_markup=language_keyboard(user_lang, t), link_preview_options=_NO_PREVIEW)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
