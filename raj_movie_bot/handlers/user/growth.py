# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Growth & engagement handlers: Invite & Earn referrals, Daily Streak, and Promo Redeem."""

from __future__ import annotations

import logging
from urllib.parse import quote

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, Message

from config import Settings
from database.repositories import DatabaseRepositories
from keyboards.styles import STYLE_BLUE, STYLE_GREEN
from keyboards.user_kb import free_credits_keyboard
from utils.security import escape_html
from utils.telegram_ui import is_media_message, safe_edit_or_send
from utils.time_utils import format_datetime

logger = logging.getLogger(__name__)
router = Router(name="user_growth")
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


class RedeemForm(StatesGroup):
    waiting_code = State()


def _referral_keyboard(ref_link: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if ref_link:
        share_text = quote("Check out this fast Movie Bot! Search & stream HD movies:")
        share_url = f"https://t.me/share/url?url={quote(ref_link, safe='')}&text={share_text}"
        rows.append([InlineKeyboardButton(text="📤 Share Invite Link", url=share_url, style=STYLE_GREEN)])
    rows.append([InlineKeyboardButton(text="⬅️ Back to Free Credits", callback_data="menu:free_credits", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _streak_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🎁 Invite", callback_data="menu:referral", style=STYLE_GREEN),
                InlineKeyboardButton(text="🎟 Redeem", callback_data="menu:redeem", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text="⬅️ Back to Free Credits", callback_data="menu:free_credits", style=STYLE_BLUE),
            ],
        ]
    )


def _redeem_back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Back to Free Credits", callback_data="menu:free_credits", style=STYLE_BLUE)]
        ]
    )


def _free_credits_info_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🎁 Invite", callback_data="menu:referral", style=STYLE_GREEN),
                InlineKeyboardButton(text="📅 Bonus", callback_data="menu:claim", style=STYLE_GREEN),
                InlineKeyboardButton(text="🎟 Redeem", callback_data="menu:redeem", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text="⬅️ Back to Free Credits", callback_data="menu:free_credits", style=STYLE_BLUE),
            ],
        ]
    )


def _build_free_credits_text(settings: Settings) -> str:
    ref_reward = max(1, int(getattr(settings, "referral_reward_searches", 2) or 2))
    streak_days = max(1, int(getattr(settings, "streak_target_days", 7) or 7))
    streak_reward = max(1, int(getattr(settings, "streak_reward_searches", 2) or 2))
    return (
        "🎁 <b>Free Credits Hub</b>\n\n"
        "Earn extra searches &amp; bonus balance — usable for both <b>Search</b> and <b>Stream Online</b>:\n"
        f"• <b>Invite:</b> +{ref_reward} searches per friend's first search\n"
        f"• <b>Bonus:</b> {streak_days}-day check-in streak = +{streak_reward} bonus searches\n"
        "• <b>Redeem:</b> Apply promo codes for searches or Premium days\n\n"
        "Pick an option below:"
    )


def _build_free_credits_info_text(settings: Settings) -> str:
    ref_reward = max(1, int(getattr(settings, "referral_reward_searches", 2) or 2))
    streak_days = max(1, int(getattr(settings, "streak_target_days", 7) or 7))
    streak_reward = max(1, int(getattr(settings, "streak_reward_searches", 2) or 2))
    free_limit = int(getattr(settings, "free_daily_search_limit", 3) or 3)
    free_del = int(getattr(settings, "auto_delete_minutes", 10) or 10)
    prem_del = int(getattr(settings, "premium_auto_delete_minutes", 220) or 220)
    return (
        "ℹ️ <b>Free Credits — Info &amp; Rules</b>\n\n"
        "<b>1. 🎁 Invite &amp; Earn</b>\n"
        f"Share your unique link (<code>/invite</code>). When a new user joins and finishes their "
        f"first search, you get <b>+{ref_reward} Extra Top-Up Searches</b>. Self-referrals &amp; duplicates are blocked.\n\n"
        "<b>2. 📅 Daily Bonus (7-Day Streak)</b>\n"
        f"Claim once per IST day (<code>/claim</code>). Check in <b>{streak_days} consecutive days</b> "
        f"to unlock <b>+{streak_reward} Bonus Top-Up Searches</b>. Missing a day resets the streak to Day 1.\n\n"
        "<b>3. 🎟 Promo / Redeem Code</b>\n"
        "Use <code>/redeem CODE</code> or tap <b>Redeem</b>. Codes respect expiry date, max global uses, "
        "and can be redeemed <b>once per user</b>.\n\n"
        "<b>4. 💎 Free vs Premium / Top-Up</b>\n"
        f"• <b>Free:</b> {free_limit} searches/day · No Stream Online · {free_del} min file delete\n"
        f"• <b>Premium:</b> 15–100/day · Stream Online (1 stream = 1 quota) · {prem_del} min file delete\n"
        "• <b>Top-Up:</b> Never expires at midnight · Unlocks Stream Online (1 stream = 1 balance)"
    )


async def _get_bot_username(bot: Bot | None) -> str:
    if bot is None or not hasattr(bot, "get_me"):
        return ""
    try:
        me = await bot.get_me()
        return str(getattr(me, "username", "") or "").strip().lstrip("@")
    except Exception:
        return ""


async def _build_referral_screen(
    *,
    bot: Bot | None,
    repos: DatabaseRepositories,
    settings: Settings,
    user_id: int,
) -> tuple[str, InlineKeyboardMarkup]:
    stats = await repos.get_referral_stats(user_id)
    reward = max(1, int(getattr(settings, "referral_reward_searches", 2) or 2))
    bot_uname = await _get_bot_username(bot)
    ref_link = f"https://t.me/{bot_uname}?start=ref_{int(user_id)}" if bot_uname else ""
    link_line = (
        f"<code>{escape_html(ref_link)}</code>"
        if ref_link
        else "<i>Referral link unavailable right now — try again shortly.</i>"
    )
    text = (
        "🎁 <b>Invite &amp; Earn Free Top-Up Searches</b>\n\n"
        f"Share your unique referral link with friends. When a new user joins using your link "
        f"and completes their <b>first search</b>, you earn <b>+{reward} Extra Top-Up Searches</b> "
        "(never expire &amp; also unlock Stream Online!).\n\n"
        f"🔗 <b>Your Referral Link (tap to copy):</b>\n{link_line}\n\n"
        f"• Total Successful Invites: <b>{stats['referral_count']}</b>\n"
        f"• Total Searches Earned: <b>{stats['referral_earned_searches']}</b>\n"
        f"• Current Extra Top-Up Balance: <b>{stats['extra_searches']}</b> searches\n\n"
        "<i>Self-referrals and duplicate accounts are automatically blocked.</i>"
    )
    return text, _referral_keyboard(ref_link)


def _format_claim_result(result: dict) -> str:
    target = int(result.get("target_days", 7) or 7)
    display_streak = int(result.get("display_streak", 0) or 0)
    balance = int(result.get("extra_searches", 0) or 0)
    if result.get("already_claimed"):
        return (
            "📅 <b>Daily Bonus — Already Claimed Today</b>\n\n"
            f"• Current Streak: <b>Day {display_streak} / {target}</b>\n"
            f"• Extra Top-Up Balance: <b>{balance}</b> searches\n\n"
            "Come back after <b>12:00 AM IST</b> tomorrow to continue your streak!"
        )
    if result.get("completed_streak"):
        reward = int(result.get("reward_searches", 2) or 2)
        return (
            f"🎉 <b>{target}-Day Streak Completed!</b>\n\n"
            f"Awesome! You checked in for <b>{target} consecutive days</b> and earned "
            f"<b>+{reward} Bonus Top-Up Searches</b> (also usable for Stream Online!).\n\n"
            f"• Extra Top-Up Balance: <b>{balance}</b> searches\n"
            "• Next Cycle: Starts fresh at <b>Day 1</b> tomorrow!"
        )
    remaining = max(0, target - display_streak)
    return (
        f"✅ <b>Daily Check-In Claimed — Day {display_streak} / {target}</b>\n\n"
        f"Keep coming back every day! Check in for <b>{remaining} more day(s)</b> "
        "to unlock your <b>Bonus Top-Up Searches</b> reward.\n\n"
        f"• Extra Top-Up Balance: <b>{balance}</b> searches\n"
        "<i>Missing a day resets your streak back to Day 1.</i>"
    )


def _format_redeem_result(result: dict) -> str:
    if result.get("ok"):
        code = escape_html(str(result.get("code") or ""))
        rval = int(result.get("reward_value") or 0)
        if result.get("reward_type") == "premium":
            expiry = format_datetime(result.get("expires_at"))
            return (
                f"🎉 <b>Promo Code Redeemed: <code>{code}</code></b>\n\n"
                f"• Reward: <b>+{rval} Day(s) of Premium</b>\n"
                f"• Premium Expiry: <b>{escape_html(expiry)}</b>\n"
                "Enjoy higher daily quota, Stream Online &amp; 220-min file retention!"
            )
        bal = int(result.get("extra_searches") or 0)
        return (
            f"🎉 <b>Promo Code Redeemed: <code>{code}</code></b>\n\n"
            f"• Reward: <b>+{rval} Extra Top-Up Searches</b>\n"
            f"• Extra Top-Up Balance: <b>{bal}</b> searches\n"
            "These never expire at midnight IST and also work for Stream Online!"
        )

    reason = str(result.get("reason") or "invalid")
    messages = {
        "invalid": "❌ Invalid promo code. Please check the spelling and try again.",
        "expired": "⏳ This promo code has expired.",
        "already_redeemed": "ℹ️ You have already redeemed this promo code once.",
        "max_uses": "⚠️ This promo code has reached its maximum usage limit.",
    }
    return messages.get(reason, "❌ This promo code is currently unavailable.")


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

@router.message(Command("freecredits"))
async def cmd_free_credits(message: Message, settings: Settings) -> None:
    await message.answer(
        _build_free_credits_text(settings),
        reply_markup=free_credits_keyboard(from_file=False),
        link_preview_options=_NO_PREVIEW,
    )


@router.callback_query(F.data == "menu:free_credits")
async def cb_free_credits_menu(callback: CallbackQuery, settings: Settings) -> None:
    text = _build_free_credits_text(settings)
    msg = callback.message
    # When opened from a delivered movie/video/document, reply below so the movie file is never deleted.
    if msg is not None and is_media_message(msg) and not getattr(msg, "photo", None):
        await msg.answer(
            text,
            reply_markup=free_credits_keyboard(from_file=True),
            link_preview_options=_NO_PREVIEW,
        )
    else:
        await safe_edit_or_send(
            callback,
            text,
            reply_markup=free_credits_keyboard(from_file=False),
        )
    await callback.answer()


@router.callback_query(F.data == "menu:free_credits_info")
async def cb_free_credits_info(callback: CallbackQuery, settings: Settings) -> None:
    await safe_edit_or_send(
        callback,
        _build_free_credits_info_text(settings),
        reply_markup=_free_credits_info_keyboard(),
    )
    await callback.answer()


@router.message(Command("invite"))
@router.message(Command("referral"))
async def cmd_invite(
    message: Message,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
) -> None:
    if not message.from_user:
        return
    text, kb = await _build_referral_screen(
        bot=bot,
        repos=repos,
        settings=settings,
        user_id=message.from_user.id,
    )
    await message.answer(text, reply_markup=kb, link_preview_options=_NO_PREVIEW)


@router.callback_query(F.data == "menu:referral")
async def cb_referral_menu(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
) -> None:
    if not callback.from_user:
        await callback.answer()
        return
    text, kb = await _build_referral_screen(
        bot=bot,
        repos=repos,
        settings=settings,
        user_id=callback.from_user.id,
    )
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.message(Command("claim"))
async def cmd_claim(
    message: Message,
    repos: DatabaseRepositories,
    settings: Settings,
) -> None:
    if not message.from_user:
        return
    res = await repos.claim_daily_streak(
        message.from_user.id,
        target_days=int(getattr(settings, "streak_target_days", 7) or 7),
        reward_searches=int(getattr(settings, "streak_reward_searches", 2) or 2),
    )
    await message.answer(_format_claim_result(res), reply_markup=_streak_keyboard(), link_preview_options=_NO_PREVIEW)


@router.callback_query(F.data == "menu:claim")
async def cb_claim_menu(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
) -> None:
    if not callback.from_user:
        await callback.answer()
        return
    res = await repos.claim_daily_streak(
        callback.from_user.id,
        target_days=int(getattr(settings, "streak_target_days", 7) or 7),
        reward_searches=int(getattr(settings, "streak_reward_searches", 2) or 2),
    )
    toast = (
        "Bonus unlocked!"
        if res.get("completed_streak")
        else ("Already claimed today." if res.get("already_claimed") else f"Day {res.get('display_streak')} claimed!")
    )
    await safe_edit_or_send(callback, _format_claim_result(res), reply_markup=_streak_keyboard())
    await callback.answer(toast, show_alert=bool(res.get("completed_streak")))


@router.message(Command("redeem"))
async def cmd_redeem(
    message: Message,
    state: FSMContext,
    repos: DatabaseRepositories,
    settings: Settings,
) -> None:
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await state.set_state(RedeemForm.waiting_code)
        await message.answer(
            "🎟 <b>Redeem Promo Code</b>\n\n"
            "Send your promo code now (e.g., <code>DIWALI10</code>), or use "
            "<code>/redeem CODE</code>.\nSend /cancel to abort.",
            reply_markup=_redeem_back_keyboard(),
            link_preview_options=_NO_PREVIEW,
        )
        return
    await state.clear()
    res = await repos.redeem_promo_code(
        user_id=message.from_user.id,
        code=parts[1].strip(),
        default_premium_limit=int(getattr(settings, "premium_daily_search_limit", 250) or 250),
    )
    await message.answer(
        _format_redeem_result(res),
        reply_markup=_redeem_back_keyboard(),
        link_preview_options=_NO_PREVIEW,
    )


@router.callback_query(F.data == "menu:redeem")
async def cb_redeem_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(RedeemForm.waiting_code)
    await safe_edit_or_send(
        callback,
        "🎟 <b>Redeem Promo Code</b>\n\n"
        "Send your promo code below (e.g., <code>DIWALI10</code>), or use "
        "<code>/redeem CODE</code>.\nSend /cancel to abort.",
        reply_markup=_redeem_back_keyboard(),
    )
    await callback.answer()


@router.message(RedeemForm.waiting_code, Command("cancel"))
async def cmd_cancel_redeem(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Promo code redemption cancelled.", link_preview_options=_NO_PREVIEW)


@router.message(RedeemForm.waiting_code)
async def handle_redeem_code_input(
    message: Message,
    state: FSMContext,
    repos: DatabaseRepositories,
    settings: Settings,
) -> None:
    if not message.from_user:
        return
    raw_code = (message.text or "").strip()
    if not raw_code:
        await message.answer("Please send a valid promo code text or /cancel.", link_preview_options=_NO_PREVIEW)
        return
    await state.clear()
    res = await repos.redeem_promo_code(
        user_id=message.from_user.id,
        code=raw_code,
        default_premium_limit=int(getattr(settings, "premium_daily_search_limit", 250) or 250),
    )
    await message.answer(
        _format_redeem_result(res),
        reply_markup=_redeem_back_keyboard(),
        link_preview_options=_NO_PREVIEW,
    )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
