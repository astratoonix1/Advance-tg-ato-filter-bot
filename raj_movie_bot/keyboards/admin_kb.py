# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Admin dashboard colorful inline keyboards using Telegram ButtonStyle (blue/green/red)."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from keyboards.styles import STYLE_BLUE, STYLE_GREEN, STYLE_RED
from utils.pagination import build_callback_data


def admin_dashboard_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📊 Stats", callback_data="adm:stats", style=STYLE_BLUE),
                InlineKeyboardButton(text="📤 Export CSV/JSON", callback_data="adm:export", style=STYLE_GREEN),
            ],
            [
                InlineKeyboardButton(text="📡 Channels", callback_data="adm:channels", style=STYLE_BLUE),
                InlineKeyboardButton(text="🗂 Indexing Jobs", callback_data="adm:jobs", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text="💳 Pending Payments", callback_data="adm:payments", style=STYLE_GREEN),
                InlineKeyboardButton(text="👥 Recent Users", callback_data="adm:users", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text="⚙️ Bot Settings", callback_data="adm:settings", style=STYLE_BLUE),
                InlineKeyboardButton(text="📜 Activity Logs", callback_data="adm:logs", style=STYLE_RED),
            ],
            [
                InlineKeyboardButton(text="💾 Create Backup", callback_data="adm:backup", style=STYLE_GREEN),
                InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE),
            ],
        ]
    )


def admin_settings_keyboard(*, maintenance_mode: bool, force_sub_enabled: bool, fuzzy_enabled: bool) -> InlineKeyboardMarkup:
    maint_label = "Maintenance: ON" if maintenance_mode else "Maintenance: OFF"
    fsub_label = "Force-Sub: ON" if force_sub_enabled else "Force-Sub: OFF"
    fuzzy_label = "Fuzzy Search: ON" if fuzzy_enabled else "Fuzzy Search: OFF"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=maint_label,
                    callback_data="adm:toggle:maintenance_mode",
                    style=STYLE_RED if maintenance_mode else STYLE_GREEN,
                )
            ],
            [
                InlineKeyboardButton(
                    text=fsub_label,
                    callback_data="adm:toggle:force_sub_enabled",
                    style=STYLE_GREEN if force_sub_enabled else STYLE_RED,
                )
            ],
            [
                InlineKeyboardButton(
                    text=fuzzy_label,
                    callback_data="adm:toggle:fuzzy_search_enabled",
                    style=STYLE_GREEN if fuzzy_enabled else STYLE_RED,
                )
            ],
            [
                InlineKeyboardButton(text="⬅️ Back to Admin", callback_data="adm:dash", style=STYLE_BLUE),
                InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE),
            ],
        ]
    )


def admin_channels_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Refresh Channels", callback_data="adm:channels", style=STYLE_GREEN)],
            [
                InlineKeyboardButton(text="⬅️ Back to Admin", callback_data="adm:dash", style=STYLE_BLUE),
                InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE),
            ],
        ]
    )


def admin_back_keyboard() -> InlineKeyboardMarkup:
    """Consistent navigation footer for admin sub-pages (Users, Jobs, Logs, Backup, Payments)."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⬅️ Back to Admin", callback_data="adm:dash", style=STYLE_BLUE),
                InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE),
            ]
        ]
    )


def admin_payment_review_keyboard(payment_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Approve",
                    callback_data=build_callback_data("payadm", "ok", payment_id),
                    style=STYLE_GREEN,
                ),
                InlineKeyboardButton(
                    text="❌ Reject",
                    callback_data=build_callback_data("payadm", "no", payment_id),
                    style=STYLE_RED,
                ),
            ]
        ]
    )


def confirm_action_keyboard(confirm_cb: str, cancel_cb: str = "adm:dash") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Confirm", callback_data=confirm_cb, style=STYLE_GREEN),
                InlineKeyboardButton(text="Cancel", callback_data=cancel_cb, style=STYLE_RED),
            ]
        ]
    )
