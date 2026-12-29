# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin DB channel management, quick-add auto-index channel, and force-subscribe handlers."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from config import Settings
from database.repositories import DatabaseRepositories
from keyboards.admin_kb import admin_channels_keyboard
from utils.log_channel import LogChannelService
from utils.pagination import parse_callback_data
from utils.security import escape_html, validate_telegram_id
from utils.telegram_ui import safe_edit_or_send

router = Router(name="admin_channels")


async def _format_channels(repos: DatabaseRepositories, settings: Settings) -> str:
    channels = await repos.list_channels()
    env_db_ids = tuple(int(c) for c in settings.db_channel_ids if int(c) != 0)
    lines = ["<b>📡 Connected Channels</b>\n"]

    if env_db_ids:
        lines.append("<b>DB_CHANNEL_IDS (from .env):</b>")
        for cid in env_db_ids:
            count = await repos.count_files_for_channel(cid)
            lines.append(f"• <code>{cid}</code> · auto-index ON · {count} files")
        lines.append("")

    if settings.log_channel_id:
        lines.append(f"<b>LOG_CHANNEL_ID:</b> <code>{settings.log_channel_id}</code> (logs &amp; requests)\n")

    if settings.update_channel_id:
        flags = await repos.get_setting("runtime_flags", {}) or {}
        auto_state = "ON" if flags.get("update_channel_autopost", True) else "OFF"
        lines.append(
            f"<b>UPDATE_CHANNEL_ID:</b> <code>{escape_html(settings.update_channel_id)}</code> "
            f"(auto-post {auto_state})\n"
        )

    if not channels:
        lines.append(
            "No channels stored in MongoDB yet.\n"
            "Use <code>/addchannel &lt;channel_id&gt; [source|force_sub|update]</code>."
        )
    else:
        lines.append("<b>Database Channels (MongoDB):</b>")
        for ch in channels:
            cid = int(ch["channel_id"])
            ctype = ch.get("channel_type", "source")
            title = escape_html(ch.get("title", "Untitled"))
            state = "ON" if ch.get("enabled", True) else "OFF"
            file_count = await repos.count_files_for_channel(cid) if ctype == "source" else 0
            extra = f" · {file_count} files" if ctype == "source" else ""
            lines.append(f"• <b>{title}</b> (<code>{cid}</code>)\n  Type: <code>{ctype}</code> · {state}{extra}")
    return "\n".join(lines)


@router.message(Command("channels"))
async def cmd_list_channels(message: Message, repos: DatabaseRepositories, settings: Settings) -> None:
    await message.answer(
        await _format_channels(repos, settings),
        reply_markup=admin_channels_keyboard(),
    )


@router.callback_query(F.data == "channels:list")
async def cb_list_channels(callback: CallbackQuery, repos: DatabaseRepositories, settings: Settings) -> None:
    await safe_edit_or_send(
        callback,
        await _format_channels(repos, settings),
        reply_markup=admin_channels_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("channels:adddb:"))
async def cb_quick_add_db_channel(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "channels")
    if not parts or len(parts) < 2:
        await callback.answer("Invalid channel payload.", show_alert=True)
        return
    ch_id = validate_telegram_id(parts[1])
    if ch_id is None:
        await callback.answer("Invalid Telegram channel ID.", show_alert=True)
        return

    title = f"DB Channel {ch_id}"
    username = ""
    invite_link = ""
    try:
        chat = await bot.get_chat(ch_id)
        title = chat.title or title
        username = chat.username or ""
        invite_link = chat.invite_link or ""
    except TelegramAPIError:
        pass

    await repos.upsert_channel(
        channel_id=ch_id,
        title=title,
        channel_type="source",
        username=username,
        invite_link=invite_link,
        added_by=callback.from_user.id,
    )
    await repos.log_activity(
        "channel_added",
        f"Quick-added DB source channel {ch_id} by {callback.from_user.id}.",
        actor_id=callback.from_user.id,
    )
    if log_channel and log_channel.enabled:
        await log_channel.log_event(
            bot,
            "➕ Auto-Index DB Channel Added",
            channel_id=ch_id,
            channel_title=escape_html(title),
            added_by=callback.from_user.id,
        )
    await callback.answer(f"Added {title} as auto-index DB channel!", show_alert=True)


@router.message(Command("addchannel"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cmd_add_channel(
    message: Message,
    bot: Bot,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/addchannel &lt;channel_id&gt; [source|force_sub|update]</code>")
        return
    ch_id = validate_telegram_id(parts[1])
    if ch_id is None:
        await message.answer("Invalid Telegram channel ID.")
        return
    ctype = parts[2].lower() if len(parts) >= 3 else "source"
    if ctype not in ("source", "force_sub", "update"):
        await message.answer("Channel type must be one of: source, force_sub, update.")
        return

    title = f"Channel {ch_id}"
    username = ""
    invite_link = ""
    try:
        chat = await bot.get_chat(ch_id)
        title = chat.title or title
        username = chat.username or ""
        invite_link = chat.invite_link or ""
    except TelegramAPIError as exc:
        await message.answer(f"Warning: Could not inspect channel metadata ({escape_html(exc)}). Saving ID anyway.")

    await repos.upsert_channel(
        channel_id=ch_id,
        title=title,
        channel_type=ctype,
        username=username,
        invite_link=invite_link,
        added_by=message.from_user.id,
    )
    await repos.log_activity(
        "channel_added",
        f"Channel {ch_id} ({ctype}) added by {message.from_user.id}.",
        actor_id=message.from_user.id,
    )
    if log_channel and log_channel.enabled:
        await log_channel.log_event(
            bot,
            "📡 Channel Connected",
            channel_id=ch_id,
            channel_title=escape_html(title),
            type=ctype,
            added_by=message.from_user.id,
        )
    await message.answer(
        f"✅ Connected <b>{escape_html(title)}</b> (<code>{ch_id}</code>) as <code>{ctype}</code>."
    )


@router.message(Command("removechannel"))
async def cmd_remove_channel(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/removechannel &lt;channel_id&gt;</code>")
        return
    ch_id = validate_telegram_id(parts[1])
    if ch_id is None:
        await message.answer("Invalid channel ID.")
        return
    removed = await repos.remove_channel(ch_id)
    if removed:
        await repos.log_activity("channel_removed", f"Channel {ch_id} removed.", actor_id=message.from_user.id)
        await message.answer(f"🗑 Removed channel <code>{ch_id}</code>.")
    else:
        await message.answer("Channel not found in database.")


@router.message(Command("setforce"))
async def cmd_set_force(message: Message, bot: Bot, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/setforce &lt;channel_id|off&gt;</code>")
        return
    if parts[1].lower() == "off":
        await repos.update_setting_field("runtime_flags", "force_sub_enabled", False)
        await message.answer("Force-Subscribe disabled.")
        return
    ch_id = validate_telegram_id(parts[1])
    if ch_id is None:
        await message.answer("Invalid force-subscribe channel ID.")
        return
    title = f"Force-Sub {ch_id}"
    username = ""
    invite_link = ""
    try:
        chat = await bot.get_chat(ch_id)
        title = chat.title or title
        username = chat.username or ""
        invite_link = chat.invite_link or ""
    except TelegramAPIError:
        pass
    await repos.upsert_channel(
        channel_id=ch_id,
        title=title,
        channel_type="force_sub",
        username=username,
        invite_link=invite_link,
        added_by=message.from_user.id,
    )
    await repos.update_setting_field("runtime_flags", "force_sub_enabled", True)
    await message.answer(f"✅ Force-Subscribe enabled with <b>{escape_html(title)}</b>.")


@router.message(Command("setupdate"))
async def cmd_set_update(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Usage: <code>/setupdate &lt;@username or https://t.me/...&gt;</code>")
        return
    link = parts[1].strip()
    await repos.update_setting_field("bot_profile", "update_channel", link)
    await message.answer(f"✅ Update channel updated to <code>{escape_html(link)}</code>.")

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
