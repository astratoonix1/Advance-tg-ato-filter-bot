# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin backup, restore, and activity/error log inspection handlers."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, FSInputFile, Message

from database.backup import BackupManager
from database.repositories import DatabaseRepositories
from filters.admin import IsOwnerFilter
from keyboards.admin_kb import admin_back_keyboard
from utils.logging_setup import get_ring_log_handler
from utils.security import escape_html
from utils.telegram_ui import safe_edit_or_send

router = Router(name="admin_maintenance")


@router.message(Command("backup"), IsOwnerFilter())
async def cmd_backup(message: Message, backup_manager: BackupManager, repos: DatabaseRepositories) -> None:
    info = await backup_manager.create_backup()
    await repos.log_activity(
        "backup_created",
        f"Backup {info['filename']} ({info['total_documents']} docs).",
        actor_id=message.from_user.id,
    )
    await message.answer_document(
        FSInputFile(info["path"], filename=info["filename"]),
        caption=(
            f"<b>💾 𝗕𝗔𝗖𝗞𝗨𝗣 𝗖𝗥𝗘𝗔𝗧𝗘𝗗</b>\n━━━━━━━━━━━━━━━━\n"
            f"Docs: <b>{info['total_documents']}</b>\n"
            f"SHA-256: <code>{info['sha256'][:16]}...</code>"
        ),
    )


@router.callback_query(F.data == "admin:backup")
async def cb_backup(callback: CallbackQuery, backup_manager: BackupManager, repos: DatabaseRepositories) -> None:
    await callback.answer("Creating backup...")
    info = await backup_manager.create_backup()
    await repos.log_activity(
        "backup_created",
        f"Backup {info['filename']} ({info['total_documents']} docs).",
        actor_id=callback.from_user.id,
    )
    if callback.message:
        await callback.message.answer(
            f"💾 Backup created: <code>{escape_html(info['filename'])}</code> "
            f"({info['total_documents']} docs, {info['size_bytes']} bytes).",
            reply_markup=admin_back_keyboard(),
        )


@router.message(Command("restore"), IsOwnerFilter())

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cmd_restore(message: Message, backup_manager: BackupManager, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2:
        available = backup_manager.list_backups()[:5]
        listing = "\n".join(f"▸ <code>{b['filename']}</code>" for b in available) or "No backups available."
        await message.answer(f"Usage: <code>/restore &lt;filename&gt;</code>\n\nAvailable:\n{listing}")
        return
    try:
        result = await backup_manager.restore_backup(parts[1], replace_existing=False)
    except Exception as exc:
        await message.answer(f"Restore failed: {escape_html(exc)}")
        return
    await repos.log_activity(
        "backup_restored",
        f"Restored {result['filename']} ({result['total_restored']} docs).",
        actor_id=message.from_user.id,
    )
    await message.answer(
        f"✅ Restored <code>{escape_html(result['filename'])}</code> "
        f"(<b>{result['total_restored']}</b> documents)."
    )


@router.message(Command("logs"))
async def cmd_logs(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split()
    level = parts[1].upper() if len(parts) >= 2 and parts[1].upper() in ("INFO", "WARNING", "ERROR") else None
    ring = get_ring_log_handler()
    lines = ring.tail(limit=15, level_filter=level) if ring else []
    if not lines:
        db_logs = await repos.list_activity_logs(level=level, limit=12)
        rendered = "\n".join(
            f"[{escape_html(item.get('level', 'INFO'))}] {escape_html(item.get('message', ''))}"
            for item in db_logs
        )
    else:
        rendered = "\n".join(escape_html(line) for line in lines)
    text = f"<b>📜 Recent Logs</b>\n<pre>{rendered or 'No log entries recorded.'}</pre>"
    await message.answer(text[:3900])


@router.callback_query(F.data == "admin:logs")
async def cb_logs(callback: CallbackQuery, repos: DatabaseRepositories) -> None:
    db_logs = await repos.list_activity_logs(limit=12)
    body = "\n".join(
        f"▸ [{escape_html(item.get('level', 'INFO'))}] {escape_html(item.get('message', ''))}"
        for item in db_logs
    )
    await safe_edit_or_send(
        callback,
        f"<b>📜 𝗔𝗖𝗧𝗜𝗩𝗜𝗧𝗬 𝗟𝗢𝗚𝗦</b>\n━━━━━━━━━━━━━━━━\n{body or 'No events yet.'}"[:3900],
        reply_markup=admin_back_keyboard(),
    )
    await callback.answer()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
