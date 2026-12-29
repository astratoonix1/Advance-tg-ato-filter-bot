# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Admin dashboard, statistics overview, and JSON/CSV export handlers."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from branding import DEVELOPER_HTML_LINK
from config import Settings
from keyboards.admin_kb import admin_dashboard_keyboard
from services.stats import StatsService
from utils.security import escape_html
from utils.telegram_ui import safe_edit_or_send

router = Router(name="admin_dashboard")


def _format_stats_text(snap: dict, settings: Settings) -> str:
    db_state = f"Healthy ({snap.get('database_latency_ms')} ms)" if snap.get("database_ok") else "Unreachable"
    return (
        "<b>🛡 Admin Dashboard</b>\n\n"
        f"• Total Users: <b>{snap['total_users']}</b>\n"
        f"• Active Users (7d): <b>{snap['active_users']}</b>\n"
        f"• Premium Users: <b>{snap['premium_users']}</b>\n"
        f"• Banned Users: <b>{snap['banned_users']}</b>\n"
        f"• Pending Payments: <b>{snap['pending_payments']}</b>\n\n"
        f"• Indexed Movies: <b>{snap['total_movies']}</b>\n"
        f"• Indexed Files: <b>{snap['total_files']}</b>\n"
        f"• Connected Channels: <b>{snap['total_channels']}</b>\n"
        f"• Searches Today / Month: <b>{snap['daily_searches']} / {snap['monthly_searches']}</b>\n\n"
        f"• Database Health: <b>{db_state}</b>\n"
        f"• Cache Backend: <b>{escape_html(snap.get('cache_backend', 'memory'))}</b>\n"
        f"• Owner ID (restricted): <code>{settings.owner_id}</code>\n"
        f"• Uptime: <b>{escape_html(snap.get('uptime', '0s'))}</b>\n"
        f"• Developer Credit: {DEVELOPER_HTML_LINK}"
    )


@router.message(Command("admin"))
@router.message(Command("stats"))
async def cmd_admin_dashboard(message: Message, stats_service: StatsService, settings: Settings) -> None:
    snap = await stats_service.snapshot()
    await message.answer(_format_stats_text(snap, settings), reply_markup=admin_dashboard_keyboard())


@router.callback_query(F.data.in_({"adm:dash", "adm:stats"}))
async def cb_admin_dashboard(callback: CallbackQuery, stats_service: StatsService, settings: Settings) -> None:
    snap = await stats_service.snapshot()
    await safe_edit_or_send(
        callback,
        _format_stats_text(snap, settings),
        reply_markup=admin_dashboard_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "adm:export")
async def cb_export_stats(callback: CallbackQuery, stats_service: StatsService) -> None:
    await callback.answer("Preparing export...")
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
