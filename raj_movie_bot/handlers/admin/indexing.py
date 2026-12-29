# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Authorized channel auto-indexing, bulk indexing, stop, and reindexing handlers."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from config import Settings
from database.repositories import DatabaseRepositories
from filters.content import SupportedMediaFilter
from indexing.worker import IndexingWorker
from keyboards.admin_kb import admin_back_keyboard
from utils.security import escape_html, validate_telegram_id
from utils.telegram_ui import safe_edit_or_send

channel_router = Router(name="channel_auto_index")
router = Router(name="admin_indexing")


@channel_router.channel_post(SupportedMediaFilter())
async def handle_authorized_channel_post(
    message: Message,
    repos: DatabaseRepositories,
    indexer: IndexingWorker,
) -> None:
    """Automatically index new media posted to registered authorized source channels."""
    flags = await repos.get_setting("runtime_flags", {}) or {}
    if not flags.get("auto_index_enabled", True):
        return
    channels = await repos.list_channels(channel_type="source", enabled_only=True)
    allowed_ids = {int(c["channel_id"]) for c in channels}
    if message.chat.id not in allowed_ids:
        return
    await indexer.index_message(message)


@router.message(Command("index"))
async def cmd_start_index(
    message: Message,
    bot: Bot,
    settings: Settings,
    indexer: IndexingWorker,
    repos: DatabaseRepositories,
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
            "Usage:\n"
            "<code>/index &lt;channel_id&gt; &lt;start_msg_id&gt; &lt;end_msg_id&gt;</code>\n"
            "<code>/index stop &lt;channel_id&gt;</code>"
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
    if indexer.is_running(ch_id):
        await message.answer("An indexing job is already running for this channel.")
        return

    job = await indexer.start_bulk_index(
        bot=bot,
        channel_id=ch_id,
        start_msg_id=start_id,
        end_msg_id=end_id,
        started_by=message.from_user.id,
        log_channel_id=settings.log_channel_id,
        mode="bulk",
    )
    await repos.log_activity(
        "indexing_started",
        f"Started bulk job {job['job_id']} for channel {ch_id} ({start_id}-{end_id}).",
        actor_id=message.from_user.id,
    )
    await message.answer(
        f"🗂 Started bulk indexing job <code>{job['job_id']}</code>\n"
        f"Channel: <code>{ch_id}</code> · Range: {start_id}..{end_id}\n"
        f"Stop anytime with <code>/index stop {ch_id}</code>"
    )


@router.message(Command("reindex"))
async def cmd_reindex(
    message: Message,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    indexer: IndexingWorker,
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
    if not target:
        await message.answer("Channel is not registered as an authorized source channel.")
        return
    end_id = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else max(1, int(target.get("last_message_id", 1)))
    job = await indexer.start_bulk_index(
        bot=bot,
        channel_id=ch_id,
        start_msg_id=1,
        end_msg_id=end_id,
        started_by=message.from_user.id,
        log_channel_id=settings.log_channel_id,
        mode="reindex",
    )
    await message.answer(
        f"🔄 Started reindexing job <code>{job['job_id']}</code> for channel <code>{ch_id}</code> (1..{end_id})."
    )


@router.callback_query(F.data == "adm:jobs")
async def cb_indexing_jobs(callback: CallbackQuery, repos: DatabaseRepositories) -> None:
    jobs = await repos.list_indexing_jobs(limit=8)
    if not jobs:
        text = "<b>Indexing Jobs</b>\n\nNo indexing jobs recorded yet."
    else:
        lines = ["<b>Recent Indexing Jobs</b>\n"]
        for job in jobs:
            lines.append(
                f"• <code>{escape_html(job['job_id'])}</code> · {escape_html(job['status']).upper()}\n"
                f"  Channel: <code>{job['channel_id']}</code> · +{job.get('inserted', 0)} new · "
                f"{job.get('duplicates', 0)} dup · {job.get('failed', 0)} fail"
            )
        text = "\n".join(lines)
    await safe_edit_or_send(callback, text, reply_markup=admin_back_keyboard())
    await callback.answer()
