# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin dashboard, indexing, export, wipe, user management, and owner-info keyboards."""

from __future__ import annotations

from typing import Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from keyboards.styles import (
    BUTTON_STYLE_COLORFUL,
    STYLE_BLUE,
    STYLE_GREEN,
    STYLE_RED,
    apply_button_style_mode,
    make_cancel_button,
    normalize_button_style_mode,
)
from utils.pagination import build_callback_data


def admin_dashboard_keyboard(*, is_owner: bool = False) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(text="📊 Stats", callback_data="admin:stats", style=STYLE_BLUE),
            InlineKeyboardButton(text="📥 Export All Files (.json)", callback_data="export:json", style=STYLE_GREEN),
        ],
        [
            InlineKeyboardButton(text="📡 DB Channels", callback_data="channels:list", style=STYLE_BLUE),
            InlineKeyboardButton(text="🗂 Indexing Jobs", callback_data="index:jobs", style=STYLE_BLUE),
        ],
        [
            InlineKeyboardButton(text="📥 Clone & Index to DB", callback_data="index:clone:help", style=STYLE_GREEN),
        ],
        [
            InlineKeyboardButton(text="👥 Manage Users", callback_data="users:list:1", style=STYLE_BLUE),
            InlineKeyboardButton(text="💳 Pending Payments", callback_data="admin:payments", style=STYLE_GREEN),
        ],
        [
            InlineKeyboardButton(text="⚙️ Bot Settings", callback_data="admin:settings", style=STYLE_BLUE),
            InlineKeyboardButton(text="📜 Activity Logs", callback_data="admin:logs", style=STYLE_BLUE),
        ],
        [
            InlineKeyboardButton(text="🎁 Free Trial", callback_data="admin:trial", style=STYLE_GREEN),
            InlineKeyboardButton(text="💾 Gzip Backup", callback_data="admin:backup", style=STYLE_BLUE),
        ],
        [
            InlineKeyboardButton(text="📣 Broadcast", callback_data="admin:broadcast", style=STYLE_GREEN),
            InlineKeyboardButton(text="👑 Owner / Creator Info", callback_data="admin:creator", style=STYLE_BLUE),
        ],
        [
            InlineKeyboardButton(text="🗑 Delete All Files", callback_data="deleteall:prompt", style=STYLE_RED),
        ],
    ]
    if is_owner:
        rows[-1].append(
            InlineKeyboardButton(text="⚠️ Reset Full Database", callback_data="resetdb:prompt", style=STYLE_RED)
        )
    rows.append([InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_settings_keyboard(
    *,
    maintenance_mode: bool,
    force_sub_enabled: bool,
    fuzzy_enabled: bool,
    tmdb_banner_enabled: bool = True,
    update_channel_autopost: bool = True,
    button_style_mode: str = BUTTON_STYLE_COLORFUL,
    protect_content: bool = False,
    ai_assistant_enabled: bool = True,
    group_chat_mode: bool = True,
    private_chat_mode: bool = True,
) -> InlineKeyboardMarkup:
    maint_label = "Maintenance: ON" if maintenance_mode else "Maintenance: OFF"
    fsub_label = "Force-Sub: ON" if force_sub_enabled else "Force-Sub: OFF"
    fuzzy_label = "Fuzzy Search: ON" if fuzzy_enabled else "Fuzzy Search: OFF"
    tmdb_banner_label = (
        "🖼 TMDB Poster: ON" if tmdb_banner_enabled else "🖼 TMDB Poster: OFF"
    )
    autopost_label = (
        "📢 Update Channel Autopost: ON"
        if update_channel_autopost
        else "📢 Update Channel Autopost: OFF"
    )
    protect_label = "🔒 Protect Content: ON" if protect_content else "🔓 Protect Content: OFF"
    ai_label = "🤖 AI Assistant: ON" if ai_assistant_enabled else "🤖 AI Assistant: OFF"
    group_mode_label = "👥 Group Mode: ON" if group_chat_mode else "👥 Group Mode: OFF"
    private_mode_label = "💬 Private Mode: ON" if private_chat_mode else "💬 Private Mode: OFF"
    normalized_style = normalize_button_style_mode(button_style_mode)
    is_colorful = normalized_style == BUTTON_STYLE_COLORFUL
    btn_style_label = "🎨 Buttons: Colorful" if is_colorful else "⚪ Buttons: Clean White"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=group_mode_label,
                    callback_data="admin:toggle:group_chat_mode",
                    style=STYLE_GREEN if group_chat_mode else STYLE_RED,
                ),
                InlineKeyboardButton(
                    text=private_mode_label,
                    callback_data="admin:toggle:private_chat_mode",
                    style=STYLE_GREEN if private_chat_mode else STYLE_RED,
                ),
            ],
            [
                InlineKeyboardButton(
                    text=maint_label,
                    callback_data="admin:toggle:maintenance_mode",
                    style=STYLE_RED if maintenance_mode else STYLE_GREEN,
                )
            ],
            [
                InlineKeyboardButton(
                    text=fsub_label,
                    callback_data="admin:toggle:force_sub_enabled",
                    style=STYLE_GREEN if force_sub_enabled else STYLE_RED,
                )
            ],
            [
                InlineKeyboardButton(
                    text=fuzzy_label,
                    callback_data="admin:toggle:fuzzy_search_enabled",
                    style=STYLE_GREEN if fuzzy_enabled else STYLE_RED,
                )
            ],
            [
                InlineKeyboardButton(
                    text=tmdb_banner_label,
                    callback_data="admin:toggle:tmdb_banner_enabled",
                    style=STYLE_GREEN if tmdb_banner_enabled else STYLE_RED,
                )
            ],
            [
                InlineKeyboardButton(
                    text=protect_label,
                    callback_data="admin:toggle:protect_content",
                    style=STYLE_GREEN if protect_content else STYLE_RED,
                )
            ],
            [
                InlineKeyboardButton(
                    text=ai_label,
                    callback_data="admin:toggle:ai_assistant_enabled",
                    style=STYLE_GREEN if ai_assistant_enabled else STYLE_RED,
                )
            ],
            [
                InlineKeyboardButton(
                    text=btn_style_label,
                    callback_data="admin:toggle:button_style_mode",
                    style=STYLE_GREEN if is_colorful else STYLE_BLUE,
                )
            ],
            [
                InlineKeyboardButton(
                    text=autopost_label,
                    callback_data="admin:toggle:update_channel_autopost",
                    style=STYLE_GREEN if update_channel_autopost else STYLE_RED,
                )
            ],
            [
                InlineKeyboardButton(text="⬅️ Back to Admin", callback_data="admin:dash", style=STYLE_BLUE),
                InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE),
            ],
        ]
    )
    return apply_button_style_mode(kb, normalized_style)


def admin_channels_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Refresh Channels", callback_data="channels:list", style=STYLE_GREEN)],
            [
                InlineKeyboardButton(text="⬅️ Back to Admin", callback_data="admin:dash", style=STYLE_BLUE),
                InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE),
            ],
        ]
    )


def admin_back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⬅️ Back to Admin", callback_data="admin:dash", style=STYLE_BLUE),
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


def forward_index_confirm_keyboard(
    *,
    channel_id: int,
    last_msg_id: int,
    already_db_channel: bool = True,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=f"✅ Yes, Start Indexing (1 → {last_msg_id})",
                callback_data=build_callback_data("index", "start", channel_id, 1, last_msg_id),
                style=STYLE_GREEN,
            )
        ],
        [
            InlineKeyboardButton(
                text="🔢 Set Custom Range (Start–End)",
                callback_data=build_callback_data("index", "range", channel_id, last_msg_id),
                style=STYLE_BLUE,
            )
        ],
    ]
    if not already_db_channel:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"📥 Clone & Index to My DB (1 → {last_msg_id})",
                    callback_data=build_callback_data("index", "clone", channel_id, 1, last_msg_id),
                    style=STYLE_GREEN,
                )
            ]
        )
        rows.append(
            [
                InlineKeyboardButton(
                    text="➕ Add as Auto-Index DB Channel",
                    callback_data=build_callback_data("channels", "adddb", channel_id),
                    style=STYLE_BLUE,
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="❌ Cancel", callback_data="index:abort", style=STYLE_RED)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def indexing_cancel_keyboard(channel_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🛑 Cancel Indexing",
                    callback_data=build_callback_data("index", "cancel", channel_id),
                    style=STYLE_RED,
                )
            ]
        ]
    )


def deleteall_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📥 Export JSON First", callback_data="export:json", style=STYLE_GREEN)],
            [
                InlineKeyboardButton(text="✅ Yes, Confirm Delete", callback_data="deleteall:confirm", style=STYLE_RED),
                InlineKeyboardButton(text="❌ Cancel", callback_data="admin:dash", style=STYLE_BLUE),
            ],
        ]
    )


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def resetdb_step1_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📥 Export JSON First", callback_data="export:json", style=STYLE_GREEN)],
            [
                InlineKeyboardButton(text="⚠️ Continue to Final Wipe", callback_data="resetdb:step2", style=STYLE_RED),
                InlineKeyboardButton(text="❌ Cancel", callback_data="admin:dash", style=STYLE_BLUE),
            ],
        ]
    )


def resetdb_step2_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🚨 CONFIRM FULL WIPE", callback_data="resetdb:confirm", style=STYLE_RED)],
            [InlineKeyboardButton(text="❌ Cancel", callback_data="admin:dash", style=STYLE_BLUE)],
        ]
    )


def users_list_keyboard(
    users: Sequence[dict],
    *,
    page: int,
    total_pages: int,
    mode: str = "all",
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="All Users" if mode != "all" else "• All Users",
                callback_data="users:list:1",
                style=STYLE_GREEN if mode == "all" else STYLE_BLUE,
            ),
            InlineKeyboardButton(
                text="Blocked Users" if mode != "blocked" else "• Blocked Users",
                callback_data="users:blocked:1",
                style=STYLE_RED if mode == "blocked" else STYLE_BLUE,
            ),
        ],
        [
            InlineKeyboardButton(text="🔎 Find by User ID", callback_data="users:search", style=STYLE_BLUE),
        ],
    ]
    for u in users[:8]:
        uid = int(u["user_id"])
        name = str(u.get("first_name") or "User")[:22]
        blocked = bool(u.get("is_blocked") or u.get("is_banned"))
        tag = "🚫" if blocked else "👤"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{tag} {name} ({uid})",
                    callback_data=build_callback_data("users", "view", uid),
                    style=STYLE_RED if blocked else STYLE_BLUE,
                )
            ]
        )

    nav: list[InlineKeyboardButton] = []
    prefix = "blocked" if mode == "blocked" else "list"
    if page > 1:
        nav.append(
            InlineKeyboardButton(
                text="◀ Prev", callback_data=build_callback_data("users", prefix, page - 1), style=STYLE_BLUE
            )
        )
    nav.append(InlineKeyboardButton(text=f"{page}/{max(1, total_pages)}", callback_data="noop", style=STYLE_BLUE))
    if page < total_pages:
        nav.append(
            InlineKeyboardButton(
                text="Next ▶", callback_data=build_callback_data("users", prefix, page + 1), style=STYLE_BLUE
            )
        )
    rows.append(nav)
    rows.append(
        [
            InlineKeyboardButton(text="⬅️ Back to Admin", callback_data="admin:dash", style=STYLE_BLUE),
            InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def user_detail_keyboard(
    user_id: int,
    *,
    is_blocked: bool,
    protected: bool = False,
    is_vip: bool = False,
    protect_content: bool = False,
    has_premium: bool = False,
    has_trial: bool = False,
) -> InlineKeyboardMarkup:
    del has_premium, has_trial
    rows: list[list[InlineKeyboardButton]] = []
    if not protected:
        block_btn = (
            InlineKeyboardButton(
                text="✅ Unblock",
                callback_data=build_callback_data("users", "unblock", user_id),
                style=STYLE_GREEN,
            )
            if is_blocked
            else InlineKeyboardButton(
                text="🚫 Block",
                callback_data=build_callback_data("users", "block", user_id),
                style=STYLE_RED,
            )
        )
        rows.append(
            [
                block_btn,
                InlineKeyboardButton(
                    text="🔄 Reset Credits / Redeem",
                    callback_data=build_callback_data("users", "resetcred", user_id),
                    style=STYLE_BLUE,
                ),
            ]
        )
        rows.append(
            [
                InlineKeyboardButton(
                    text="❌ Un-Premium",
                    callback_data=build_callback_data("users", "unprem", user_id),
                    style=STYLE_RED,
                ),
                InlineKeyboardButton(
                    text="🗑️ Remove Trial",
                    callback_data=build_callback_data("users", "rmtrial", user_id),
                    style=STYLE_RED,
                ),
            ]
        )
    vip_btn = InlineKeyboardButton(
        text="👑 Remove VIP" if is_vip else "👑 Mark VIP",
        callback_data=build_callback_data("users", "vip", user_id),
        style=STYLE_RED if is_vip else STYLE_GREEN,
    )
    protect_btn = InlineKeyboardButton(
        text="🔒 Protect: ON" if protect_content else "🔓 Protect: OFF",
        callback_data=build_callback_data("users", "protect", user_id),
        style=STYLE_GREEN if protect_content else STYLE_RED,
    )
    rows.append([vip_btn, protect_btn])
    if not protected:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🗑 Delete User",
                    callback_data=build_callback_data("users", "delprompt", user_id),
                    style=STYLE_RED,
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="⚙️ More Options »",
                callback_data=build_callback_data("users", "more", user_id),
                style=STYLE_BLUE,
            )
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(text="⬅️ Back to Users", callback_data="users:list:1", style=STYLE_BLUE),
            InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def user_more_options_keyboard(
    user_id: int,
    *,
    stream_online_enabled: bool = True,
    is_muted: bool = False,
    warnings: int = 0,
    has_premium: bool = False,
    has_note: bool = False,
) -> InlineKeyboardMarkup:
    """Clean sub-menu keyboard for advanced per-user admin controls."""
    del is_muted, has_premium
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(text="➕ +5", callback_data=build_callback_data("users", "bcred", user_id, 5), style=STYLE_GREEN),
            InlineKeyboardButton(text="➕ +10", callback_data=build_callback_data("users", "bcred", user_id, 10), style=STYLE_GREEN),
            InlineKeyboardButton(text="➖ -5", callback_data=build_callback_data("users", "bcred", user_id, -5), style=STYLE_RED),
            InlineKeyboardButton(text="✏️ Credits", callback_data=build_callback_data("users", "bcredcustom", user_id), style=STYLE_BLUE),
        ],
        [
            InlineKeyboardButton(text="⏳ +1d", callback_data=build_callback_data("users", "pday", user_id, 1), style=STYLE_GREEN),
            InlineKeyboardButton(text="⏳ +7d", callback_data=build_callback_data("users", "pday", user_id, 7), style=STYLE_GREEN),
            InlineKeyboardButton(text="⏳ -1d", callback_data=build_callback_data("users", "pday", user_id, -1), style=STYLE_RED),
            InlineKeyboardButton(text="✏️ Days", callback_data=build_callback_data("users", "pdaycustom", user_id), style=STYLE_BLUE),
        ],
        [
            InlineKeyboardButton(text="📩 Direct Message (DM)", callback_data=build_callback_data("users", "dm", user_id), style=STYLE_BLUE),
            InlineKeyboardButton(
                text="📺 Stream: ON" if stream_online_enabled else "🔒 Stream: OFF",
                callback_data=build_callback_data("users", "stream", user_id),
                style=STYLE_GREEN if stream_online_enabled else STYLE_RED,
            ),
        ],
        [
            InlineKeyboardButton(text="🔇 Mute 1h", callback_data=build_callback_data("users", "mute", user_id, 1), style=STYLE_RED),
            InlineKeyboardButton(text="🔇 Mute 24h", callback_data=build_callback_data("users", "mute", user_id, 24), style=STYLE_RED),
            InlineKeyboardButton(text="🔊 Unmute", callback_data=build_callback_data("users", "mute", user_id, 0), style=STYLE_GREEN),
        ],
        [
            InlineKeyboardButton(
                text=f"⚠️ Warn (+1) [{max(0, int(warnings))}/3]",
                callback_data=build_callback_data("users", "warn", user_id),
                style=STYLE_RED,
            ),
            InlineKeyboardButton(
                text="🔄 Reset Warns",
                callback_data=build_callback_data("users", "unwarn", user_id),
                style=STYLE_GREEN,
            ),
        ],
        (
            [
                InlineKeyboardButton(text="📝 Edit Note", callback_data=build_callback_data("users", "note", user_id), style=STYLE_BLUE),
                InlineKeyboardButton(text="🗑 Clear Note", callback_data=build_callback_data("users", "noteclear", user_id), style=STYLE_RED),
            ]
            if has_note
            else [
                InlineKeyboardButton(text="📝 Admin Note", callback_data=build_callback_data("users", "note", user_id), style=STYLE_BLUE),
            ]
        ),
        [
            InlineKeyboardButton(text="« Back to User", callback_data=build_callback_data("users", "view", user_id), style=STYLE_BLUE),
            InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def delete_user_confirm_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Confirm Delete User",
                    callback_data=build_callback_data("users", "delconfirm", user_id),
                    style=STYLE_RED,
                ),
                InlineKeyboardButton(
                    text="❌ Cancel",
                    callback_data=build_callback_data("users", "view", user_id),
                    style=STYLE_BLUE,
                ),
            ]
        ]
    )


def creator_info_keyboard(
    *,
    creator_url: str,
    movie_group: str = "",
    update_channel: str = "",
    support_group: str = "",
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if creator_url:
        rows.append([InlineKeyboardButton(text="👑 Original Creator", url=creator_url, style=STYLE_GREEN)])
    row2: list[InlineKeyboardButton] = []
    if movie_group:
        row2.append(InlineKeyboardButton(text="🎬 Movie Group", url=movie_group, style=STYLE_BLUE))
    if update_channel:
        row2.append(InlineKeyboardButton(text="📢 Update Channel", url=update_channel, style=STYLE_BLUE))
    if row2:
        rows.append(row2)
    if support_group:
        rows.append([InlineKeyboardButton(text="💬 Support Group", url=support_group, style=STYLE_BLUE)])
    rows.append(
        [
            InlineKeyboardButton(text="⬅️ Back to Admin", callback_data="admin:dash", style=STYLE_BLUE),
            InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_action_keyboard(confirm_cb: str, cancel_cb: str = "admin:dash") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Confirm", callback_data=confirm_cb, style=STYLE_GREEN),
                InlineKeyboardButton(text="Cancel", callback_data=cancel_cb, style=STYLE_RED),
            ]
        ]
    )


def movie_request_admin_keyboard(request_id: str) -> InlineKeyboardMarkup:
    """Admin action buttons on LOG_CHANNEL_ID movie request alerts."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Uploaded",
                    callback_data=build_callback_data("reqst", "up", request_id),
                    style=STYLE_GREEN,
                ),
                InlineKeyboardButton(
                    text="❌ Dismiss",
                    callback_data=build_callback_data("reqst", "no", request_id),
                    style=STYLE_RED,
                ),
            ]
        ]
    )


def admin_trial_keyboard(*, enabled: bool, unit: str = "days") -> InlineKeyboardMarkup:
    """Admin Free Trial control keyboard with Minutes/Hours/Days, ON/OFF toggle, and Reset."""
    toggle_label = "🟢 Free Trial: ON" if enabled else "🔴 Free Trial: OFF"
    norm_unit = str(unit or "days").strip().lower()
    min_label = "⏱ Minutes ✓" if norm_unit == "minutes" and enabled else "⏱ Minutes"
    hr_label = "🕐 Hours ✓" if norm_unit == "hours" and enabled else "🕐 Hours"
    day_label = "📅 Days ✓" if norm_unit == "days" and enabled else "📅 Days"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=min_label, callback_data="admin:trial:unit:minutes", style=STYLE_BLUE),
                InlineKeyboardButton(text=hr_label, callback_data="admin:trial:unit:hours", style=STYLE_BLUE),
                InlineKeyboardButton(text=day_label, callback_data="admin:trial:unit:days", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(
                    text=toggle_label,
                    callback_data="admin:trial:toggle",
                    style=STYLE_GREEN if enabled else STYLE_RED,
                ),
            ],
            [
                InlineKeyboardButton(
                    text="♻️ Disable / Reset Trial",
                    callback_data="admin:trial:reset",
                    style=STYLE_RED,
                ),
            ],
            [
                InlineKeyboardButton(text="⬅️ Back to Admin", callback_data="admin:dash", style=STYLE_BLUE),
                InlineKeyboardButton(text="🏠 Main Menu", callback_data="menu:home", style=STYLE_BLUE),
            ],
        ]
    )


def admin_trial_cancel_keyboard() -> InlineKeyboardMarkup:
    """Cancel keyboard shown while awaiting Free Trial duration input."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [make_cancel_button()],
            [InlineKeyboardButton(text="⬅️ Back to Free Trial", callback_data="admin:trial", style=STYLE_BLUE)],
        ]
    )


TRIAL_LIMIT_PRESETS: tuple[int, ...] = (20, 30, 50, 100, 200, 500)


def admin_trial_limit_keyboard() -> InlineKeyboardMarkup:
    """Quick preset buttons for Step 2 (custom daily search limit) of Free Trial setup."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=f"⚡ {n}/day", callback_data=f"admin:trial:limit:{n}", style=STYLE_BLUE)
                for n in TRIAL_LIMIT_PRESETS[:3]
            ],
            [
                InlineKeyboardButton(text=f"🚀 {n}/day", callback_data=f"admin:trial:limit:{n}", style=STYLE_GREEN)
                for n in TRIAL_LIMIT_PRESETS[3:]
            ],
            [
                make_cancel_button(),
                InlineKeyboardButton(text="⬅️ Back to Free Trial", callback_data="admin:trial", style=STYLE_BLUE),
            ],
        ]
    )


def broadcast_target_keyboard() -> InlineKeyboardMarkup:
    """Step 1: Choose broadcast audience (Users, Groups, or Both)."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="👤 Users Only", callback_data="bc:tgt:users", style=STYLE_BLUE)],
            [InlineKeyboardButton(text="👥 Groups Only", callback_data="bc:tgt:groups", style=STYLE_BLUE)],
            [InlineKeyboardButton(text="🌐 Both (Users + Groups)", callback_data="bc:tgt:both", style=STYLE_GREEN)],
            [make_cancel_button(callback_data="bc:cancel")],
        ]
    )


def broadcast_skip_cancel_keyboard(step: str) -> InlineKeyboardMarkup:
    """Step 2/3: Skip or Cancel keyboard."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⏭ Skip", callback_data=build_callback_data("bc", "skip", step), style=STYLE_BLUE),
                make_cancel_button(callback_data="bc:cancel"),
            ]
        ]
    )


def broadcast_cancel_only_keyboard() -> InlineKeyboardMarkup:
    """Cancel-only keyboard used while awaiting button title or URL."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [make_cancel_button(callback_data="bc:cancel")]
        ]
    )


def broadcast_button_prompt_keyboard() -> InlineKeyboardMarkup:
    """Step 4: Ask whether to add an inline URL button."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Add Button", callback_data="bc:btn:add", style=STYLE_GREEN)],
            [
                InlineKeyboardButton(text="⏭ Skip", callback_data="bc:skip:buttons", style=STYLE_BLUE),
                make_cancel_button(callback_data="bc:cancel"),
            ],
        ]
    )


def broadcast_after_button_keyboard() -> InlineKeyboardMarkup:
    """Step 5: Options shown right after saving an inline button."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Add Another Button", callback_data="bc:btn:add", style=STYLE_BLUE)],
            [InlineKeyboardButton(text="✅ Preview & Send", callback_data="bc:preview", style=STYLE_GREEN)],
            [make_cancel_button(callback_data="bc:cancel")],
        ]
    )


def broadcast_preview_keyboard() -> InlineKeyboardMarkup:
    """Step 6: Final confirm or cancel controls below the live preview."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🚀 Send Broadcast", callback_data="bc:send", style=STYLE_GREEN)],
            [make_cancel_button(callback_data="bc:cancel")],
        ]
    )


def build_broadcast_markup(buttons: Sequence[dict[str, str]]) -> InlineKeyboardMarkup | None:
    """Build custom URL InlineKeyboardMarkup from wizard button dicts."""
    rows: list[list[InlineKeyboardButton]] = []
    for btn in buttons or ():
        title = str(btn.get("text") or "").strip()
        url = str(btn.get("url") or "").strip()
        if title and url:
            rows.append([InlineKeyboardButton(text=title, url=url, style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
