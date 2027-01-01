# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin dashboard, locked Owner/Creator info, plain .json export, deleteall, and owner-only resetdb."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message

from config import Settings
from core.remote_guard import get_cached_creator_config, resolve_operator_identity
from database.collections import Collections
from database.repositories import DatabaseRepositories
from filters.admin import IsOwnerFilter
from keyboards.admin_kb import (
    admin_dashboard_keyboard,
    creator_info_keyboard,
    deleteall_confirm_keyboard,
    resetdb_step1_keyboard,
    resetdb_step2_keyboard,
)
from services.exporter import cleanup_export_files, write_plain_json_exports
from services.stats import StatsService
from utils.log_channel import LogChannelService
from utils.security import escape_html
from utils.telegram_ui import safe_edit_or_send

router = Router(name="admin_dashboard")


def _format_stats_text(snap: dict, settings: Settings) -> str:
    db_state = f"Healthy ({snap.get('database_latency_ms')} ms)" if snap.get("database_ok") else "Unreachable"
    creator = get_cached_creator_config()
    return (
        "<b>🛡 𝗔𝗗𝗠𝗜𝗡 𝗗𝗔𝗦𝗛𝗕𝗢𝗔𝗥𝗗</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ Total Users: <b>{snap['total_users']}</b>\n"
        f"▸ Active Users (7d): <b>{snap['active_users']}</b>\n"
        f"▸ Premium Users: <b>{snap['premium_users']}</b>\n"
        f"▸ Blocked Users: <b>{snap['banned_users']}</b>\n"
        f"▸ Pending Payments: <b>{snap['pending_payments']}</b>\n\n"
        f"▸ Indexed Movies: <b>{snap['total_movies']}</b>\n"
        f"▸ Indexed Files: <b>{snap['total_files']}</b>\n"
        f"▸ Connected Channels: <b>{snap['total_channels']}</b>\n"
        f"▸ Searches Today / Month: <b>{snap['daily_searches']} / {snap['monthly_searches']}</b>\n\n"
        f"▸ Database Health: <b>{db_state}</b>\n"
        f"▸ Cache Backend: <b>{escape_html(snap.get('cache_backend', 'memory'))}</b>\n"
        f"▸ Owner ID (restricted): <code>{settings.owner_id}</code>\n"
        f"▸ Uptime: <b>{escape_html(snap.get('uptime', '0s'))}</b>\n"
        f"▸ Original Creator: @{escape_html(creator.owner)}"
    )


def _format_bytes(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


async def _send_plain_json_export(
    *,
    bot: Bot,
    chat_id: int,
    actor_id: int,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None,
) -> None:
    docs = await repos.export_all_files()
    if not docs:
        await bot.send_message(chat_id, "📂 No saved files found in the database to export.")
        return

    exports = write_plain_json_exports(docs, collection_name=Collections.FILES)
    total_bytes = sum(int(item["size_bytes"]) for item in exports)
    try:
        for item in exports:
            part_label = (
                f" (Part {item['part']}/{item['total_parts']})"
                if int(item["total_parts"]) > 1
                else ""
            )
            caption = (
                f"<b>📥 𝗙𝗜𝗟𝗘𝗦 𝗘𝗫𝗣𝗢𝗥𝗧 (.𝗝𝗦𝗢𝗡){part_label}</b>\n━━━━━━━━━━━━━━━━\n"
                f"▸ Total Files in Part: <b>{item['count']:,}</b>\n"
                f"▸ Size: <b>{_format_bytes(int(item['size_bytes']))}</b>"
            )
            await bot.send_document(
                chat_id=chat_id,
                document=FSInputFile(str(item["path"]), filename=str(item["filename"])),
                caption=caption,
            )
    finally:
        cleanup_export_files(exports)

    await repos.log_activity(
        "files_exported_json",
        f"Admin {actor_id} exported {len(docs)} files ({len(exports)} JSON file(s)).",
        actor_id=actor_id,
    )
    if log_channel and log_channel.enabled:
        await log_channel.log_event(
            bot,
            "📥 Files Exported (.json)",
            actor_id=actor_id,
            total_files=len(docs),
            parts=len(exports),
            total_size=_format_bytes(total_bytes),
        )


@router.message(Command("admin"))
@router.message(Command("stats"))
async def cmd_admin_dashboard(
    message: Message,
    stats_service: StatsService,
    settings: Settings,
    is_owner: bool = False,
) -> None:
    snap = await stats_service.snapshot()
    await message.answer(
        _format_stats_text(snap, settings),
        reply_markup=admin_dashboard_keyboard(is_owner=is_owner),
    )


@router.callback_query(F.data.in_({"admin:dash", "admin:stats"}))
async def cb_admin_dashboard(
    callback: CallbackQuery,
    stats_service: StatsService,
    settings: Settings,
    is_owner: bool = False,
) -> None:
    snap = await stats_service.snapshot()
    await safe_edit_or_send(
        callback,
        _format_stats_text(snap, settings),
        reply_markup=admin_dashboard_keyboard(is_owner=is_owner),
    )
    await callback.answer()


@router.callback_query(F.data == "admin:creator")
async def cb_creator_info(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
) -> None:
    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)
    verified_badge = "✅ Verified" if ident["creator_verified"] == "true" else "ℹ️ Local Fallback"
    text = (
        "<b>👑 𝗢𝗪𝗡𝗘𝗥 / 𝗖𝗥𝗘𝗔𝗧𝗢𝗥 𝗜𝗡𝗙𝗢</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ Original Creator: <a href=\"{escape_html(ident['creator_url'])}\">@{escape_html(ident['creator_handle'])}</a>\n"
        f"▸ Integrity Status: <b>{verified_badge}</b>\n"
        f"▸ Movie Group: {escape_html(ident['creator_movie_group'])}\n"
        f"▸ Update Channel: {escape_html(ident['creator_update_channel'])}\n"
        f"▸ Support Group: {escape_html(ident['creator_support_group'])}\n\n"
        "<i>This creator attribution block is locked and sourced from verified remote configuration.</i>"
    )
    kb = creator_info_keyboard(
        creator_url=ident["creator_url"],
        movie_group=ident["creator_movie_group"],
        update_channel=ident["creator_update_channel"],
        support_group=ident["creator_support_group"],
    )
    from aiogram.types import FSInputFile
    from branding import resolve_developer_photo_path
    from utils.ui import render_screen

    photo_candidates: list[object] = []
    if settings.developer_photo_url:
        photo_candidates.append(settings.developer_photo_url)
    dev_path = resolve_developer_photo_path()
    if dev_path is not None:
        photo_candidates.append(FSInputFile(str(dev_path.resolve())))

    shown = False
    for candidate in photo_candidates:
        try:
            await render_screen(callback, text=text, reply_markup=kb, photo=candidate, preserve_media=True)
            shown = True
            break
        except Exception:
            continue
    if not shown:
        await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.message(Command("exportfiles"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cmd_export_files(
    message: Message,
    bot: Bot,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None = None,
) -> None:
    await message.answer("⏳ Preparing plain <code>.json</code> export of all saved files...")
    await _send_plain_json_export(
        bot=bot,
        chat_id=message.chat.id,
        actor_id=message.from_user.id,
        repos=repos,
        log_channel=log_channel,
    )


@router.callback_query(F.data == "export:json")
async def cb_export_files_json(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None = None,
) -> None:
    await callback.answer("Preparing JSON export...")
    chat_id = callback.message.chat.id if callback.message else callback.from_user.id
    await _send_plain_json_export(
        bot=bot,
        chat_id=chat_id,
        actor_id=callback.from_user.id,
        repos=repos,
        log_channel=log_channel,
    )


@router.callback_query(F.data == "admin:export")
async def cb_export_stats(callback: CallbackQuery, stats_service: StatsService) -> None:
    await callback.answer("Preparing stats export...")
    json_bytes = await stats_service.export_json_bytes()
    csv_bytes = await stats_service.export_csv_bytes()
    if callback.message:
        await callback.message.answer_document(
            BufferedInputFile(json_bytes, filename="raj_movie_stats.json"),
            caption="📊 Statistics export (JSON)",
        )
        await callback.message.answer_document(
            BufferedInputFile(csv_bytes, filename="raj_movie_stats.csv"),
            caption="📊 Statistics export (CSV)",
        )


@router.message(Command("deleteall"))
async def cmd_delete_all(message: Message, repos: DatabaseRepositories) -> None:
    total = await repos.count_all_files()
    await message.answer(
        f"<b>🗑 𝗗𝗘𝗟𝗘𝗧𝗘 𝗔𝗟𝗟 𝗜𝗡𝗗𝗘𝗫𝗘𝗗 𝗙𝗜𝗟𝗘𝗦?</b>\n━━━━━━━━━━━━━━━━\n"
        f"This will permanently remove <b>{total:,}</b> saved file document(s) from the database.\n"
        "Users, settings, and channels will be kept.\n\n"
        "<i>Recommended: download a JSON backup first.</i>",
        reply_markup=deleteall_confirm_keyboard(),
    )


@router.callback_query(F.data == "deleteall:prompt")
async def cb_deleteall_prompt(callback: CallbackQuery, repos: DatabaseRepositories) -> None:
    total = await repos.count_all_files()
    await safe_edit_or_send(
        callback,
        f"<b>🗑 𝗗𝗘𝗟𝗘𝗧𝗘 𝗔𝗟𝗟 𝗜𝗡𝗗𝗘𝗫𝗘𝗗 𝗙𝗜𝗟𝗘𝗦?</b>\n━━━━━━━━━━━━━━━━\n"
        f"This will permanently remove <b>{total:,}</b> saved file document(s).\n"
        "Users, settings, and channels will remain intact.\n\n"
        "<i>Recommended: export JSON before deleting.</i>",
        reply_markup=deleteall_confirm_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "deleteall:confirm")
async def cb_deleteall_confirm(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None = None,
    is_owner: bool = False,
) -> None:
    deleted = await repos.delete_all_files()
    await repos.log_activity(
        "files_deleted_all",
        f"Admin {callback.from_user.id} wiped {deleted} indexed files.",
        level="WARNING",
        actor_id=callback.from_user.id,
    )
    if log_channel and log_channel.enabled:
        await log_channel.log_event(
            bot,
            "🗑 All Files Deleted",
            actor_id=callback.from_user.id,
            deleted_files=deleted,
        )
    await safe_edit_or_send(
        callback,
        f"✅ Deleted <b>{deleted:,}</b> indexed file document(s).",
        reply_markup=admin_dashboard_keyboard(is_owner=is_owner),
    )
    await callback.answer("All files deleted.")


@router.message(Command("resetdb"), IsOwnerFilter())
async def cmd_reset_db(message: Message) -> None:
    await message.answer(
        "<b>⚠️ 𝗙𝗨𝗟𝗟 𝗗𝗔𝗧𝗔𝗕𝗔𝗦𝗘 𝗥𝗘𝗦𝗘𝗧 (𝗢𝗪𝗡𝗘𝗥 𝗢𝗡𝗟𝗬)</b>\n━━━━━━━━━━━━━━━━\n"
        "Step 1 of 2: This will erase files, movies, users, search history, payments, "
        "premium records, broadcasts, logs, jobs, and custom settings, then re-seed defaults.\n\n"
        "<i>Strongly recommended: export JSON before proceeding.</i>",
        reply_markup=resetdb_step1_keyboard(),
    )


@router.callback_query(F.data == "resetdb:prompt", IsOwnerFilter())
async def cb_resetdb_prompt(callback: CallbackQuery) -> None:
    await safe_edit_or_send(
        callback,
        "<b>⚠️ 𝗙𝗨𝗟𝗟 𝗗𝗔𝗧𝗔𝗕𝗔𝗦𝗘 𝗥𝗘𝗦𝗘𝗧 (𝗢𝗪𝗡𝗘𝗥 𝗢𝗡𝗟𝗬)</b>\n━━━━━━━━━━━━━━━━\n"
        "Step 1 of 2: This will wipe all user-data collections and re-seed default settings/plans.\n\n"
        "<i>Strongly recommended: export JSON first.</i>",
        reply_markup=resetdb_step1_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "resetdb:step2", IsOwnerFilter())
async def cb_resetdb_step2(callback: CallbackQuery) -> None:
    await safe_edit_or_send(
        callback,
        "<b>🚨 𝗙𝗜𝗡𝗔𝗟 𝗪𝗔𝗥𝗡𝗜𝗡𝗚 — 𝗙𝗨𝗟𝗟 𝗗𝗔𝗧𝗔𝗕𝗔𝗦𝗘 𝗪𝗜𝗣𝗘</b>\n━━━━━━━━━━━━━━━━\n"
        "Step 2 of 2: This action cannot be undone. Tap below only if you are sure.",
        reply_markup=resetdb_step2_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "resetdb:confirm", IsOwnerFilter())
async def cb_resetdb_confirm(
    callback: CallbackQuery,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None = None,
) -> None:
    deleted = await repos.reset_full_database(settings)
    summary = ", ".join(f"{k}={v}" for k, v in deleted.items() if v > 0) or "all collections already empty"
    if log_channel and log_channel.enabled:
        await log_channel.log_event(
            bot,
            "🚨 Full Database Reset",
            owner_id=callback.from_user.id,
            deleted=summary[:250],
        )
    await safe_edit_or_send(
        callback,
        f"✅ Full database reset complete and defaults re-seeded.\n\n<code>{escape_html(summary)}</code>",
        reply_markup=admin_dashboard_keyboard(is_owner=True),
    )
    await callback.answer("Database reset complete.")

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
