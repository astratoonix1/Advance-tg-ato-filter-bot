# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Dual channel indexing (Forward-to-Index, t.me link, and manual range) + auto-index."""

from __future__ import annotations

import asyncio
import re
from typing import Any

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, MessageOriginChannel

from config import Settings
from database.collections import Collections
from database.repositories import DatabaseRepositories
from filters.content import SupportedMediaFilter
from indexing.worker import IndexingWorker
from keyboards.admin_kb import (
    admin_back_keyboard,
    forward_index_confirm_keyboard,
    indexing_cancel_keyboard,
)
from keyboards.styles import cancel_inline_keyboard
from services.update_channel import publish_new_upload_to_update_channel
from tmdb.client import TMDBClient
from utils.log_channel import LogChannelService
from utils.pagination import parse_callback_data
from utils.security import escape_html, validate_telegram_id
from utils.telegram_ui import safe_edit_or_send

channel_router = Router(name="channel_auto_index")
router = Router(name="admin_indexing")
_AUTOPOST_TASKS: set[asyncio.Task[Any]] = set()

_PRIVATE_LINK_RE = re.compile(r"https?://t\.me/c/(\d+)/(\d+)", re.IGNORECASE)
_PUBLIC_LINK_RE = re.compile(r"https?://t\.me/([A-Za-z0-9_]{4,})/(\d+)", re.IGNORECASE)
_RANGE_INPUT_RE = re.compile(r"^\s*(\d+)\s*(?:[-–:\s]+)\s*(\d+)\s*$")


class IndexForm(StatesGroup):
    """FSM states for setting a custom indexing range."""

    waiting_range = State()


def parse_telegram_post_link(text: str) -> tuple[int | str, int] | None:
    """Parse t.me/c/<internal_id>/<msg_id> or t.me/<username>/<msg_id> links."""
    if not text:
        return None
    private_match = _PRIVATE_LINK_RE.search(text)
    if private_match:
        channel_id = int(f"-100{private_match.group(1)}")
        msg_id = int(private_match.group(2))
        return channel_id, msg_id
    public_match = _PUBLIC_LINK_RE.search(text)
    if public_match:
        username = public_match.group(1)
        if username.lower() in {"c", "joinchat", "addstickers", "share", "s"}:
            return None
        msg_id = int(public_match.group(2))
        return f"@{username}", msg_id
    return None


def _is_forwarded_channel_post(message: Message) -> bool:
    return isinstance(getattr(message, "forward_origin", None), MessageOriginChannel)


def _is_tme_post_link(message: Message) -> bool:
    return bool(message.text and parse_telegram_post_link(message.text.strip()))


async def _launch_indexing_job(
    *,
    bot: Bot,
    settings: Settings,
    indexer: IndexingWorker,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None,
    chat_id: int,
    started_by: int,
    channel_id: int,
    start_id: int,
    end_id: int,
    mode: str = "bulk",
    clone_to_channel_id: int | None = None,
) -> None:
    if indexer.is_running(channel_id):
        await bot.send_message(chat_id, "⚠️ An indexing job is already running for this channel.")
        return

    low = max(1, min(start_id, end_id))
    high = max(low, max(start_id, end_id))
    label = "Clone &amp; Index" if clone_to_channel_id else "indexing"
    status_msg = await bot.send_message(
        chat_id,
        f"⏳ Preparing {label} job for <code>{channel_id}</code> ({low} → {high})...",
        reply_markup=indexing_cancel_keyboard(channel_id),
    )

    job = await indexer.start_bulk_index(
        bot=bot,
        channel_id=channel_id,
        start_msg_id=low,
        end_msg_id=high,
        started_by=started_by,
        log_channel_id=settings.log_channel_id,
        status_chat_id=chat_id,
        status_message_id=status_msg.message_id,
        log_service=log_channel,
        mode=mode,
        clone_to_channel_id=clone_to_channel_id,
    )
    await repos.log_activity(
        "indexing_started",
        f"Started {mode} job {job['job_id']} for channel {channel_id} ({low}-{high}).",
        actor_id=started_by,
    )
    if log_channel and log_channel.enabled:
        await log_channel.log_event(
            bot,
            "🗂 Indexing Started",
            job_id=job["job_id"],
            channel_id=channel_id,
            range=f"{low}->{high}",
            mode=mode,
            started_by=started_by,
        )


@channel_router.channel_post(SupportedMediaFilter())
async def handle_authorized_channel_post(
    message: Message,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    indexer: IndexingWorker,
    tmdb: TMDBClient,
) -> None:
    """Auto-index new media posted in DB_CHANNEL_IDS (env) or MongoDB source channels.

    Triggers Update Channel auto-post ONLY for newly inserted real-time uploads
    (never for bulk /index or /reindex backfills).
    """
    flags = await repos.get_setting("runtime_flags", {}) or {}
    if not flags.get("auto_index_enabled", True):
        return
    allowed_ids = await repos.get_active_db_channel_ids(settings.db_channel_ids)
    if message.chat.id not in allowed_ids:
        return
    primary_db_ids = [int(cid) for cid in (getattr(settings, "db_channel_ids", ()) or ()) if int(cid) != 0]
    primary_dest = primary_db_ids[0] if primary_db_ids else 0
    if primary_dest and int(message.chat.id) not in primary_db_ids and hasattr(indexer, "clone_and_index_message"):
        inserted, _reason = await indexer.clone_and_index_message(
            bot,
            message,
            dest_channel_id=primary_dest,
            source_channel_id=int(message.chat.id),
            source_message_id=int(message.message_id),
        )
    else:
        inserted, _reason = await indexer.index_message(message)
    raw_update_ch = str(getattr(settings, "update_channel_id", "") or "").strip()
    if inserted and raw_update_ch and raw_update_ch != "0":
        lookup_ch = primary_dest if (primary_dest and int(message.chat.id) not in primary_db_ids) else message.chat.id
        file_doc = await repos.db[Collections.FILES].find_one(
            {"channel_id": lookup_ch, "message_id": message.message_id}
        )
        if not file_doc and lookup_ch != message.chat.id:
            file_doc = await repos.db[Collections.FILES].find_one(
                {"channel_id": lookup_ch},
                sort=[("indexed_at", -1)],
            )
        if file_doc:
            task = asyncio.create_task(
                publish_new_upload_to_update_channel(
                    bot,
                    settings=settings,
                    repos=repos,
                    tmdb=tmdb,
                    file_doc=file_doc,
                    source_message=message,
                )
            )
            _AUTOPOST_TASKS.add(task)
            task.add_done_callback(_AUTOPOST_TASKS.discard)


@router.message(_is_forwarded_channel_post)
async def handle_forwarded_channel_for_index(
    message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
) -> None:
    """Show confirmation card when an admin forwards any channel post to the bot."""
    origin = message.forward_origin
    if not isinstance(origin, MessageOriginChannel):
        return
    channel_id = int(origin.chat.id)
    last_msg_id = int(origin.message_id)
    title = escape_html(origin.chat.title or f"Channel {channel_id}")

    active_ids = await repos.get_active_db_channel_ids(settings.db_channel_ids)
    already_db = channel_id in active_ids

    text = (
        "<b>🗂 𝗖𝗛𝗔𝗡𝗡𝗘𝗟 𝗣𝗢𝗦𝗧 𝗗𝗘𝗧𝗘𝗖𝗧𝗘𝗗</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ Channel: <b>{title}</b>\n"
        f"▸ Channel ID: <code>{channel_id}</code>\n"
        f"▸ Detected Last Msg ID: <code>{last_msg_id}</code>\n"
        f"▸ Auto-Index DB Channel: <b>{'Yes' if already_db else 'No'}</b>\n\n"
        "<i>Make sure the bot is an admin in this channel before starting.</i>"
    )
    await message.answer(
        text,
        reply_markup=forward_index_confirm_keyboard(
            channel_id=channel_id,
            last_msg_id=last_msg_id,
            already_db_channel=already_db,
        ),
    )


@router.message(_is_tme_post_link)
async def handle_tme_link_for_index(
    message: Message,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
) -> None:
    """Support pasting a Telegram channel message link to trigger indexing."""
    parsed = parse_telegram_post_link((message.text or "").strip())
    if parsed is None:
        return
    target_ref, last_msg_id = parsed
    title = str(target_ref)
    channel_id: int | None = target_ref if isinstance(target_ref, int) else None

    try:
        chat = await bot.get_chat(target_ref)
        channel_id = int(chat.id)
        title = chat.title or title
    except TelegramAPIError as exc:
        if channel_id is None:
            await message.answer(
                f"⚠️ Could not resolve channel <code>{escape_html(str(target_ref))}</code>: {escape_html(exc)}"
            )
            return

    active_ids = await repos.get_active_db_channel_ids(settings.db_channel_ids)
    already_db = channel_id in active_ids

    await message.answer(
        "<b>🗂 𝗖𝗛𝗔𝗡𝗡𝗘𝗟 𝗟𝗜𝗡𝗞 𝗗𝗘𝗧𝗘𝗖𝗧𝗘𝗗</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ Channel: <b>{escape_html(title)}</b>\n"
        f"▸ Channel ID: <code>{channel_id}</code>\n"
        f"▸ Detected Last Msg ID: <code>{last_msg_id}</code>\n"
        f"▸ Auto-Index DB Channel: <b>{'Yes' if already_db else 'No'}</b>",
        reply_markup=forward_index_confirm_keyboard(
            channel_id=channel_id,
            last_msg_id=last_msg_id,
            already_db_channel=already_db,
        ),
    )


@router.callback_query(F.data.startswith("index:start:"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cb_index_start(
    callback: CallbackQuery,
    bot: Bot,
    settings: Settings,
    indexer: IndexingWorker,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "index")
    if not parts or len(parts) < 4:
        await callback.answer("Invalid indexing parameters.", show_alert=True)
        return
    try:
        channel_id = int(parts[1])
        start_id = int(parts[2])
        end_id = int(parts[3])
    except ValueError:
        await callback.answer("Invalid channel or message ID.", show_alert=True)
        return

    await callback.answer("Starting indexing...")
    chat_id = callback.message.chat.id if callback.message else callback.from_user.id
    if callback.message:
        try:
            await callback.message.edit_text(
                f"🚀 Launching indexing for <code>{channel_id}</code> ({start_id} → {end_id})..."
            )
        except TelegramAPIError:
            pass
    await _launch_indexing_job(
        bot=bot,
        settings=settings,
        indexer=indexer,
        repos=repos,
        log_channel=log_channel,
        chat_id=chat_id,
        started_by=callback.from_user.id,
        channel_id=channel_id,
        start_id=start_id,
        end_id=end_id,
        mode="forward",
    )


@router.callback_query(F.data.startswith("index:range:"))
async def cb_index_custom_range(callback: CallbackQuery, state: FSMContext) -> None:
    parts = parse_callback_data(callback.data, "index")
    if not parts or len(parts) < 3:
        await callback.answer("Invalid range request.", show_alert=True)
        return
    try:
        channel_id = int(parts[1])
        last_msg_id = int(parts[2])
    except ValueError:
        await callback.answer("Invalid channel ID.", show_alert=True)
        return

    await state.set_state(IndexForm.waiting_range)
    await state.update_data(channel_id=channel_id, last_msg_id=last_msg_id)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            f"🔢 Send the custom message ID range for <code>{channel_id}</code>:\n"
            f"Example: <code>100 {last_msg_id}</code> or <code>100-{last_msg_id}</code>\n"
            "Send /cancel to abort.",
            reply_markup=cancel_inline_keyboard(),
        )


@router.message(IndexForm.waiting_range)
async def handle_custom_range_input(
    message: Message,
    state: FSMContext,
    bot: Bot,
    settings: Settings,
    indexer: IndexingWorker,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None = None,
) -> None:
    raw = (message.text or "").strip()
    if raw.lower() == "/cancel":
        await state.clear()
        await message.answer("Custom range indexing cancelled.")
        return

    match = _RANGE_INPUT_RE.match(raw)
    if not match:
        await message.answer(
            "Please send two positive integers, e.g. <code>50 500</code> or <code>50-500</code>.",
            reply_markup=cancel_inline_keyboard(),
        )
        return

    start_id = int(match.group(1))
    end_id = int(match.group(2))
    data: dict[str, Any] = await state.get_data()
    channel_id = int(data.get("channel_id", 0))
    await state.clear()
    if channel_id == 0:
        await message.answer("Session expired. Please forward the channel post again.")
        return

    await _launch_indexing_job(
        bot=bot,
        settings=settings,
        indexer=indexer,
        repos=repos,
        log_channel=log_channel,
        chat_id=message.chat.id,
        started_by=message.from_user.id,
        channel_id=channel_id,
        start_id=start_id,
        end_id=end_id,
        mode="custom_range",
    )


@router.callback_query(F.data.startswith("index:cancel:"))
async def cb_index_cancel(callback: CallbackQuery, indexer: IndexingWorker) -> None:
    parts = parse_callback_data(callback.data, "index")
    if not parts or len(parts) < 2:
        await callback.answer()
        return
    try:
        channel_id = int(parts[1])
    except ValueError:
        await callback.answer("Invalid channel ID.", show_alert=True)
        return
    stopped = indexer.request_stop(channel_id)
    await callback.answer(
        "Stopping indexing job shortly..." if stopped else "No active indexing job for this channel.",
        show_alert=not stopped,
    )


@router.callback_query(F.data == "index:clone:help")
async def cb_index_clone_help(callback: CallbackQuery, settings: Settings) -> None:
    """Explain one-tap Clone & Index to My DB Channel from the Admin Dashboard."""
    primary_db = settings.db_channel_ids[0] if getattr(settings, "db_channel_ids", ()) else 0
    dest_line = f"<code>{primary_db}</code>" if primary_db else "<i>Not configured (set DB_CHANNEL_IDS)</i>"
    text = (
        "<b>📥 𝗖𝗟𝗢𝗡𝗘 &amp; 𝗜𝗡𝗗𝗘𝗫 𝗧𝗢 𝗠𝗬 𝗗𝗕 𝗖𝗛𝗔𝗡𝗡𝗘𝗟</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ Primary DB Channel: {dest_line}\n\n"
        "1. Forward the latest post from any source channel (or paste its <code>t.me</code> link).\n"
        "2. Tap <b>📥 Clone &amp; Index to My DB</b>.\n"
        "3. Duplicates (matching <code>file_unique_id</code> / fingerprint) are automatically <b>skipped</b>.\n"
        "4. Only new files are cloned via <code>copy_message</code> into your DB channel &amp; indexed in MongoDB."
    )
    await safe_edit_or_send(callback, text, reply_markup=admin_back_keyboard())
    await callback.answer()


@router.callback_query(F.data.startswith("index:clone:"))
async def cb_index_clone_start(
    callback: CallbackQuery,
    bot: Bot,
    settings: Settings,
    indexer: IndexingWorker,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None = None,
) -> None:
    """Start bulk Clone & Index from a source channel into the primary DB channel."""
    parts = parse_callback_data(callback.data, "index")
    if not parts or len(parts) < 4:
        await callback.answer("Invalid clone parameters.", show_alert=True)
        return
    try:
        source_channel_id = int(parts[1])
        start_id = int(parts[2])
        end_id = int(parts[3])
    except ValueError:
        await callback.answer("Invalid channel or message ID.", show_alert=True)
        return

    db_ids = [int(cid) for cid in (getattr(settings, "db_channel_ids", ()) or ()) if int(cid) != 0]
    if not db_ids:
        active_ids = await repos.get_active_db_channel_ids(())
        db_ids = [int(cid) for cid in active_ids if int(cid) != 0 and int(cid) != source_channel_id]
    if not db_ids:
        await callback.answer("Configure DB_CHANNEL_IDS first to use Clone & Index.", show_alert=True)
        return
    dest_channel_id = db_ids[0]
    if dest_channel_id == source_channel_id:
        await callback.answer("Source channel is already your primary DB channel.", show_alert=True)
        return

    await callback.answer()
    chat_id = callback.message.chat.id if callback.message else callback.from_user.id
    await _launch_indexing_job(
        bot=bot,
        settings=settings,
        indexer=indexer,
        repos=repos,
        log_channel=log_channel,
        chat_id=chat_id,
        started_by=callback.from_user.id,
        channel_id=source_channel_id,
        start_id=start_id,
        end_id=end_id,
        mode="clone",
        clone_to_channel_id=dest_channel_id,
    )


@router.callback_query(F.data == "index:abort")
async def cb_index_abort(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit_or_send(callback, "❌ Indexing cancelled.", reply_markup=admin_back_keyboard())
    await callback.answer()


@router.message(Command("index"))
async def cmd_start_index(
    message: Message,
    bot: Bot,
    settings: Settings,
    indexer: IndexingWorker,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None = None,
) -> None:
    """Usage: /index <channel_id> <start_msg_id> <end_msg_id> | /index stop <channel_id>"""
    parts = (message.text or "").split()
    if len(parts) == 3 and parts[1].lower() == "stop":
        ch_id = validate_telegram_id(parts[2])
        if ch_id is None:
            await message.answer("Invalid channel ID.")
            return
        stopped = indexer.request_stop(ch_id)
        await message.answer("🛑 Stop requested." if stopped else "No active indexing job for that channel.")
        return

    if len(parts) < 4:
        await message.answer(
            "<b>📥 𝗖𝗛𝗔𝗡𝗡𝗘𝗟 𝗜𝗡𝗗𝗘𝗫𝗜𝗡𝗚</b>\n━━━━━━━━━━━━━━━━\n"
            "▸ <b>Forward-to-Index:</b> Forward the last post from any channel (or paste its <code>t.me</code> link).\n"
            "▸ <b>Manual Range:</b> <code>/index &lt;channel_id&gt; &lt;start_msg_id&gt; &lt;end_msg_id&gt;</code>\n"
            "▸ <b>Stop Job:</b> <code>/index stop &lt;channel_id&gt;</code>"
        )
        return

    ch_id = validate_telegram_id(parts[1])
    if ch_id is None:
        await message.answer("Invalid channel ID.")
        return
    try:
        start_id = int(parts[2])
        end_id = int(parts[3])
    except ValueError:
        await message.answer("Message IDs must be integers.")
        return

    await _launch_indexing_job(
        bot=bot,
        settings=settings,
        indexer=indexer,
        repos=repos,
        log_channel=log_channel,
        chat_id=message.chat.id,
        started_by=message.from_user.id,
        channel_id=ch_id,
        start_id=start_id,
        end_id=end_id,
        mode="bulk",
    )


@router.message(Command("reindex"))
async def cmd_reindex(
    message: Message,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    indexer: IndexingWorker,
    log_channel: LogChannelService | None = None,
) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: <code>/reindex &lt;channel_id&gt; [end_msg_id]</code>")
        return
    ch_id = validate_telegram_id(parts[1])
    if ch_id is None:
        await message.answer("Invalid channel ID.")
        return
    channels = await repos.list_channels(channel_type="source")
    target = next((c for c in channels if int(c["channel_id"]) == ch_id), None)
    if not target and ch_id not in settings.db_channel_ids:
        await message.answer("Channel is not registered as an authorized DB/source channel.")
        return
    default_end = int(target.get("last_message_id", 1)) if target else 1
    end_id = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else max(1, default_end)
    await _launch_indexing_job(
        bot=bot,
        settings=settings,
        indexer=indexer,
        repos=repos,
        log_channel=log_channel,
        chat_id=message.chat.id,
        started_by=message.from_user.id,
        channel_id=ch_id,
        start_id=1,
        end_id=end_id,
        mode="reindex",
    )


@router.callback_query(F.data == "index:jobs")
async def cb_indexing_jobs(callback: CallbackQuery, repos: DatabaseRepositories) -> None:
    jobs = await repos.list_indexing_jobs(limit=8)
    if not jobs:
        text = "<b>📥 𝗜𝗡𝗗𝗘𝗫𝗜𝗡𝗚 𝗝𝗢𝗕𝗦</b>\n━━━━━━━━━━━━━━━━\nNo indexing jobs recorded yet."
    else:
        lines = ["<b>📥 𝗥𝗘𝗖𝗘𝗡𝗧 𝗜𝗡𝗗𝗘𝗫𝗜𝗡𝗚 𝗝𝗢𝗕𝗦</b>\n━━━━━━━━━━━━━━━━\n"]
        for job in jobs:
            lines.append(
                f"▸ <code>{escape_html(job['job_id'])}</code> · {escape_html(job['status']).upper()}\n"
                f"  Channel: <code>{job['channel_id']}</code> · +{job.get('inserted', 0)} new · "
                f"{job.get('duplicates', 0)} dup · {job.get('failed', 0)} fail"
            )
        text = "\n".join(lines)
    await safe_edit_or_send(callback, text, reply_markup=admin_back_keyboard())
    await callback.answer()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
