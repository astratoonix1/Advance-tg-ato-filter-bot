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
from localization.manager import SUPPORTED_LANGUAGES, LocalizationManager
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
) -> str:
    tier = await premium.get_user_tier_info(user_id, is_admin=is_admin)
    expiry = format_datetime(tier["expires_at"]) if tier["expires_at"] else "N/A"
    uname = f"@{escape_html(username)}" if username else "Not set"
    reset_line = f"• Quota Resets: <b>{tier.get('reset_note', QUOTA_RESET_NOTE)}</b>\n"
    return (
        f"<b>My Account</b>\n\n"
        f"• Name: <b>{escape_html(first_name)}</b>\n"
        f"• Username: {uname}\n"
        f"• User ID: <code>{user_id}</code>\n"
        f"• Plan Tier: <b>{tier['badge']}</b>\n"
        f"• Used Today: <b>{tier['used_today']} / {tier['daily_limit']}</b>\n"
        f"• Remaining: <b>{tier['remaining']}</b>\n"
        f"{reset_line}"
        f"• Premium Expiry: <b>{expiry}</b>\n"
        f"• Language: <b>{SUPPORTED_LANGUAGES.get(lang, 'English')}</b>"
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
    allowed, tier_info = await premium.check_search_allowed(
        user.id,
        is_admin=is_admin,
        handler="cmd_account",
    )
    if not allowed:
        if tier_info.get("error"):
            await message.answer(QUOTA_ERROR_TEXT, link_preview_options=_NO_PREVIEW)
            return
        await message.answer(
            format_quota_exceeded_text(tier_info["daily_limit"]),
            reply_markup=quota_exceeded_keyboard(is_group=getattr(message.chat, "type", "") in ("group", "supergroup")),
            link_preview_options=_NO_PREVIEW,
        )
        return
    text = await _build_account_text(
        user.id,
        user.first_name or "User",
        user.username or "",
        user_lang,
        premium,
        is_admin=is_admin,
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
    allowed, tier_info = await premium.check_search_allowed(
        user.id,
        is_admin=is_admin,
        handler="cb_account",
    )
    if not allowed:
        if tier_info.get("error"):
            await safe_edit_or_send(callback, QUOTA_ERROR_TEXT)
            await callback.answer("Please try again shortly.", show_alert=True)
            return
        await safe_edit_or_send(
            callback,
            format_quota_exceeded_text(tier_info["daily_limit"]),
            reply_markup=quota_exceeded_keyboard(is_group=False),
        )
        await callback.answer("Free quota expired.", show_alert=True)
        return
    text = await _build_account_text(
        user.id,
        user.first_name or "User",
        user.username or "",
        user_lang,
        premium,
        is_admin=is_admin,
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
            await message.answer(QUOTA_ERROR_TEXT, link_preview_options=_NO_PREVIEW)
            return
        await message.answer(
            format_quota_exceeded_text(tier_info["daily_limit"]),
            reply_markup=quota_exceeded_keyboard(is_group=getattr(message.chat, "type", "") in ("group", "supergroup")),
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
            await safe_edit_or_send(callback, QUOTA_ERROR_TEXT)
            await callback.answer("Please try again shortly.", show_alert=True)
            return
        await safe_edit_or_send(
            callback,
            format_quota_exceeded_text(tier_info["daily_limit"]),
            reply_markup=quota_exceeded_keyboard(is_group=False),
        )
        await callback.answer("Free quota expired.", show_alert=True)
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
    lines = ["<b>Search History</b>\n"]
    for idx, entry in enumerate(items[:20], start=1):
        q = escape_html(entry.get("query", ""))
        cnt = int(entry.get("results_count", 0))
        lines.append(f"{idx}. <code>{q}</code> · {cnt} results")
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
) -> None:
    code = (callback.data or "").split(":", 1)[1].strip().lower()
    if code not in SUPPORTED_LANGUAGES:
        await callback.answer("Unsupported language.", show_alert=True)
        return
    await repos.set_user_language(callback.from_user.id, code)
    new_t = lambda k, **kw: i18n.translate(code, k, **kw)
    msg = i18n.translate(code, "language_selected", lang=SUPPORTED_LANGUAGES[code])
    await callback.answer(SUPPORTED_LANGUAGES[code])
    await safe_edit_or_send(callback, msg, reply_markup=language_keyboard(code, new_t))


@router.message(Command("settings"))
async def cmd_settings(message: Message, user_lang: str, t: Translator) -> None:
    text = (
        "<b>User Settings</b>\n\n"
        f"• Current Language: <b>{SUPPORTED_LANGUAGES.get(user_lang, 'English')}</b>\n"
        "• Select a language below to update menus and alerts."
    )
    await message.answer(text, reply_markup=language_keyboard(user_lang, t), link_preview_options=_NO_PREVIEW)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
