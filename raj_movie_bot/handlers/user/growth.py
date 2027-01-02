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
from handlers.user.payments import (
    _FREE_CREDITS_VOICE_PATH,
    _VOICE_COOLDOWN_SECONDS,
    _send_promo_audio,
)
from keyboards.styles import STYLE_BLUE, STYLE_GREEN, make_cancel_button
from keyboards.user_kb import free_credits_keyboard
from localization.manager import tr
from utils.fonts import SHOWCASE_ANIMATION_STYLES, cancel_font_animation, start_font_cycle
from utils.group_redirect import is_group_event, send_group_private_redirect
from utils.security import escape_html
from utils.telegram_ui import is_media_message, safe_edit_or_send
from utils.time_utils import format_datetime

logger = logging.getLogger(__name__)
router = Router(name="user_growth")
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


class RedeemForm(StatesGroup):
    waiting_code = State()


def _referral_keyboard(ref_link: str, t=None) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if ref_link:
        share_text = quote(
            tr(t, "referral_share_text", "Check out this fast Movie Bot! Search & stream HD movies:")
        )
        share_url = f"https://t.me/share/url?url={quote(ref_link, safe='')}&text={share_text}"
        rows.append([InlineKeyboardButton(text=tr(t, "btn_share_invite", "📤 Share Invite Link"), url=share_url, style=STYLE_GREEN)])
    rows.append([InlineKeyboardButton(text=tr(t, "btn_back_to_free_credits", "⬅️ Back to Free Credits"), callback_data="menu:free_credits", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _streak_keyboard(t=None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tr(t, "btn_invite", "🎁 Invite"), callback_data="menu:referral", style=STYLE_GREEN),
                InlineKeyboardButton(text=tr(t, "btn_redeem", "🎟 Redeem"), callback_data="menu:redeem", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_voice_guide", "🎧 Voice Guide"), callback_data="voice:bonus", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_back_to_free_credits", "⬅️ Back to Free Credits"), callback_data="menu:free_credits", style=STYLE_BLUE),
            ],
        ]
    )


def _redeem_back_keyboard(t=None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=tr(t, "btn_voice_guide", "🎧 Voice Guide"), callback_data="voice:bonus", style=STYLE_BLUE)],
            [InlineKeyboardButton(text=tr(t, "btn_back_to_free_credits", "⬅️ Back to Free Credits"), callback_data="menu:free_credits", style=STYLE_BLUE)],
        ]
    )


def _redeem_prompt_keyboard(t=None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [make_cancel_button()],
            [InlineKeyboardButton(text=tr(t, "btn_voice_guide", "🎧 Voice Guide"), callback_data="voice:bonus", style=STYLE_BLUE)],
            [InlineKeyboardButton(text=tr(t, "btn_back_to_free_credits", "⬅️ Back to Free Credits"), callback_data="menu:free_credits", style=STYLE_BLUE)],
        ]
    )


def _free_credits_info_keyboard(t=None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tr(t, "btn_invite", "🎁 Invite"), callback_data="menu:referral", style=STYLE_GREEN),
                InlineKeyboardButton(text=tr(t, "btn_bonus", "📅 Bonus"), callback_data="menu:claim", style=STYLE_GREEN),
                InlineKeyboardButton(text=tr(t, "btn_redeem", "🎟 Redeem"), callback_data="menu:redeem", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_voice_guide", "🎧 Voice Guide"), callback_data="voice:bonus", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_back_to_free_credits", "⬅️ Back to Free Credits"), callback_data="menu:free_credits", style=STYLE_BLUE),
            ],
        ]
    )


def _build_streak_bar(current_day: int, target_days: int) -> str:
    """Render a compact Unicode streak progress bar matching the account quota bar style."""
    total = max(1, min(int(target_days or 7), 14))
    raw_target = max(1, int(target_days or 7))
    filled = int(round((max(0, min(int(current_day or 0), raw_target)) / raw_target) * total))
    filled = max(0, min(total, filled))
    return ("▓" * filled) + ("░" * (total - filled))


def _maybe_start_hub_font_animation(event: CallbackQuery | Message, sent_msg: object | None, text: str, kb: object) -> None:
    target = sent_msg if sent_msg is not None else getattr(event, "message", None)
    if target is None:
        return
    chat_id = getattr(getattr(target, "chat", None), "id", None)
    msg_id = getattr(target, "message_id", None)
    if (
        not isinstance(chat_id, int)
        or isinstance(chat_id, bool)
        or not isinstance(msg_id, int)
        or isinstance(msg_id, bool)
        or chat_id == 0
        or msg_id <= 0
    ):
        return
    bot_ref = getattr(event, "bot", None) or getattr(target, "bot", None)
    if bot_ref is None:
        return
    start_font_cycle(
        bot_ref,
        chat_id,
        msg_id,
        base_text=text,
        reply_markup=kb,
        styles=SHOWCASE_ANIMATION_STYLES,
        interval_seconds=5.0,
        max_cycles=len(SHOWCASE_ANIMATION_STYLES),
        is_caption=bool(getattr(target, "photo", None)),
        header_only=True,
    )


def _cancel_hub_font_animation(event: CallbackQuery | Message) -> None:
    target = event if isinstance(event, Message) else getattr(event, "message", None)
    if target is None:
        return
    chat_id = getattr(getattr(target, "chat", None), "id", None)
    msg_id = getattr(target, "message_id", None)
    if (
        isinstance(chat_id, int)
        and not isinstance(chat_id, bool)
        and isinstance(msg_id, int)
        and not isinstance(msg_id, bool)
    ):
        cancel_font_animation(chat_id, msg_id)


def _build_free_credits_text(settings: Settings, t=None) -> str:
    ref_reward = max(1, int(getattr(settings, "referral_reward_searches", 2) or 2))
    streak_days = max(1, int(getattr(settings, "streak_target_days", 7) or 7))
    streak_reward = max(1, int(getattr(settings, "streak_reward_searches", 2) or 2))
    return tr(
        t,
        "free_credits_hub_text",
        "<b>🎁 𝗙𝗥𝗘𝗘 𝗖𝗥𝗘𝗗𝗜𝗧𝗦 𝗛𝗨𝗕</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "✨ Earn extra searches &amp; bonus balance for both 🔍 <b>Search</b> &amp; 📺 <b>Stream Online</b>:\n"
        "▸ 🤝 <b>Invite &amp; Earn:</b> <code>+{ref_reward}</code> searches per friend's first search\n"
        "▸ 🔥 <b>{streak_days}-Day Streak:</b> Check in daily for <code>+{streak_reward}</code> bonus searches\n"
        "▸ 🎟 <b>Redeem Code:</b> Unlock free searches or Premium days\n"
        "👇 <b>Choose an option below:</b>",
        ref_reward=ref_reward,
        streak_days=streak_days,
        streak_reward=streak_reward,
    )


def _build_free_credits_info_text(settings: Settings, t=None) -> str:
    ref_reward = max(1, int(getattr(settings, "referral_reward_searches", 2) or 2))
    streak_days = max(1, int(getattr(settings, "streak_target_days", 7) or 7))
    streak_reward = max(1, int(getattr(settings, "streak_reward_searches", 2) or 2))
    free_limit = int(getattr(settings, "free_daily_search_limit", 3) or 3)
    free_del = int(getattr(settings, "auto_delete_minutes", 3) or 3)
    prem_del = int(getattr(settings, "premium_auto_delete_minutes", 220) or 220)
    return tr(
        t,
        "free_credits_info_text",
        "<b>ℹ️ 𝗙𝗥𝗘𝗘 𝗖𝗥𝗘𝗗𝗜𝗧𝗦 — 𝗜𝗡𝗙𝗢 &amp; 𝗥𝗨𝗟𝗘𝗦</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "<b>1. 🎁 Invite &amp; Earn</b>\n"
        "▸ Share <code>/invite</code>. When a friend joins &amp; completes their first search, you get <b>+{ref_reward} Extra Searches</b>.\n"
        "▸ 🚫 <i>Self-referrals &amp; duplicates are blocked.</i>\n"
        "<b>2. 📅 Daily Bonus ({streak_days}-Day Streak)</b>\n"
        "▸ Claim once per IST day via <code>/claim</code>.\n"
        "▸ {streak_days} consecutive days = <b>+{streak_reward} Bonus Searches</b>. Missing a day resets to Day 1.\n"
        "<b>3. 🎟 Promo / Redeem Code</b>\n"
        "▸ Use <code>/redeem CODE</code> or tap <b>Redeem</b>.\n"
        "▸ Codes follow expiry dates, global limits &amp; 1 use per user.\n"
        "▸ 📢 <i>Joining our official channel is mandatory to use redeem codes.</i>\n"
        "<b>4. 💎 Plan Comparison</b>\n"
        "▸ 🆓 <b>Free:</b> <code>{free_limit}/day</code> · No Stream · <code>{free_del} min</code> delete\n"
        "▸ 💎 <b>Premium:</b> <code>15–100/day</code> · 📺 Stream Online · <code>{prem_del} min</code> delete\n"
        "▸ ⚡ <b>Top-Up:</b> Never expires · 📺 Unlocks Stream (<code>1 stream = 1 balance</code>)",
        ref_reward=ref_reward,
        streak_days=streak_days,
        streak_reward=streak_reward,
        free_limit=free_limit,
        free_del=free_del,
        prem_del=prem_del,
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
    t=None,
) -> tuple[str, InlineKeyboardMarkup]:
    stats = await repos.get_referral_stats(user_id)
    reward = max(1, int(getattr(settings, "referral_reward_searches", 2) or 2))
    bot_uname = await _get_bot_username(bot)
    ref_link = f"https://t.me/{bot_uname}?start=ref_{int(user_id)}" if bot_uname else ""
    link_line = (
        f"<code>{escape_html(ref_link)}</code>"
        if ref_link
        else tr(t, "referral_link_unavailable", "<i>Referral link unavailable right now — try again shortly.</i>")
    )
    text = tr(
        t,
        "referral_screen_text",
        "<b>🎁 𝗜𝗡𝗩𝗜𝗧𝗘 &amp; 𝗘𝗔𝗥𝗡 𝗙𝗥𝗘𝗘 𝗧𝗢𝗣-𝗨𝗣 𝗦𝗘𝗔𝗥𝗖𝗛𝗘𝗦</b>\n━━━━━━━━━━━━━━━━\n"
        "Share your unique referral link with friends. When a new user joins using your link "
        "and completes their <b>first search</b>, you earn <b>+{reward} Extra Top-Up Searches</b> "
        "(never expire &amp; also unlock Stream Online!).\n\n"
        "🔗 <b>Your Referral Link (tap to copy):</b>\n{link_line}\n\n"
        "▸ Total Successful Invites: <b>{referral_count}</b>\n"
        "▸ Total Searches Earned: <b>{referral_earned_searches}</b>\n"
        "▸ Current Extra Top-Up Balance: <b>{extra_searches}</b> searches\n\n"
        "<i>Self-referrals and duplicate accounts are automatically blocked.</i>",
        reward=reward,
        link_line=link_line,
        referral_count=stats["referral_count"],
        referral_earned_searches=stats["referral_earned_searches"],
        extra_searches=stats["extra_searches"],
    )
    return text, _referral_keyboard(ref_link, t=t)


def _format_claim_result(result: dict, t=None, *, streak_reward: int = 2) -> str:
    target = int(result.get("target_days", 7) or 7)
    display_streak = int(result.get("display_streak", 0) or 0)
    balance = int(result.get("extra_searches", 0) or 0)
    if result.get("already_claimed"):
        return tr(
            t,
            "claim_already_text",
            "<b>📅 𝗗𝗔𝗜𝗟𝗬 𝗕𝗢𝗡𝗨𝗦 — 𝗔𝗟𝗥𝗘𝗔𝗗𝗬 𝗖𝗟𝗔𝗜𝗠𝗘𝗗</b>\n━━━━━━━━━━━━━━━━\n"
            "▸ Current Streak: <b>Day {display_streak} / {target}</b>\n"
            "▸ Extra Top-Up Balance: <b>{balance}</b> searches\n\n"
            "Come back after <b>12:00 AM IST</b> tomorrow to continue your streak!",
            display_streak=display_streak,
            target=target,
            balance=balance,
        )
    if result.get("completed_streak"):
        reward = int(result.get("reward_searches", streak_reward) or streak_reward)
        return tr(
            t,
            "claim_completed_text",
            "<b>🎉 {target}-𝗗𝗔𝗬 𝗦𝗧𝗥𝗘𝗔𝗞 𝗖𝗢𝗠𝗣𝗟𝗘𝗧𝗘𝗗!</b>\n━━━━━━━━━━━━━━━━\n"
            "Awesome! You checked in for <b>{target} consecutive days</b> and earned "
            "<b>+{reward} Bonus Top-Up Searches</b> (also usable for Stream Online!).\n\n"
            "▸ Extra Top-Up Balance: <b>{balance}</b> searches\n"
            "▸ Next Cycle: Starts fresh at <b>Day 1</b> tomorrow!",
            target=target,
            reward=reward,
            balance=balance,
        )
    remaining = max(0, target - display_streak)
    reward_target = max(1, int(streak_reward or 2))
    streak_bar = _build_streak_bar(display_streak, target)
    return tr(
        t,
        "claim_day_text",
        "<b>✅ 𝗗𝗔𝗜𝗟𝗬 𝗖𝗛𝗘𝗖𝗞-𝗜𝗡 𝗖𝗟𝗔𝗜𝗠𝗘𝗗</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "🔥 <b>Streak Progress:</b> <code>Day {display_streak} / {target}</code>\n"
        "<code>{streak_bar}</code>\n"
        "▸ ⏳ Check in <b>{remaining} more day(s)</b> to unlock your <b>+{reward} Bonus Searches</b> reward!\n"
        "▸ 💼 <b>Extra Top-Up Balance:</b> <code>{balance} searches</code>\n"
        "⚠️ <i>Missing a day resets your streak back to Day 1.</i>",
        display_streak=display_streak,
        target=target,
        streak_bar=streak_bar,
        remaining=remaining,
        reward=reward_target,
        balance=balance,
    )


def _format_redeem_result(result: dict, t=None) -> str:
    if result.get("ok"):
        code = escape_html(str(result.get("code") or ""))
        rval = int(result.get("reward_value") or 0)
        if result.get("reward_type") == "premium":
            expiry = format_datetime(result.get("expires_at"))
            return tr(
                t,
                "redeem_ok_premium",
                "<b>🎉 𝗣𝗥𝗢𝗠𝗢 𝗖𝗢𝗗𝗘 𝗥𝗘𝗗𝗘𝗘𝗠𝗘𝗗: <code>{code}</code></b>\n━━━━━━━━━━━━━━━━\n"
                "▸ Reward: <b>+{rval} Day(s) of Premium</b>\n"
                "▸ Premium Expiry: <b>{expiry}</b>\n"
                "Enjoy higher daily quota, Stream Online &amp; 220-min file retention!",
                code=code,
                rval=rval,
                expiry=escape_html(expiry),
            )
        bal = int(result.get("extra_searches") or 0)
        return tr(
            t,
            "redeem_ok_searches",
            "<b>🎉 𝗣𝗥𝗢𝗠𝗢 𝗖𝗢𝗗𝗘 𝗥𝗘𝗗𝗘𝗘𝗠𝗘𝗗: <code>{code}</code></b>\n━━━━━━━━━━━━━━━━\n"
            "▸ Reward: <b>+{rval} Extra Top-Up Searches</b>\n"
            "▸ Extra Top-Up Balance: <b>{bal}</b> searches\n"
            "These never expire at midnight IST and also work for Stream Online!",
            code=code,
            rval=rval,
            bal=bal,
        )

    reason = str(result.get("reason") or "invalid")
    messages = {
        "invalid": tr(t, "redeem_err_invalid", "❌ Invalid promo code. Please check the spelling and try again."),
        "expired": tr(t, "redeem_err_expired", "⏳ This promo code has expired."),
        "already_redeemed": tr(t, "redeem_err_already", "ℹ️ You have already redeemed this promo code once."),
        "max_uses": tr(t, "redeem_err_max_uses", "⚠️ This promo code has reached its maximum usage limit."),
    }
    return messages.get(reason, tr(t, "redeem_err_unavailable", "❌ This promo code is currently unavailable."))


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def _send_free_credits_voice(target: CallbackQuery | Message, settings: Settings, t=None) -> None:
    """Safely send bonus_redeem_offer.mp3 with an independent 10-min (user_id, 'free_credits') cooldown."""
    try:
        cooldown = int(getattr(settings, "voice_guide_cooldown_seconds", _VOICE_COOLDOWN_SECONDS))
        await _send_promo_audio(
            target,
            path=_FREE_CREDITS_VOICE_PATH,
            title="Free Credits Guide",
            performer="Raj Dev",
            caption=tr(
                t,
                "voice_guide_free_credits_caption",
                "🎧 <b>Free Credits Voice Guide</b> — suniye kaise kama sakte hain free searches aur bonus!",
            ),
            cooldown_seconds=cooldown,
            audio_key="free_credits",
        )
    except Exception as exc:
        logger.warning("Free credits voice guide failed (%s: %s)", type(exc).__name__, exc)


@router.message(Command("freecredits"))
async def cmd_free_credits(message: Message, settings: Settings, t=None) -> None:
    if is_group_event(message):
        await send_group_private_redirect(message, topic="credits", bot=getattr(message, "bot", None), t=t)
        return
    text = _build_free_credits_text(settings, t=t)
    kb = free_credits_keyboard(from_file=False, t=t)
    sent_msg = await message.answer(
        text,
        reply_markup=kb,
        link_preview_options=_NO_PREVIEW,
    )
    _maybe_start_hub_font_animation(message, sent_msg, text, kb)
    await _send_free_credits_voice(message, settings, t=t)


@router.callback_query(F.data == "menu:free_credits")
async def cb_free_credits_menu(callback: CallbackQuery, settings: Settings, t=None) -> None:
    _cancel_hub_font_animation(callback)
    if is_group_event(callback):
        await send_group_private_redirect(callback, topic="credits", bot=getattr(callback, "bot", None), t=t)
        return
    text = _build_free_credits_text(settings, t=t)
    msg = callback.message
    # When opened from a delivered movie/video/document, reply below so the movie file is never deleted.
    if msg is not None and is_media_message(msg) and not getattr(msg, "photo", None):
        kb = free_credits_keyboard(from_file=True, t=t)
        sent_msg = await msg.answer(
            text,
            reply_markup=kb,
            link_preview_options=_NO_PREVIEW,
        )
        _maybe_start_hub_font_animation(callback, sent_msg, text, kb)
    else:
        kb = free_credits_keyboard(from_file=False, t=t)
        sent_msg = await safe_edit_or_send(
            callback,
            text,
            reply_markup=kb,
        )
        _maybe_start_hub_font_animation(callback, sent_msg, text, kb)
    await callback.answer()
    await _send_free_credits_voice(callback, settings, t=t)


@router.callback_query(F.data == "menu:free_credits_info")
async def cb_free_credits_info(callback: CallbackQuery, settings: Settings, t=None) -> None:
    _cancel_hub_font_animation(callback)
    await safe_edit_or_send(
        callback,
        _build_free_credits_info_text(settings, t=t),
        reply_markup=_free_credits_info_keyboard(t=t),
    )
    await callback.answer()


@router.message(Command("invite"))
@router.message(Command("referral"))
async def cmd_invite(
    message: Message,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    t=None,
) -> None:
    if not message.from_user:
        return
    text, kb = await _build_referral_screen(
        bot=bot,
        repos=repos,
        settings=settings,
        user_id=message.from_user.id,
        t=t,
    )
    await message.answer(text, reply_markup=kb, link_preview_options=_NO_PREVIEW)


@router.callback_query(F.data == "menu:referral")
async def cb_referral_menu(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    t=None,
) -> None:
    _cancel_hub_font_animation(callback)
    if not callback.from_user:
        await callback.answer()
        return
    text, kb = await _build_referral_screen(
        bot=bot,
        repos=repos,
        settings=settings,
        user_id=callback.from_user.id,
        t=t,
    )
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.message(Command("claim"))
async def cmd_claim(
    message: Message,
    repos: DatabaseRepositories,
    settings: Settings,
    t=None,
) -> None:
    if not message.from_user:
        return
    reward_amt = int(getattr(settings, "streak_reward_searches", 2) or 2)
    res = await repos.claim_daily_streak(
        message.from_user.id,
        target_days=int(getattr(settings, "streak_target_days", 7) or 7),
        reward_searches=reward_amt,
    )
    await message.answer(
        _format_claim_result(res, t=t, streak_reward=reward_amt),
        reply_markup=_streak_keyboard(t=t),
        link_preview_options=_NO_PREVIEW,
    )


@router.callback_query(F.data == "menu:claim")
async def cb_claim_menu(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
    t=None,
) -> None:
    _cancel_hub_font_animation(callback)
    if not callback.from_user:
        await callback.answer()
        return
    reward_amt = int(getattr(settings, "streak_reward_searches", 2) or 2)
    res = await repos.claim_daily_streak(
        callback.from_user.id,
        target_days=int(getattr(settings, "streak_target_days", 7) or 7),
        reward_searches=reward_amt,
    )
    toast = (
        tr(t, "claim_toast_bonus", "Bonus unlocked!")
        if res.get("completed_streak")
        else (
            tr(t, "claim_toast_already", "Already claimed today.")
            if res.get("already_claimed")
            else tr(t, "claim_toast_day", "Day {day} claimed!", day=res.get("display_streak"))
        )
    )
    await safe_edit_or_send(
        callback,
        _format_claim_result(res, t=t, streak_reward=reward_amt),
        reply_markup=_streak_keyboard(t=t),
    )
    await callback.answer(toast, show_alert=bool(res.get("completed_streak")))


@router.message(Command("redeem"))
async def cmd_redeem(
    message: Message,
    state: FSMContext,
    repos: DatabaseRepositories,
    settings: Settings,
    t=None,
    cache=None,
) -> None:
    if not message.from_user:
        return
    if is_group_event(message):
        await send_group_private_redirect(message, topic="redeem", bot=getattr(message, "bot", None), t=t)
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await state.set_state(RedeemForm.waiting_code)
        await message.answer(
            tr(
                t,
                "redeem_prompt_text",
                "<b>🎟 𝗥𝗘𝗗𝗘𝗘𝗠 𝗣𝗥𝗢𝗠𝗢 𝗖𝗢𝗗𝗘</b>\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "✍️ Send your promo code now (e.g. <code>DIWALI10</code>), or use <code>/redeem CODE</code>.\n"
                "▸ 📢 <b>Note:</b> <i>Remember, joining our official channel is mandatory to redeem any promo code.</i>\n"
                "▸ ❌ Send <code>/cancel</code> to abort.",
            ),
            reply_markup=_redeem_prompt_keyboard(t=t),
            link_preview_options=_NO_PREVIEW,
        )
        return
    await state.clear()
    res = await repos.redeem_promo_code(
        user_id=message.from_user.id,
        code=parts[1].strip(),
        default_premium_limit=int(getattr(settings, "premium_daily_search_limit", 250) or 250),
    )
    if res.get("ok"):
        from services.cache import invalidate_user_caches

        await invalidate_user_caches(cache, message.from_user.id)
    await message.answer(
        _format_redeem_result(res, t=t),
        reply_markup=_redeem_back_keyboard(t=t),
        link_preview_options=_NO_PREVIEW,
    )


@router.callback_query(F.data == "menu:redeem")
async def cb_redeem_menu(callback: CallbackQuery, state: FSMContext, t=None) -> None:
    _cancel_hub_font_animation(callback)
    if is_group_event(callback):
        await send_group_private_redirect(callback, topic="redeem", bot=getattr(callback, "bot", None), t=t)
        return
    await state.set_state(RedeemForm.waiting_code)
    await safe_edit_or_send(
        callback,
        tr(
            t,
            "redeem_prompt_text",
            "<b>🎟 𝗥𝗘𝗗𝗘𝗘𝗠 𝗣𝗥𝗢𝗠𝗢 𝗖𝗢𝗗𝗘</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "✍️ Send your promo code now (e.g. <code>DIWALI10</code>), or use <code>/redeem CODE</code>.\n"
            "▸ 📢 <b>Note:</b> <i>Remember, joining our official channel is mandatory to redeem any promo code.</i>\n"
            "▸ ❌ Send <code>/cancel</code> to abort.",
        ),
        reply_markup=_redeem_prompt_keyboard(t=t),
    )
    await callback.answer()


@router.message(RedeemForm.waiting_code, Command("cancel"))
async def cmd_cancel_redeem(message: Message, state: FSMContext, t=None) -> None:
    await state.clear()
    await message.answer(
        tr(t, "redeem_cancelled", "Promo code redemption cancelled."),
        link_preview_options=_NO_PREVIEW,
    )


@router.message(RedeemForm.waiting_code)
async def handle_redeem_code_input(
    message: Message,
    state: FSMContext,
    repos: DatabaseRepositories,
    settings: Settings,
    t=None,
    cache=None,
) -> None:
    if not message.from_user:
        return
    raw_code = (message.text or "").strip()
    if not raw_code:
        await message.answer(
            tr(t, "redeem_invalid_input", "Please send a valid promo code text or /cancel."),
            reply_markup=_redeem_prompt_keyboard(t=t),
            link_preview_options=_NO_PREVIEW,
        )
        return
    await state.clear()
    res = await repos.redeem_promo_code(
        user_id=message.from_user.id,
        code=raw_code,
        default_premium_limit=int(getattr(settings, "premium_daily_search_limit", 250) or 250),
    )
    if res.get("ok"):
        from services.cache import invalidate_user_caches

        await invalidate_user_caches(cache, message.from_user.id)
    await message.answer(
        _format_redeem_result(res, t=t),
        reply_markup=_redeem_back_keyboard(t=t),
        link_preview_options=_NO_PREVIEW,
    )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
