# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Admin user management: /users, /ban, /unban, /addadmin, /removeadmin, /addpremium, /removepremium."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from config import Settings
from database.repositories import DatabaseRepositories
from filters.admin import IsOwnerFilter
from keyboards.admin_kb import admin_back_keyboard
from utils.security import escape_html, validate_telegram_id
from utils.telegram_ui import safe_edit_or_send
from utils.time_utils import format_datetime

router = Router(name="admin_users")


async def _format_recent_users(repos: DatabaseRepositories) -> str:
    users = await repos.list_users(limit=15)
    if not users:
        return "<b>Users</b>\n\nNo users registered yet."
    lines = ["<b>Recent Users</b>\n"]
    for u in users:
        status = "BANNED" if u.get("is_banned") else "ACTIVE"
        name = escape_html(u.get("first_name", "User"))
        lines.append(
            f"• {name} (<code>{u['user_id']}</code>) · {status} · {u.get('language', 'en').upper()}"
        )
    return "\n".join(lines)


@router.message(Command("users"))
async def cmd_users(message: Message, repos: DatabaseRepositories) -> None:
    await message.answer(await _format_recent_users(repos))


@router.callback_query(F.data == "adm:users")
async def cb_users(callback: CallbackQuery, repos: DatabaseRepositories) -> None:
    await safe_edit_or_send(
        callback,
        await _format_recent_users(repos),
        reply_markup=admin_back_keyboard(),
    )
    await callback.answer()


@router.message(Command("ban"))
async def cmd_ban(message: Message, repos: DatabaseRepositories, settings: Settings) -> None:
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2:
        await message.answer("Usage: <code>/ban &lt;user_id&gt; [reason]</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None or uid == settings.owner_id:
        await message.answer("Invalid user ID or protected owner account.")
        return
    reason = parts[2] if len(parts) >= 3 else "Policy violation"
    ok = await repos.set_user_ban(uid, True, reason)
    if ok:
        await repos.log_activity("user_banned", f"User {uid} banned: {reason}", actor_id=message.from_user.id)
        await message.answer(f"🚫 User <code>{uid}</code> has been banned.")
    else:
        await message.answer("User not found.")


@router.message(Command("unban"))
async def cmd_unban(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/unban &lt;user_id&gt;</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None:
        await message.answer("Invalid user ID.")
        return
    ok = await repos.set_user_ban(uid, False)
    if ok:
        await repos.log_activity("user_unbanned", f"User {uid} unbanned.", actor_id=message.from_user.id)
        await message.answer(f"✅ User <code>{uid}</code> has been unbanned.")
    else:
        await message.answer("User not found.")


@router.message(Command("addadmin"), IsOwnerFilter())
async def cmd_add_admin(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/addadmin &lt;user_id&gt;</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None:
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
    if uid is None:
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
) -> None:
    parts = (message.text or "").split()
    if len(parts) < 3:
        await message.answer("Usage: <code>/addpremium &lt;user_id&gt; &lt;days&gt; [daily_limit]</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None:
        await message.answer("Invalid user ID.")
        return
    try:
        days = int(parts[2])
        if days < 1 or days > 3650:
            raise ValueError
    except ValueError:
        await message.answer("Days must be between 1 and 3650.")
        return
    daily_limit = (
        int(parts[3])
        if len(parts) >= 4 and parts[3].isdigit()
        else settings.premium_daily_search_limit
    )
    prem = await repos.grant_premium(
        user_id=uid,
        duration_days=days,
        plan_id=f"admin_{days}d",
        daily_search_limit=daily_limit,
        granted_by=message.from_user.id,
    )
    await repos.log_activity(
        "premium_granted",
        f"Admin {message.from_user.id} granted {days}d premium to {uid}.",
        actor_id=message.from_user.id,
    )
    exp = format_datetime(prem.get("expires_at"))
    await message.answer(f"💎 Granted <b>{days} days</b> Premium to <code>{uid}</code> (expires {exp}).")
    try:
        await bot.send_message(
            uid,
            f"🎉 You have been granted <b>Premium Access</b> for <b>{days} days</b>!\n"
            f"Expires on: <b>{exp}</b>\nDaily search limit: <b>{daily_limit}</b>",
        )
    except TelegramAPIError:
        pass


@router.message(Command("removepremium"))
async def cmd_remove_premium(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/removepremium &lt;user_id&gt;</code>")
        return
    uid = validate_telegram_id(parts[1])
    if uid is None:
        await message.answer("Invalid user ID.")
        return
    ok = await repos.revoke_premium(uid)
    if ok:
        await repos.log_activity("premium_revoked", f"Revoked premium for {uid}.", actor_id=message.from_user.id)
        await message.answer(f"Revoked Premium access for <code>{uid}</code>.")
    else:
        await message.answer("User does not have a Premium record.")
