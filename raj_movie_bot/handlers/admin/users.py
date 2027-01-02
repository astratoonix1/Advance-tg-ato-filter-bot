# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin user management: browse, blocked list, ID lookup, block/unblock, delete, and roles."""

from __future__ import annotations

import math

from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from config import Settings
from database.repositories import DatabaseRepositories
from filters.admin import IsOwnerFilter
from keyboards.admin_kb import (
    delete_user_confirm_keyboard,
    user_detail_keyboard,
    user_more_options_keyboard,
    users_list_keyboard,
)
from keyboards.styles import cancel_inline_keyboard
from services.cache import CacheService, invalidate_user_caches
from utils.log_channel import LogChannelService
from utils.pagination import parse_callback_data
from utils.security import escape_html, validate_telegram_id
from utils.telegram_ui import safe_edit_or_send
from utils.time_utils import ensure_utc, format_datetime, format_duration, utc_now

router = Router(name="admin_users")
PAGE_SIZE = 8


class UserSearchForm(StatesGroup):
    """FSM for looking up a user by numeric Telegram ID."""

    waiting_user_id = State()


class UserAdminActionForm(StatesGroup):
    """FSM for custom admin actions inside the User More Options sub-menu."""

    waiting_bonus_credits = State()
    waiting_premium_days = State()
    waiting_dm_text = State()
    waiting_admin_note = State()


def _is_protected_user(uid: int, settings: Settings) -> bool:
    return uid == settings.owner_id or uid in settings.all_admin_ids


async def _invalidate_user_all(cache: CacheService | None, uid: int) -> None:
    if cache is not None:
        await cache.delete(f"usrblk:{uid}")
        await cache.delete(f"usrprot:{uid}")
        await cache.delete(f"usrstream:{uid}")
        await cache.delete(f"usrmute:{uid}")
        await invalidate_user_caches(cache, uid)


async def _invalidate_block_cache(cache: CacheService | None, uid: int) -> None:
    await _invalidate_user_all(cache, uid)


async def _render_user_detail(
    uid: int,
    repos: DatabaseRepositories,
    settings: Settings,
) -> tuple[str, object]:
    user = await repos.get_user(uid)
    if not user:
        return (
            f"User <code>{uid}</code> was not found in the database.",
            users_list_keyboard([], page=1, total_pages=1, mode="all"),
        )
    blocked = bool(user.get("is_blocked") or user.get("is_banned"))
    is_vip = bool(user.get("is_vip", False))
    protect_on = bool(user.get("protect_content", False))
    stream_on = bool(user.get("stream_online_enabled", True))
    mute_dt = ensure_utc(user.get("search_mute_until"))
    now = utc_now()
    is_muted = bool(mute_dt is not None and mute_dt > now)
    mute_label = f"Active ({format_duration(int((mute_dt - now).total_seconds()))} left)" if is_muted else "None"
    warnings = max(0, int(user.get("warnings", 0) or 0))
    total_files = max(0, int(user.get("total_files_received", 0) or 0))
    raw_last_searches = user.get("last_searches")
    last_searches_list = [escape_html(str(q)[:32]) for q in (raw_last_searches or []) if str(q).strip()][:5] if isinstance(raw_last_searches, list) else []
    last_searches_text = ", ".join(last_searches_list) if last_searches_list else "None"
    admin_note_raw = str(user.get("admin_note") or "").strip()
    admin_note_text = escape_html(admin_note_raw) if admin_note_raw else "None"
    prem = await repos.get_premium(uid)
    trial = None
    if hasattr(repos, "get_user_trial") and callable(repos.get_user_trial):
        try:
            raw_trial = await repos.get_user_trial(uid)
            if isinstance(raw_trial, dict):
                trial = raw_trial
        except Exception:
            trial = None
    trial_active = bool(trial and trial.get("trial_active")) or bool(user.get("trial_active", False))
    trial_exp = (trial or {}).get("trial_expires_at") or user.get("trial_expires_at")
    extra_credits = int(user.get("extra_searches", 0) or 0) + int(user.get("bonus_credits", 0) or 0)
    protected = _is_protected_user(uid, settings) or await repos.is_admin(uid)
    username = f"@{escape_html(user['username'])}" if user.get("username") else "N/A"
    reason = escape_html(user.get("block_reason") or user.get("ban_reason") or "None")
    trial_label = f"🎁 Active until {format_datetime(trial_exp)}" if trial_active else "None"
    text = (
        f"<b>👤 𝗨𝗦𝗘𝗥 𝗗𝗘𝗧𝗔𝗜𝗟𝗦</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ Name: <b>{escape_html(user.get('first_name', 'User'))}</b>\n"
        f"▸ User ID: <code>{uid}</code>\n"
        f"▸ Username: {username}\n"
        f"▸ Language: <b>{escape_html(str(user.get('language', 'en')).upper())}</b>\n"
        f"▸ Status: <b>{'🚫 BLOCKED' if blocked else '✅ ACTIVE'}</b>\n"
        f"▸ VIP Status: <b>{'👑 VIP USER' if is_vip else 'Standard'}</b>\n"
        f"▸ Protect Content: <b>{'🔒 ON' if protect_on else '🔓 OFF'}</b>\n"
        f"▸ Stream Online: <b>{'📺 ON' if stream_on else '🔒 OFF'}</b>\n"
        f"▸ Search Mute: <b>{mute_label}</b>\n"
        f"▸ Warnings: <b>{warnings}/3</b>\n"
        f"▸ Block Reason: {reason}\n"
        f"▸ Protected Role: <b>{'Yes (Owner/Admin)' if protected else 'No'}</b>\n"
        f"▸ Premium: <b>{'Active until ' + format_datetime(prem.get('expires_at')) if prem else 'Free Tier'}</b>\n"
        f"▸ Trial Status: <b>{trial_label}</b>\n"
        f"▸ Extra / Redeem Credits: <b>{extra_credits}</b>\n"
        f"▸ Searches Today / Total: <b>{user.get('daily_searches', 0)} / {user.get('total_searches', 0)}</b>\n"
        f"▸ Total Files Sent: <b>{total_files}</b>\n"
        f"▸ Joined: {format_datetime(user.get('joined_at'))}\n"
        f"▸ Last Active: {format_datetime(user.get('last_active_at'))}\n"
        f"▸ Last 5 Searches: {last_searches_text}\n"
        f"▸ Admin Note: {admin_note_text}"
    )
    kb = user_detail_keyboard(
        uid,
        is_blocked=blocked,
        protected=protected,
        is_vip=is_vip,
        protect_content=protect_on,
        has_premium=bool(prem),
        has_trial=trial_active,
    )
    return text, kb


async def _render_user_more_options(
    uid: int,
    repos: DatabaseRepositories,
    settings: Settings,
) -> tuple[str, object]:
    user = await repos.get_user(uid)
    if not user:
        return (
            f"User <code>{uid}</code> was not found in the database.",
            users_list_keyboard([], page=1, total_pages=1, mode="all"),
        )
    prem = await repos.get_premium(uid)
    stream_on = bool(user.get("stream_online_enabled", True))
    mute_dt = ensure_utc(user.get("search_mute_until"))
    now = utc_now()
    is_muted = bool(mute_dt is not None and mute_dt > now)
    mute_label = f"Active ({format_duration(int((mute_dt - now).total_seconds()))} left)" if is_muted else "None"
    warnings = max(0, int(user.get("warnings", 0) or 0))
    bonus_credits = max(0, int(user.get("bonus_credits", 0) or 0))
    extra_searches = max(0, int(user.get("extra_searches", 0) or 0))
    note = str(user.get("admin_note") or "").strip()
    total_files = max(0, int(user.get("total_files_received", 0) or 0))
    raw_last = user.get("last_searches")
    last_list = [escape_html(str(q)[:32]) for q in (raw_last or []) if str(q).strip()][:5] if isinstance(raw_last, list) else []
    text = (
        f"<b>⚙️ 𝗠𝗢𝗥𝗘 𝗢𝗣𝗧𝗜𝗢𝗡𝗦 — {escape_html(user.get('first_name', 'User'))}</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ User ID: <code>{uid}</code>\n"
        f"▸ Bonus Credits: <b>{bonus_credits}</b> (Top-Up: <b>{extra_searches}</b>)\n"
        f"▸ Premium: <b>{'Active until ' + format_datetime(prem.get('expires_at')) if prem else 'Free Tier'}</b>\n"
        f"▸ Stream Online: <b>{'📺 ON' if stream_on else '🔒 OFF'}</b>\n"
        f"▸ Search Mute: <b>{mute_label}</b>\n"
        f"▸ Warnings: <b>{warnings}/3</b>\n"
        f"▸ Total Files Sent: <b>{total_files}</b>\n"
        f"▸ Last 5 Searches: {', '.join(last_list) if last_list else 'None'}\n"
        f"▸ Admin Note: {escape_html(note) if note else 'None'}"
    )
    kb = user_more_options_keyboard(
        uid,
        stream_online_enabled=stream_on,
        is_muted=is_muted,
        warnings=warnings,
        has_premium=bool(prem),
        has_note=bool(note),
    )
    return text, kb


async def _render_users_page(
    repos: DatabaseRepositories,
    *,
    page: int,
    mode: str = "all",
) -> tuple[str, object]:
    only_blocked = mode == "blocked"
    total = await repos.count_users(only_blocked=only_blocked)
    total_pages = max(1, math.ceil(total / PAGE_SIZE))
    safe_page = max(1, min(page, total_pages))
    skip = (safe_page - 1) * PAGE_SIZE
    users = (
        await repos.list_blocked_users(skip=skip, limit=PAGE_SIZE)
        if only_blocked
        else await repos.list_users(skip=skip, limit=PAGE_SIZE)
    )
    heading = "🚫 Blocked Users" if only_blocked else "👥 Manage Users"
    text = (
        f"<b>👥 {heading}</b>\n━━━━━━━━━━━━━━━━\n"
        f"Total: <b>{total:,}</b> · Page <b>{safe_page}/{total_pages}</b>\n\n"
        "Tap a user below to inspect, block/unblock, or delete."
    )
    return text, users_list_keyboard(users, page=safe_page, total_pages=total_pages, mode=mode)


@router.message(Command("users"))
async def cmd_users(message: Message, repos: DatabaseRepositories) -> None:
    text, kb = await _render_users_page(repos, page=1, mode="all")
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("users:list:"))
async def cb_users_list(callback: CallbackQuery, repos: DatabaseRepositories) -> None:
    parts = parse_callback_data(callback.data, "users")
    page = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 1
    text, kb = await _render_users_page(repos, page=page, mode="all")
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("users:blocked:"))
async def cb_users_blocked(callback: CallbackQuery, repos: DatabaseRepositories) -> None:
    parts = parse_callback_data(callback.data, "users")
    page = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 1
    text, kb = await _render_users_page(repos, page=page, mode="blocked")
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "users:search")
async def cb_users_search(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(UserSearchForm.waiting_user_id)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "🔎 Send the numeric Telegram <b>User ID</b> to inspect.\nSend /cancel to abort.",
            reply_markup=cancel_inline_keyboard(),
        )


@router.message(UserSearchForm.waiting_user_id)
async def handle_user_search_input(
    message: Message,
    state: FSMContext,
    repos: DatabaseRepositories,
    settings: Settings,
) -> None:
    raw = (message.text or "").strip()
    if raw.lower() == "/cancel":
        await state.clear()
        await message.answer("User lookup cancelled.")
        return
    uid = validate_telegram_id(raw)
    if uid is None or uid <= 0:
        await message.answer(
            "Please send a valid positive numeric Telegram User ID.",
            reply_markup=cancel_inline_keyboard(),
        )
        return
    await state.clear()
    text, kb = await _render_user_detail(uid, repos, settings)
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("users:view:"))
async def cb_user_view(callback: CallbackQuery, repos: DatabaseRepositories, settings: Settings) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    text, kb = await _render_user_detail(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("users:block:"))
async def cb_user_block(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0 or _is_protected_user(uid, settings) or await repos.is_admin(uid):
        await callback.answer("Cannot block Owner or Admin accounts.", show_alert=True)
        return
    await repos.block_user(uid, reason="Restricted by administrator", blocked_by=callback.from_user.id)
    await _invalidate_block_cache(cache, uid)
    await repos.log_activity("user_blocked", f"Admin {callback.from_user.id} blocked user {uid}.", actor_id=callback.from_user.id)
    if log_channel and log_channel.enabled:
        await log_channel.log_event(bot, "🚫 User Blocked", user_id=uid, actor_id=callback.from_user.id)
    text, kb = await _render_user_detail(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer("User blocked.")


@router.callback_query(F.data.startswith("users:unblock:"))
async def cb_user_unblock(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    await repos.unblock_user(uid)
    await _invalidate_block_cache(cache, uid)
    await repos.log_activity("user_unblocked", f"Admin {callback.from_user.id} unblocked user {uid}.", actor_id=callback.from_user.id)
    if log_channel and log_channel.enabled:
        await log_channel.log_event(bot, "✅ User Unblocked", user_id=uid, actor_id=callback.from_user.id)
    text, kb = await _render_user_detail(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer("User unblocked.")


@router.callback_query(F.data.startswith("users:resetcred:"))
async def cb_user_reset_credits(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    await repos.reset_user_credits(uid)
    await _invalidate_user_all(cache, uid)
    await repos.log_activity(
        "user_credits_reset",
        f"Admin {callback.from_user.id} reset credits/redeem and daily usage for user {uid}.",
        actor_id=callback.from_user.id,
    )
    if log_channel and log_channel.enabled:
        await log_channel.log_event(bot, "🔄 User Credits Reset", user_id=uid, actor_id=callback.from_user.id)
    text, kb = await _render_user_detail(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer("Credits & daily usage reset to 0.")


@router.callback_query(F.data.startswith("users:unprem:"))
async def cb_user_unpremium(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    revoked = await repos.revoke_premium(uid)
    await _invalidate_user_all(cache, uid)
    await repos.log_activity(
        "premium_revoked",
        f"Admin {callback.from_user.id} revoked premium for user {uid}.",
        actor_id=callback.from_user.id,
    )
    if log_channel and log_channel.enabled:
        await log_channel.log_event(bot, "❌ User Premium Revoked", user_id=uid, actor_id=callback.from_user.id)
    text, kb = await _render_user_detail(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer("Premium revoked — moved to Free Tier." if revoked else "No active Premium found.")


@router.callback_query(F.data.startswith("users:rmtrial:"))
async def cb_user_remove_trial(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    removed = await repos.remove_user_trial(uid)
    await _invalidate_user_all(cache, uid)
    await repos.log_activity(
        "user_trial_removed",
        f"Admin {callback.from_user.id} removed free trial for user {uid}.",
        actor_id=callback.from_user.id,
    )
    if log_channel and log_channel.enabled:
        await log_channel.log_event(bot, "🗑️ User Trial Removed", user_id=uid, actor_id=callback.from_user.id)
    text, kb = await _render_user_detail(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer("Free trial removed." if removed else "No active trial found.")


@router.callback_query(F.data.startswith("users:vip:"))
async def cb_user_toggle_vip(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    user = await repos.get_user(uid)
    new_vip = not bool((user or {}).get("is_vip", False))
    await repos.set_user_vip(uid, new_vip)
    await _invalidate_user_all(cache, uid)
    await repos.log_activity(
        "user_vip_enabled" if new_vip else "user_vip_removed",
        f"Admin {callback.from_user.id} set is_vip={new_vip} for user {uid}.",
        actor_id=callback.from_user.id,
    )
    if log_channel and log_channel.enabled:
        await log_channel.log_event(
            bot,
            "👑 User Marked VIP" if new_vip else "👑 User VIP Removed",
            user_id=uid,
            actor_id=callback.from_user.id,
        )
    text, kb = await _render_user_detail(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer("👑 User marked as VIP!" if new_vip else "VIP status removed.")


@router.callback_query(F.data.startswith("users:protect:"))
async def cb_user_toggle_protect_content(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    user = await repos.get_user(uid)
    new_protect = not bool((user or {}).get("protect_content", False))
    await repos.set_user_protect_content(uid, new_protect)
    await _invalidate_user_all(cache, uid)
    await repos.log_activity(
        "user_protect_enabled" if new_protect else "user_protect_disabled",
        f"Admin {callback.from_user.id} set protect_content={new_protect} for user {uid}.",
        actor_id=callback.from_user.id,
    )
    if log_channel and log_channel.enabled:
        await log_channel.log_event(
            bot,
            "🔒 User Protect Content ON" if new_protect else "🔓 User Protect Content OFF",
            user_id=uid,
            actor_id=callback.from_user.id,
        )
    text, kb = await _render_user_detail(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer(
        "🔒 Protect Content ON for this user." if new_protect else "🔓 Protect Content OFF for this user."
    )


@router.callback_query(F.data.startswith("users:more:"))
async def cb_user_more_options(callback: CallbackQuery, repos: DatabaseRepositories, settings: Settings) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    text, kb = await _render_user_more_options(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("users:bcred:"))
async def cb_user_adjust_bonus_credits(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    if not parts or len(parts) < 3 or not parts[1].isdigit():
        await callback.answer("Invalid request.", show_alert=True)
        return
    uid = int(parts[1])
    try:
        delta = int(parts[2])
    except ValueError:
        await callback.answer("Invalid credit delta.", show_alert=True)
        return
    new_bal = await repos.adjust_user_bonus_credits(uid, delta)
    await _invalidate_user_all(cache, uid)
    await repos.log_activity(
        "user_bonus_credits_adjusted",
        f"Admin {callback.from_user.id} adjusted bonus_credits by {delta:+d} (new={new_bal}) for user {uid}.",
        actor_id=callback.from_user.id,
    )
    text, kb = await _render_user_more_options(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer(f"Bonus credits updated: {new_bal}")


@router.callback_query(F.data.startswith("users:bcredcustom:"))
async def cb_user_bonus_credits_custom_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    await state.set_state(UserAdminActionForm.waiting_bonus_credits)
    await state.update_data(target_uid=uid)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            f"✏️ Send bonus credit adjustment for <code>{uid}</code> (e.g. <code>+15</code> or <code>-5</code>).\nSend /cancel to abort.",
            reply_markup=cancel_inline_keyboard(),
        )


@router.message(UserAdminActionForm.waiting_bonus_credits)
async def handle_bonus_credits_input(
    message: Message,
    state: FSMContext,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
) -> None:
    raw = (message.text or "").strip()
    if raw.lower() == "/cancel":
        await state.clear()
        await message.answer("Cancelled.")
        return
    try:
        delta = int(raw)
    except ValueError:
        await message.answer("Please send a valid integer (e.g. +10 or -5).", reply_markup=cancel_inline_keyboard())
        return
    data = await state.get_data()
    uid = int(data.get("target_uid") or 0)
    await state.clear()
    new_bal = await repos.adjust_user_bonus_credits(uid, delta)
    await _invalidate_user_all(cache, uid)
    text, kb = await _render_user_more_options(uid, repos, settings)
    await message.answer(f"✅ Bonus credits adjusted ({delta:+d}). New balance: <b>{new_bal}</b>\n\n{text}", reply_markup=kb)


@router.callback_query(F.data.startswith("users:pday:"))
async def cb_user_adjust_premium_days(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    if not parts or len(parts) < 3 or not parts[1].isdigit():
        await callback.answer("Invalid request.", show_alert=True)
        return
    uid = int(parts[1])
    try:
        delta = int(parts[2])
    except ValueError:
        await callback.answer("Invalid days value.", show_alert=True)
        return
    updated = await repos.adjust_premium_days(uid, delta)
    if not updated:
        await callback.answer("No active Premium plan to adjust.", show_alert=True)
        return
    await _invalidate_user_all(cache, uid)
    await repos.log_activity(
        "user_premium_days_adjusted",
        f"Admin {callback.from_user.id} adjusted premium days by {delta:+d} for user {uid}.",
        actor_id=callback.from_user.id,
    )
    text, kb = await _render_user_more_options(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer(f"Premium adjusted by {delta:+d} day(s).")


@router.callback_query(F.data.startswith("users:pdaycustom:"))
async def cb_user_premium_days_custom_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    await state.set_state(UserAdminActionForm.waiting_premium_days)
    await state.update_data(target_uid=uid)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            f"⏳ Send premium days adjustment for <code>{uid}</code> (e.g. <code>+14</code> or <code>-3</code>).\nSend /cancel to abort.",
            reply_markup=cancel_inline_keyboard(),
        )


@router.message(UserAdminActionForm.waiting_premium_days)
async def handle_premium_days_input(
    message: Message,
    state: FSMContext,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
) -> None:
    raw = (message.text or "").strip()
    if raw.lower() == "/cancel":
        await state.clear()
        await message.answer("Cancelled.")
        return
    try:
        delta = int(raw)
    except ValueError:
        await message.answer("Please send a valid integer number of days.", reply_markup=cancel_inline_keyboard())
        return
    data = await state.get_data()
    uid = int(data.get("target_uid") or 0)
    await state.clear()
    updated = await repos.adjust_premium_days(uid, delta)
    if not updated:
        await message.answer("ℹ️ User does not have an active Premium plan.")
        return
    await _invalidate_user_all(cache, uid)
    text, kb = await _render_user_more_options(uid, repos, settings)
    await message.answer(f"✅ Premium adjusted by <b>{delta:+d} day(s)</b>.\n\n{text}", reply_markup=kb)


@router.callback_query(F.data.startswith("users:dm:"))
async def cb_user_dm_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    await state.set_state(UserAdminActionForm.waiting_dm_text)
    await state.update_data(target_uid=uid)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            f"📩 Send the message you want to DM to <code>{uid}</code>.\nSend /cancel to abort.",
            reply_markup=cancel_inline_keyboard(),
        )


@router.message(UserAdminActionForm.waiting_dm_text)
async def handle_user_dm_input(
    message: Message,
    state: FSMContext,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
) -> None:
    raw = (message.text or "").strip()
    if raw.lower() == "/cancel":
        await state.clear()
        await message.answer("DM cancelled.")
        return
    if not raw:
        await message.answer("Please send a non-empty text message.", reply_markup=cancel_inline_keyboard())
        return
    data = await state.get_data()
    uid = int(data.get("target_uid") or 0)
    await state.clear()
    try:
        await bot.send_message(uid, f"<b>📩 Message from Admin</b>\n━━━━━━━━━━━━━━━━\n{escape_html(raw)}")
        status_line = f"✅ DM delivered to <code>{uid}</code>."
    except TelegramForbiddenError:
        status_line = f"⚠️ Could not deliver DM: user <code>{uid}</code> has blocked the bot."
    except TelegramAPIError as exc:
        status_line = f"⚠️ Failed to send DM ({type(exc).__name__})."
    text, kb = await _render_user_more_options(uid, repos, settings)
    await message.answer(f"{status_line}\n\n{text}", reply_markup=kb)


@router.callback_query(F.data.startswith("users:stream:"))
async def cb_user_toggle_stream_online(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    user = await repos.get_user(uid)
    new_val = not bool((user or {}).get("stream_online_enabled", True))
    await repos.set_user_stream_online(uid, new_val)
    await _invalidate_user_all(cache, uid)
    await repos.log_activity(
        "user_stream_enabled" if new_val else "user_stream_disabled",
        f"Admin {callback.from_user.id} set stream_online_enabled={new_val} for user {uid}.",
        actor_id=callback.from_user.id,
    )
    text, kb = await _render_user_more_options(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer("📺 Stream Online ON." if new_val else "🔒 Stream Online OFF for this user.")


@router.callback_query(F.data.startswith("users:mute:"))
async def cb_user_mute_search(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    if not parts or len(parts) < 3 or not parts[1].isdigit() or not parts[2].isdigit():
        await callback.answer("Invalid request.", show_alert=True)
        return
    uid = int(parts[1])
    hours = int(parts[2])
    mute_until = (utc_now() + timedelta(hours=hours)) if hours > 0 else None
    await repos.set_user_search_mute(uid, mute_until)
    await _invalidate_user_all(cache, uid)
    await repos.log_activity(
        "user_search_muted" if mute_until else "user_search_unmuted",
        f"Admin {callback.from_user.id} set search mute ({hours}h) for user {uid}.",
        actor_id=callback.from_user.id,
    )
    text, kb = await _render_user_more_options(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer(f"🔇 Search muted for {hours}h." if hours > 0 else "🔊 Search unmuted.")


@router.callback_query(F.data.startswith("users:warn:"))
async def cb_user_warn(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0 or _is_protected_user(uid, settings) or await repos.is_admin(uid):
        await callback.answer("Cannot warn Owner or Admin accounts.", show_alert=True)
        return
    new_count = await repos.increment_user_warnings(uid, max_warnings=3)
    auto_blocked = False
    if new_count >= 3:
        await repos.block_user(uid, reason="Auto-blocked: reached 3/3 warnings", blocked_by=callback.from_user.id)
        auto_blocked = True
    await _invalidate_user_all(cache, uid)
    await repos.log_activity(
        "user_warned",
        f"Admin {callback.from_user.id} warned user {uid} ({new_count}/3, auto_blocked={auto_blocked}).",
        actor_id=callback.from_user.id,
    )
    try:
        note = (
            f"⚠️ You have received a warning (<b>{new_count}/3</b>)."
            + ("\n🚫 Your account has been automatically blocked." if auto_blocked else "")
        )
        await bot.send_message(uid, note)
    except TelegramAPIError:
        pass
    if auto_blocked and log_channel and log_channel.enabled:
        await log_channel.log_event(bot, "🚫 User Auto-Blocked (3/3 Warns)", user_id=uid, actor_id=callback.from_user.id)
    text, kb = await _render_user_more_options(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer(
        "🚫 3/3 Warnings — User auto-blocked!" if auto_blocked else f"⚠️ Warning added ({new_count}/3)."
    )


@router.callback_query(F.data.startswith("users:unwarn:"))
async def cb_user_reset_warnings(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    await repos.reset_user_warnings(uid)
    await _invalidate_user_all(cache, uid)
    text, kb = await _render_user_more_options(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer("🔄 Warnings reset to 0/3.")


@router.callback_query(F.data.startswith("users:note:"))
async def cb_user_note_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    await state.set_state(UserAdminActionForm.waiting_admin_note)
    await state.update_data(target_uid=uid)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            f"📝 Send private admin note for <code>{uid}</code> (max 300 chars).\nSend /clear to remove or /cancel to abort.",
            reply_markup=cancel_inline_keyboard(),
        )


@router.message(UserAdminActionForm.waiting_admin_note)
async def handle_admin_note_input(
    message: Message,
    state: FSMContext,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
) -> None:
    raw = (message.text or "").strip()
    if raw.lower() == "/cancel":
        await state.clear()
        await message.answer("Note update cancelled.")
        return
    data = await state.get_data()
    uid = int(data.get("target_uid") or 0)
    await state.clear()
    new_note = "" if raw.lower() == "/clear" else raw[:300]
    await repos.set_user_admin_note(uid, new_note)
    await _invalidate_user_all(cache, uid)
    text, kb = await _render_user_more_options(uid, repos, settings)
    await message.answer("✅ Admin note updated.\n\n" + text if new_note else "✅ Admin note cleared.\n\n" + text, reply_markup=kb)


@router.callback_query(F.data.startswith("users:noteclear:"))
async def cb_user_note_clear(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0:
        await callback.answer("Invalid user ID.", show_alert=True)
        return
    await repos.set_user_admin_note(uid, "")
    await _invalidate_user_all(cache, uid)
    text, kb = await _render_user_more_options(uid, repos, settings)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer("🗑 Admin note cleared.")


@router.callback_query(F.data.startswith("users:delprompt:"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cb_user_del_prompt(callback: CallbackQuery, settings: Settings, repos: DatabaseRepositories) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0 or _is_protected_user(uid, settings) or await repos.is_admin(uid):
        await callback.answer("Cannot delete Owner or Admin accounts.", show_alert=True)
        return
    await safe_edit_or_send(
        callback,
        f"<b>🗑 𝗗𝗘𝗟𝗘𝗧𝗘 𝗨𝗦𝗘𝗥 <code>{uid}</code>?</b>\n━━━━━━━━━━━━━━━━\n"
        "This permanently removes the user record, search history, premium status, and payment records.",
        reply_markup=delete_user_confirm_keyboard(uid),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("users:delconfirm:"))
async def cb_user_del_confirm(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "users")
    uid = int(parts[1]) if parts and len(parts) >= 2 and parts[1].isdigit() else 0
    if uid <= 0 or _is_protected_user(uid, settings) or await repos.is_admin(uid):
        await callback.answer("Cannot delete Owner or Admin accounts.", show_alert=True)
        return
    deleted = await repos.delete_user_and_data(uid)
    await _invalidate_block_cache(cache, uid)
    await repos.log_activity("user_deleted", f"Admin {callback.from_user.id} deleted user {uid}.", actor_id=callback.from_user.id)
    if log_channel and log_channel.enabled:
        await log_channel.log_event(bot, "🗑 User Deleted", user_id=uid, actor_id=callback.from_user.id, summary=str(deleted))
    text, kb = await _render_users_page(repos, page=1, mode="all")
    await safe_edit_or_send(
        callback,
        f"✅ Deleted user <code>{uid}</code> ({deleted}).\n\n{text}",
        reply_markup=kb,
    )
    await callback.answer("User deleted.")


@router.message(Command("userinfo"))
async def cmd_user_info(message: Message, repos: DatabaseRepositories, settings: Settings) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/userinfo &lt;user_id&gt;</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None or uid <= 0:
        await message.answer("Invalid user ID.")
        return
    text, kb = await _render_user_detail(uid, repos, settings)
    await message.answer(text, reply_markup=kb)


@router.message(Command("block"))
@router.message(Command("ban"))
async def cmd_block(
    message: Message,
    bot: Bot,
    repos: DatabaseRepositories,
    settings: Settings,
    cache: CacheService | None = None,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2:
        await message.answer("Usage: <code>/block &lt;user_id&gt; [reason]</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None or uid <= 0 or _is_protected_user(uid, settings) or await repos.is_admin(uid):
        await message.answer("Invalid user ID or protected Owner/Admin account.")
        return
    reason = parts[2] if len(parts) >= 3 else "Restricted by administrator"
    await repos.block_user(uid, reason=reason, blocked_by=message.from_user.id)
    await _invalidate_block_cache(cache, uid)
    await repos.log_activity("user_blocked", f"User {uid} blocked: {reason}", actor_id=message.from_user.id)
    if log_channel and log_channel.enabled:
        await log_channel.log_event(bot, "🚫 User Blocked", user_id=uid, reason=escape_html(reason), actor_id=message.from_user.id)
    await message.answer(f"🚫 User <code>{uid}</code> has been blocked.")


@router.message(Command("unblock"))
@router.message(Command("unban"))
async def cmd_unblock(
    message: Message,
    bot: Bot,
    repos: DatabaseRepositories,
    cache: CacheService | None = None,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/unblock &lt;user_id&gt;</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None or uid <= 0:
        await message.answer("Invalid user ID.")
        return
    ok = await repos.unblock_user(uid)
    await _invalidate_block_cache(cache, uid)
    if ok:
        await repos.log_activity("user_unblocked", f"User {uid} unblocked.", actor_id=message.from_user.id)
        if log_channel and log_channel.enabled:
            await log_channel.log_event(bot, "✅ User Unblocked", user_id=uid, actor_id=message.from_user.id)
        await message.answer(f"✅ User <code>{uid}</code> has been unblocked.")
    else:
        await message.answer("User not found.")


@router.message(Command("deleteuser"))
async def cmd_delete_user(message: Message, repos: DatabaseRepositories, settings: Settings) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/deleteuser &lt;user_id&gt;</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None or uid <= 0 or _is_protected_user(uid, settings) or await repos.is_admin(uid):
        await message.answer("Invalid user ID or protected Owner/Admin account.")
        return
    await message.answer(
        f"<b>🗑 𝗗𝗘𝗟𝗘𝗧𝗘 𝗨𝗦𝗘𝗥 <code>{uid}</code>?</b>\n━━━━━━━━━━━━━━━━\n"
        "This permanently deletes their profile, search history, premium access, and payment history.",
        reply_markup=delete_user_confirm_keyboard(uid),
    )


@router.message(Command("addadmin"), IsOwnerFilter())
async def cmd_add_admin(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/addadmin &lt;user_id&gt;</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None or uid <= 0:
        await message.answer("Invalid user ID.")
        return
    await repos.add_admin(uid, added_by=message.from_user.id)
    await repos.log_activity("admin_added", f"Owner promoted {uid} to admin.", actor_id=message.from_user.id)
    await message.answer(f"🛡 Added admin <code>{uid}</code>.")


@router.message(Command("removeadmin"), IsOwnerFilter())
async def cmd_remove_admin(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/removeadmin &lt;user_id&gt;</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None or uid <= 0:
        await message.answer("Invalid user ID.")
        return
    removed = await repos.remove_admin(uid)
    if removed:
        await repos.log_activity("admin_removed", f"Owner removed admin {uid}.", actor_id=message.from_user.id)
        await message.answer(f"Removed admin <code>{uid}</code>.")
    else:
        await message.answer("Admin not found (or cannot remove Owner).")


@router.message(Command("addpremium"))
async def cmd_add_premium(
    message: Message,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    cache=None,
) -> None:
    parts = (message.text or "").split()
    if len(parts) < 3:
        await message.answer("Usage: <code>/addpremium &lt;user_id&gt; &lt;days&gt; [daily_limit]</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None or uid <= 0:
        await message.answer("Invalid user ID.")
        return
    try:
        days = int(parts[2])
        if days < 1 or days > 3650:
            raise ValueError
    except ValueError:
        await message.answer("Days must be between 1 and 3650.")
        return
    default_prem_limit = max(1, int(getattr(settings, "premium_daily_search_limit", 250) or 250))
    daily_limit = (
        max(default_prem_limit, int(parts[3]))
        if len(parts) >= 4 and parts[3].isdigit()
        else default_prem_limit
    )
    prem = await repos.grant_premium(
        user_id=uid,
        duration_days=days,
        plan_id=f"admin_{days}d",
        daily_search_limit=daily_limit,
        granted_by=message.from_user.id,
    )
    from services.cache import invalidate_user_caches

    await invalidate_user_caches(cache, uid)
    await repos.log_activity(
        "premium_granted",
        f"Admin {message.from_user.id} granted {days}d premium to {uid}.",
        actor_id=message.from_user.id,
    )
    exp = format_datetime(prem.get("expires_at"))
    await message.answer(
        f"💎 Granted <b>{days} days</b> Premium to <code>{uid}</code>\n"
        f"▸ Expires: <b>{exp}</b>\n"
        f"▸ Daily Search Limit: <b>{daily_limit} searches/day</b>"
    )
    try:
        await bot.send_message(
            uid,
            f"🎉 You have been granted <b>Premium Access</b> for <b>{days} days</b>!\n"
            f"Expires on: <b>{exp}</b>\nDaily search limit: <b>{daily_limit}</b>",
        )
    except TelegramAPIError:
        pass


@router.message(Command("removepremium"))
async def cmd_remove_premium(message: Message, repos: DatabaseRepositories, cache=None) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/removepremium &lt;user_id&gt;</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None or uid <= 0:
        await message.answer("Invalid user ID.")
        return
    ok = await repos.revoke_premium(uid)
    if ok:
        from services.cache import invalidate_user_caches

        await invalidate_user_caches(cache, uid)
        await repos.log_activity("premium_revoked", f"Revoked premium for {uid}.", actor_id=message.from_user.id)
        await message.answer(f"Revoked Premium access for <code>{uid}</code>.")
    else:
        await message.answer("User does not have a Premium record.")

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
