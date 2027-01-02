# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Clean user-facing & admin-facing colorful inline keyboard builders."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable, Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from keyboards.styles import STYLE_BLUE, STYLE_GREEN, STYLE_RED, make_cancel_button
from localization.manager import SUPPORTED_LANGUAGES, tr
from payments.plans import plan_button_label, topup_button_label
from utils.pagination import PageResult, build_callback_data
from utils.security import normalize_tg_link

Translator = Callable[..., str]


def main_menu_keyboard(
    t: Translator,
    *,
    is_admin: bool = False,
    movie_group: str = "",
    update_channel: str = "",
    support_group: str = "",  # retained for backwards call compatibility; moved to ℹ️ Info
) -> InlineKeyboardMarkup:
    """Compact /start menu: Operator 2 channels, Premium, Info, ➕ More (+ Admin Panel)."""
    del support_group
    movie_url = normalize_tg_link(movie_group)
    update_url = normalize_tg_link(update_channel)

    rows: list[list[InlineKeyboardButton]] = []
    row1: list[InlineKeyboardButton] = []
    if movie_url:
        row1.append(InlineKeyboardButton(text=tr(t, "btn_movie_group", "🎬 Movie Group"), url=movie_url, style=STYLE_GREEN))
    if update_url:
        row1.append(InlineKeyboardButton(text=tr(t, "btn_update_channel", "📢 Update Channel"), url=update_url, style=STYLE_BLUE))
    if row1:
        rows.append(row1)

    rows.append(
        [
            InlineKeyboardButton(text=tr(t, "btn_premium", "💎 Premium Plans"), callback_data="menu:premium", style=STYLE_GREEN),
            InlineKeyboardButton(text=tr(t, "btn_my_profile", "👤 My Profile"), callback_data="menu:account", style=STYLE_BLUE),
        ]
    )
    rows.append([InlineKeyboardButton(text=tr(t, "btn_more", "➕ More"), callback_data="menu:more", style=STYLE_BLUE)])

    if is_admin:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_admin", "🛡 Admin Panel"), callback_data="admin:dash", style=STYLE_RED)])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def more_menu_keyboard(t: Translator | None = None) -> InlineKeyboardMarkup:
    """Secondary options submenu rendered in place under ➕ More (menu:more)."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tr(t, "btn_search", "🔍 Search Movies"), callback_data="menu:search", style=STYLE_BLUE),
                InlineKeyboardButton(text=tr(t, "btn_top_searches", "🔥 Top Searches"), callback_data="menu:top", style=STYLE_GREEN),
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_available", "📂 Available Movies"), callback_data="disc:available:1", style=STYLE_BLUE),
                InlineKeyboardButton(text=tr(t, "btn_info", "ℹ️ Info"), callback_data="menu:info", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_history", "🕒 Search History"), callback_data="menu:history", style=STYLE_BLUE),
                InlineKeyboardButton(text=tr(t, "btn_font_style", "🔤 Font Style"), callback_data="menu:fonts", style=STYLE_GREEN),
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_help", "❓ Help"), callback_data="menu:help", style=STYLE_BLUE),
                InlineKeyboardButton(text=tr(t, "btn_back_to_menu", "⬅️ Back to Menu"), callback_data="menu:home", style=STYLE_BLUE),
            ],
        ]
    )


def quota_exceeded_keyboard(
    *,
    is_group: bool = False,
    is_premium_active: bool | None = None,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Inline keyboard attached to quota exceeded messages with smart tier-aware primary CTA."""
    if is_premium_active is True:
        cta_row = [
            InlineKeyboardButton(text=tr(t, "btn_topup_searches", "⚡ Top-Up Searches"), callback_data="menu:topup", style=STYLE_GREEN),
            InlineKeyboardButton(text=tr(t, "btn_view_plans", "💎 View Plans"), callback_data="menu:premium", style=STYLE_BLUE),
        ]
    elif is_premium_active is False:
        cta_row = [
            InlineKeyboardButton(text=tr(t, "btn_upgrade_premium", "💎 Upgrade to Premium"), callback_data="menu:premium", style=STYLE_GREEN),
            InlineKeyboardButton(text=tr(t, "btn_free_credits", "🎁 Free Credits"), callback_data="menu:free_credits", style=STYLE_BLUE),
        ]
    else:
        cta_row = [
            InlineKeyboardButton(text=tr(t, "btn_view_premium", "💎 View Premium Plans"), callback_data="menu:premium", style=STYLE_GREEN),
            InlineKeyboardButton(text=tr(t, "btn_topup", "⚡ Search Top-Up"), callback_data="menu:topup", style=STYLE_BLUE),
        ]
    rows: list[list[InlineKeyboardButton]] = [cta_row]
    if is_group:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED)])
    else:
        rows.append(
            [
                InlineKeyboardButton(text=tr(t, "btn_home_short", "🏠 Home"), callback_data="menu:home", style=STYLE_BLUE),
                InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED),
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pm_start_deeplink_keyboard(
    url: str,
    *,
    include_close: bool = True,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Clickable deep-link button guiding group users to start the bot in Private Chat."""
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text=tr(t, "btn_get_file_pm", "📩 Get File in Private Chat"), url=url, style=STYLE_GREEN)]
    ]
    if include_close:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def file_delivery_keyboard(
    *,
    movie_group: str = "",
    update_channel: str = "",
    stream_url: str = "",
    stream_callback: str = "",
    file_token: str = "",
    expanded: bool = False,
    is_vip: bool = False,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Inline keyboard attached below every delivered movie/file message.

    Default (expanded=False): compact 3-button layout (2 rows):
      Row 1: [Watch Online] [More]
      Row 2: [Update Channel]
    Expanded (expanded=True): shows Info, Movie Group, Update Channel, Free Credits, and Back.
    """
    from utils.vip import VIP_WATCH_LABEL

    movie_url = normalize_tg_link(movie_group)
    update_url = normalize_tg_link(update_channel)
    watch_label = VIP_WATCH_LABEL if is_vip else tr(t, "btn_watch_online", "📺 Watch Online")
    watch_btn: InlineKeyboardButton | None = None
    if stream_url:
        watch_btn = InlineKeyboardButton(text=watch_label, url=stream_url, style=STYLE_GREEN)
    elif stream_callback:
        watch_btn = InlineKeyboardButton(text=watch_label, callback_data=stream_callback, style=STYLE_GREEN)

    tok = str(file_token or "").strip()[:32]
    more_cb = f"fmore:open:{tok}" if tok else "fmore:open"
    back_cb = f"fmore:close:{tok}" if tok else "fmore:close"

    rows: list[list[InlineKeyboardButton]] = []
    if not expanded:
        row1: list[InlineKeyboardButton] = []
        if watch_btn is not None:
            row1.append(watch_btn)
        row1.append(InlineKeyboardButton(text=tr(t, "btn_more", "More"), callback_data=more_cb, style=STYLE_BLUE))
        rows.append(row1)
        if update_url:
            rows.append([InlineKeyboardButton(text=tr(t, "btn_update_channel", "📢 Update Channel"), url=update_url, style=STYLE_BLUE)])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    if watch_btn is not None:
        rows.append([watch_btn])
    rows.append(
        [
            InlineKeyboardButton(text=tr(t, "btn_info", "ℹ️ Info"), callback_data="info:creator", style=STYLE_BLUE),
            InlineKeyboardButton(text=tr(t, "btn_free_credits", "🎁 Free Credits"), callback_data="menu:free_credits", style=STYLE_GREEN),
        ]
    )
    ch_row: list[InlineKeyboardButton] = []
    if movie_url:
        ch_row.append(InlineKeyboardButton(text=tr(t, "btn_movie_group", "🎬 Movie Group"), url=movie_url, style=STYLE_GREEN))
    if update_url:
        ch_row.append(InlineKeyboardButton(text=tr(t, "btn_update_channel", "📢 Update Channel"), url=update_url, style=STYLE_BLUE))
    if ch_row:
        rows.append(ch_row)
    rows.append([InlineKeyboardButton(text=tr(t, "btn_back", "⬅️ Back"), callback_data=back_cb, style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def stream_access_keyboard(
    *,
    watch_url: str = "",
    is_premium_active: bool | None = None,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Inline keyboard for Stream Online unlock prompt, exhausted quota upsell, or direct player launch."""
    rows: list[list[InlineKeyboardButton]] = []
    if watch_url:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_open_stream_player", "📺 Open Stream Player"), url=watch_url, style=STYLE_GREEN)])
    elif is_premium_active is True:
        rows.append(
            [
                InlineKeyboardButton(text=tr(t, "btn_topup_searches", "⚡ Top-Up Searches"), callback_data="menu:topup", style=STYLE_GREEN),
                InlineKeyboardButton(text=tr(t, "btn_view_premium", "💎 View Premium Plans"), callback_data="menu:premium", style=STYLE_BLUE),
            ]
        )
    elif is_premium_active is False:
        rows.append(
            [
                InlineKeyboardButton(text=tr(t, "btn_upgrade_premium", "💎 Upgrade to Premium"), callback_data="menu:premium", style=STYLE_GREEN),
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(text=tr(t, "btn_view_premium", "💎 View Premium Plans"), callback_data="menu:premium", style=STYLE_GREEN),
                InlineKeyboardButton(text=tr(t, "btn_topup", "⚡ Search Top-Up"), callback_data="menu:topup", style=STYLE_BLUE),
            ]
        )
    rows.append([InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def info_keyboard(
    *,
    creator_movie_group: str = "",
    creator_update_channel: str = "",
    creator_support_group: str = "",
    from_file: bool = False,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Info / About keyboard exposing locked Original Creator links & Developer photo trigger."""
    dev_cb = "info:developer:file" if from_file else "info:developer"
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text=tr(t, "btn_developer", "👨‍💻 Developer"), callback_data=dev_cb, style=STYLE_BLUE)]
    ]
    row2: list[InlineKeyboardButton] = []
    c_movie = normalize_tg_link(creator_movie_group)
    c_update = normalize_tg_link(creator_update_channel)
    c_support = normalize_tg_link(creator_support_group)
    if c_movie:
        row2.append(InlineKeyboardButton(text=tr(t, "btn_movie_group", "🎬 Movie Group"), url=c_movie, style=STYLE_GREEN))
    if c_update:
        row2.append(InlineKeyboardButton(text=tr(t, "btn_update_channel", "📢 Update Channel"), url=c_update, style=STYLE_BLUE))
    if row2:
        rows.append(row2)
    if c_support:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_support_group", "💬 Support Group"), url=c_support, style=STYLE_BLUE)])
    if from_file:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED)])
    else:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_back_to_menu", "⬅️ Back to Menu"), callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def top_searches_keyboard(t: Translator) -> InlineKeyboardMarkup:
    """Dedicated 🔥 Top Searches inline submenu."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tr(t, "btn_trending", "🔥 Trending Movies"), callback_data="disc:trending:1", style=STYLE_GREEN),
                InlineKeyboardButton(text=tr(t, "btn_popular", "🎬 Popular Movies"), callback_data="disc:popular:1", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_latest", "🆕 Latest Movies"), callback_data="disc:latest:1", style=STYLE_GREEN),
                InlineKeyboardButton(text=tr(t, "btn_top", "⭐ Top Rated Movies"), callback_data="disc:top:1", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_back", "⬅️ Back"), callback_data="menu:more", style=STYLE_BLUE),
                InlineKeyboardButton(text=tr(t, "btn_home_short", "🏠 Home"), callback_data="menu:home", style=STYLE_BLUE),
            ],
        ]
    )


def account_menu_keyboard(
    t: Translator,
    *,
    is_premium_active: bool = False,
) -> InlineKeyboardMarkup:
    """Streamlined My Profile quick-action keyboard showing Buy Premium for Free or Top-Up Searches for Active Premium."""
    primary_btn = (
        InlineKeyboardButton(text=tr(t, "btn_topup_searches", "⚡ Top-Up Searches"), callback_data="menu:topup", style=STYLE_GREEN)
        if is_premium_active
        else InlineKeyboardButton(text=tr(t, "btn_buy_premium", "💎 Buy Premium"), callback_data="menu:premium", style=STYLE_GREEN)
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                primary_btn,
                InlineKeyboardButton(text=tr(t, "btn_free_credits", "🎁 Free Credits"), callback_data="menu:free_credits", style=STYLE_GREEN),
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_language_short", "🌐 Language"), callback_data="menu:language", style=STYLE_BLUE),
                InlineKeyboardButton(text=tr(t, "btn_back", "🔙 Back"), callback_data="menu:home", style=STYLE_BLUE),
            ],
        ]
    )


def free_credits_keyboard(*, from_file: bool = False, t: Translator | None = None) -> InlineKeyboardMarkup:
    """Compact 1-row earning hub keyboard: [Invite] [Bonus] [Redeem] + Info & Rules + Back/Close."""
    footer_btn = (
        InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED)
        if from_file
        else InlineKeyboardButton(text=tr(t, "btn_back_to_account", "⬅️ Back to Account"), callback_data="menu:account", style=STYLE_BLUE)
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tr(t, "btn_invite", "🎁 Invite"), callback_data="menu:referral", style=STYLE_GREEN),
                InlineKeyboardButton(text=tr(t, "btn_bonus", "📅 Bonus"), callback_data="menu:claim", style=STYLE_GREEN),
                InlineKeyboardButton(text=tr(t, "btn_redeem", "🎟 Redeem"), callback_data="menu:redeem", style=STYLE_BLUE),
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_info_rules", "ℹ️ Info & Rules"), callback_data="menu:free_credits_info", style=STYLE_BLUE),
                InlineKeyboardButton(text=tr(t, "btn_voice_guide", "🎧 Voice Guide"), callback_data="voice:bonus", style=STYLE_BLUE),
            ],
            [footer_btn],
        ]
    )


def help_about_keyboard(t: Translator) -> InlineKeyboardMarkup:
    """Help screen footer linking to ℹ️ Info and ➕ More."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tr(t, "btn_info", "ℹ️ Info"), callback_data="menu:info", style=STYLE_GREEN),
                InlineKeyboardButton(text=tr(t, "btn_back", "⬅️ Back"), callback_data="menu:more", style=STYLE_BLUE),
            ]
        ]
    )


def developer_profile_keyboard(
    t: Translator,
    *,
    creator_movie_group: str = "",
    creator_update_channel: str = "",
    creator_support_group: str = "",
    creator_url: str = "",
    update_channel: str = "",
    back_callback: str = "menu:info",
) -> InlineKeyboardMarkup:
    """Developer photo card keyboard with locked Original Creator's 3 links & Back to Info."""
    del creator_url
    rows: list[list[InlineKeyboardButton]] = []
    c_movie = normalize_tg_link(creator_movie_group)
    c_update = normalize_tg_link(creator_update_channel or update_channel)
    c_support = normalize_tg_link(creator_support_group)
    row1: list[InlineKeyboardButton] = []
    if c_movie:
        row1.append(InlineKeyboardButton(text=tr(t, "btn_movie_group", "🎬 Movie Group"), url=c_movie, style=STYLE_GREEN))
    if c_update:
        row1.append(InlineKeyboardButton(text=tr(t, "btn_update_channel", "📢 Update Channel"), url=c_update, style=STYLE_BLUE))
    if row1:
        rows.append(row1)
    if c_support:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_support_group", "💬 Support Group"), url=c_support, style=STYLE_BLUE)])
    rows.append([InlineKeyboardButton(text=tr(t, "btn_back_to_info", "⬅️ Back to Info"), callback_data=back_callback, style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

# Compact language filter options (code -> display label)
SEARCH_FILTER_LANGUAGES: tuple[tuple[str, str], ...] = (
    ("all", "All"),
    ("hi", "Hindi"),
    ("en", "English"),
    ("ta", "Tamil"),
    ("te", "Telugu"),
    ("ml", "Malayalam"),
    ("kn", "Kannada"),
    ("bn", "Bengali"),
    ("mr", "Marathi"),
    ("pa", "Punjabi"),
    ("gu", "Gujarati"),
    ("or", "Odia"),
    ("as", "Assamese"),
    ("dual", "Dual Audio"),
    ("multi", "Multi Audio"),
)
SEARCH_LANG_CODE_TO_VALUE: dict[str, str] = {
    code: ("all" if code == "all" else label.lower()) for code, label in SEARCH_FILTER_LANGUAGES
}
SEARCH_LANG_CODE_TO_LABEL: dict[str, str] = dict(SEARCH_FILTER_LANGUAGES)
SEARCH_LANG_VALUE_TO_LABEL: dict[str, str] = {
    label.lower(): label for code, label in SEARCH_FILTER_LANGUAGES if code != "all"
}
MIN_FILTER_YEAR = 1945


def build_year_decades(current_year: int | None = None) -> list[tuple[int, int, str]]:
    """Build dynamic decade ranges from current year down to 1945 (latest first)."""
    cy = int(current_year) if current_year is not None else datetime.now().year
    cy = max(cy, MIN_FILTER_YEAR)
    top_decade = (cy // 10) * 10
    decades: list[tuple[int, int, str]] = []
    for d in range(top_decade, 1939, -10):
        start = max(d, MIN_FILTER_YEAR)
        end = min(d + 9, cy)
        if start <= end:
            decades.append((d, end, f"{d}s"))
    return decades


def language_filter_keyboard(
    query_token: str,
    active_lang: str = "",
    *,
    quality_filter: str = "all",
    is_group: bool = False,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Compact 3-per-row language filter grid."""
    active_norm = (active_lang or "all").strip().lower()
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for code, label in SEARCH_FILTER_LANGUAGES:
        val = "all" if code == "all" else label.lower()
        is_selected = active_norm == val or (active_norm == "" and code == "all")
        text = f"• {label}" if is_selected else label
        row.append(
            InlineKeyboardButton(
                text=text,
                callback_data=build_callback_data("sfs", query_token, code),
                style=STYLE_GREEN if is_selected else STYLE_BLUE,
            )
        )
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    back_label = tr(t, "btn_back", "⬅️ Back") if t else "⬅️ Back"
    rows.append(
        [
            InlineKeyboardButton(
                text=back_label,
                callback_data=build_callback_data("sq", query_token, quality_filter or "all", 1),
                style=STYLE_BLUE,
            )
        ]
    )
    if is_group:
        close_label = tr(t, "btn_close", "✖️ Close") if t else "✖️ Close"
        rows[-1].append(InlineKeyboardButton(text=close_label, callback_data="msg:close", style=STYLE_RED))
    return InlineKeyboardMarkup(inline_keyboard=rows)


def year_decade_keyboard(
    query_token: str,
    active_year: int | None = None,
    *,
    quality_filter: str = "all",
    current_year: int | None = None,
    is_group: bool = False,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Step 1 of dynamic Year Filter: decade grid (3 per row, latest first) + All Years."""
    decades = build_year_decades(current_year=current_year)
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for dec_start, dec_end, label in decades:
        is_active = bool(active_year and max(dec_start, MIN_FILTER_YEAR) <= int(active_year) <= dec_end)
        btn_text = f"• {label}" if is_active else label
        row.append(
            InlineKeyboardButton(
                text=btn_text,
                callback_data=build_callback_data("sfd", query_token, dec_start),
                style=STYLE_GREEN if is_active else STYLE_BLUE,
            )
        )
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    all_label = "• All Years" if not active_year else "All Years"
    rows.append(
        [
            InlineKeyboardButton(
                text=all_label,
                callback_data=build_callback_data("sfyr", query_token, 0),
                style=STYLE_GREEN if not active_year else STYLE_BLUE,
            )
        ]
    )
    back_label = tr(t, "btn_back", "⬅️ Back") if t else "⬅️ Back"
    nav: list[InlineKeyboardButton] = [
        InlineKeyboardButton(
            text=back_label,
            callback_data=build_callback_data("sq", query_token, quality_filter or "all", 1),
            style=STYLE_BLUE,
        )
    ]
    if is_group:
        close_label = tr(t, "btn_close", "✖️ Close") if t else "✖️ Close"
        nav.append(InlineKeyboardButton(text=close_label, callback_data="msg:close", style=STYLE_RED))
    rows.append(nav)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def year_picker_keyboard(
    query_token: str,
    decade_start: int,
    active_year: int | None = None,
    *,
    current_year: int | None = None,
    is_group: bool = False,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Step 2 of dynamic Year Filter: exact years of selected decade (4-5 per row, descending)."""
    cy = int(current_year) if current_year is not None else datetime.now().year
    start = max(int(decade_start), MIN_FILTER_YEAR)
    end = min(int(decade_start) + 9, cy)
    years = list(range(end, start - 1, -1)) if start <= end else []
    per_row = 5 if len(years) >= 8 else 4
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for yr in years:
        is_sel = active_year is not None and int(active_year) == yr
        row.append(
            InlineKeyboardButton(
                text=f"• {yr}" if is_sel else str(yr),
                callback_data=build_callback_data("sfyr", query_token, yr),
                style=STYLE_GREEN if is_sel else STYLE_BLUE,
            )
        )
        if len(row) == per_row:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    nav: list[InlineKeyboardButton] = [
        InlineKeyboardButton(
            text="⬅️ Decades",
            callback_data=build_callback_data("sfy", query_token),
            style=STYLE_BLUE,
        )
    ]
    if is_group:
        close_label = tr(t, "btn_close", "✖️ Close") if t else "✖️ Close"
        nav.append(InlineKeyboardButton(text=close_label, callback_data="msg:close", style=STYLE_RED))
    rows.append(nav)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def filter_empty_keyboard(
    query_token: str,
    *,
    filter_kind: str,
    quality_filter: str = "all",
    has_other_filter: bool = False,
    is_group: bool = False,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Clean recovery keyboard when a Language or Year filter yields 0 hits."""
    rows: list[list[InlineKeyboardButton]] = []
    if filter_kind == "lang":
        rows.append(
            [
                InlineKeyboardButton(
                    text="🌐 All Languages",
                    callback_data=build_callback_data("sfs", query_token, "all"),
                    style=STYLE_GREEN,
                ),
                InlineKeyboardButton(
                    text="⬅️ Back",
                    callback_data=build_callback_data("sfl", query_token),
                    style=STYLE_BLUE,
                ),
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    text="📅 All Years",
                    callback_data=build_callback_data("sfyr", query_token, 0),
                    style=STYLE_GREEN,
                ),
                InlineKeyboardButton(
                    text="⬅️ Back",
                    callback_data=build_callback_data("sfy", query_token),
                    style=STYLE_BLUE,
                ),
            ]
        )
    if has_other_filter:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🔄 Clear Filters",
                    callback_data=build_callback_data("sfclr", query_token),
                    style=STYLE_BLUE,
                )
            ]
        )
    if is_group:
        close_label = tr(t, "btn_close", "✖️ Close") if t else "✖️ Close"
        rows.append([InlineKeyboardButton(text=close_label, callback_data="msg:close", style=STYLE_RED)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def search_results_keyboard(
    page_result: PageResult[dict[str, Any]],
    *,
    query_token: str,
    t: Translator,
    quality_filter: str = "all",
    active_lang: str = "",
    active_year: int | None = None,
    suggestion: str | None = None,
    is_group: bool = False,
) -> InlineKeyboardMarkup:
    """Build paginated colorful file list keyboard (all file buttons deliver privately to PM)."""
    rows: list[list[InlineKeyboardButton]] = []

    for item in page_result.items:
        title = str(item.get("title") or item.get("file_name") or "Movie")[:30]
        quality = str(item.get("quality") or "")
        size_mb = int(item.get("file_size") or 0) / (1024 * 1024)
        label = f"{title} · {quality} · {size_mb:.0f}MB" if size_mb >= 1 else f"{title} · {quality}"
        fp = str(item.get("fingerprint", ""))[:24]
        item_style = STYLE_GREEN if quality in ("1080p", "2160p") else STYLE_BLUE
        file_cb = (
            build_callback_data("file", fp, query_token)
            if query_token
            else build_callback_data("file", fp)
        )
        rows.append(
            [InlineKeyboardButton(text=label[:60], callback_data=file_cb, style=item_style)]
        )

    if suggestion:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"✨ {suggestion[:38]}",
                    callback_data=build_callback_data("sugg", query_token),
                    style=STYLE_GREEN,
                )
            ]
        )

    qual_row: list[InlineKeyboardButton] = []
    for q in ("all", "480p", "720p", "1080p", "2160p"):
        mark = "• " if quality_filter == q else ""
        label = tr(t, "btn_all_quality", "All") if q == "all" else q
        qual_row.append(
            InlineKeyboardButton(
                text=f"{mark}{label}",
                callback_data=build_callback_data("sq", query_token, q, 1),
                style=STYLE_GREEN if quality_filter == q else STYLE_BLUE,
            )
        )
    rows.append(qual_row)

    lang_norm = (active_lang or "").strip().lower()
    lang_display = SEARCH_LANG_VALUE_TO_LABEL.get(lang_norm, lang_norm.title()) if lang_norm and lang_norm != "all" else ""
    lang_btn_text = f"🌐 {lang_display}" if lang_display else "🌐 Language"
    year_btn_text = f"📅 {active_year}" if active_year else "📅 Year"
    filter_row: list[InlineKeyboardButton] = [
        InlineKeyboardButton(
            text=lang_btn_text,
            callback_data=build_callback_data("sfl", query_token),
            style=STYLE_GREEN if lang_display else STYLE_BLUE,
        ),
        InlineKeyboardButton(
            text=year_btn_text,
            callback_data=build_callback_data("sfy", query_token),
            style=STYLE_GREEN if active_year else STYLE_BLUE,
        ),
    ]
    rows.append(filter_row)
    if lang_display or active_year:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🔄 Clear Filters",
                    callback_data=build_callback_data("sfclr", query_token),
                    style=STYLE_RED,
                )
            ]
        )

    nav_row: list[InlineKeyboardButton] = []
    if page_result.has_prev:
        nav_row.append(
            InlineKeyboardButton(
                text=tr(t, "btn_prev", "◀ Prev"),
                callback_data=build_callback_data("sq", query_token, quality_filter, page_result.page - 1),
                style=STYLE_BLUE,
            )
        )
    nav_row.append(
        InlineKeyboardButton(text=f"{page_result.page}/{page_result.total_pages}", callback_data="noop", style=STYLE_BLUE)
    )
    if page_result.has_next:
        nav_row.append(
            InlineKeyboardButton(
                text=tr(t, "btn_next", "Next ▶"),
                callback_data=build_callback_data("sq", query_token, quality_filter, page_result.page + 1),
                style=STYLE_BLUE,
            )
        )
    rows.append(nav_row)
    if is_group:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED)])
    else:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_back_to_menu", "⬅️ Back to Menu"), callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def discovery_pagination_keyboard(
    *,
    category: str,
    page: int,
    total_pages: int,
    items: Sequence[dict[str, Any]],
    t: Translator,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for item in items[:8]:
        title = str(item.get("title") or "Untitled")[:36]
        if item.get("tmdb_id") or item.get("id"):
            tmdb_id = int(item.get("tmdb_id") or item.get("id"))
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"🎬 {title}",
                        callback_data=build_callback_data("tmdb", tmdb_id),
                        style=STYLE_BLUE,
                    )
                ]
            )
        elif category == "available" and item.get("_id"):
            movie_id = str(item["_id"])[:24]
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"🎬 {title}",
                        callback_data=build_callback_data("dbmv", movie_id),
                        style=STYLE_BLUE,
                    )
                ]
            )
        elif item.get("fingerprint"):
            fp = str(item["fingerprint"])[:24]
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"📂 {title}",
                        callback_data=build_callback_data("file", fp),
                        style=STYLE_GREEN,
                    )
                ]
            )

    nav: list[InlineKeyboardButton] = []
    if page > 1:
        nav.append(
            InlineKeyboardButton(
                text=tr(t, "btn_prev", "◀ Prev"),
                callback_data=build_callback_data("disc", category, page - 1),
                style=STYLE_BLUE,
            )
        )
    nav.append(InlineKeyboardButton(text=f"{page}/{max(1, total_pages)}", callback_data="noop", style=STYLE_BLUE))
    if page < total_pages:
        nav.append(
            InlineKeyboardButton(
                text=tr(t, "btn_next", "Next ▶"),
                callback_data=build_callback_data("disc", category, page + 1),
                style=STYLE_BLUE,
            )
        )
    rows.append(nav)
    rows.append(
        [
            InlineKeyboardButton(text=tr(t, "btn_back", "⬅️ Back"), callback_data="menu:more", style=STYLE_BLUE),
            InlineKeyboardButton(text=tr(t, "btn_home_short", "🏠 Home"), callback_data="menu:home", style=STYLE_BLUE),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def force_sub_keyboard(
    missing_channels: Sequence[dict[str, Any]],
    verify_label: str,
    *,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for idx, ch in enumerate(missing_channels, start=1):
        title = str(ch.get("title") or f"Channel {idx}")[:30]
        link = ch.get("resolved_link") or normalize_tg_link(ch.get("invite_link", ""))
        if link:
            rows.append([InlineKeyboardButton(text=tr(t, "btn_join_channel", "Join {title}", title=title), url=link, style=STYLE_BLUE)])
    rows.append([InlineKeyboardButton(text=verify_label, callback_data="fsub:verify", style=STYLE_GREEN)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def language_keyboard(current_lang: str, t: Translator) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    pair: list[InlineKeyboardButton] = []
    for code, label in SUPPORTED_LANGUAGES.items():
        active = code == current_lang
        prefix = "✓ " if active else ""
        pair.append(
            InlineKeyboardButton(
                text=f"{prefix}{label}",
                callback_data=f"lang:{code}",
                style=STYLE_GREEN if active else STYLE_BLUE,
            )
        )
        if len(pair) == 2:
            rows.append(pair)
            pair = []
    if pair:
        rows.append(pair)
    rows.append([InlineKeyboardButton(text=tr(t, "btn_back_to_menu", "⬅️ Back to Menu"), callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def movie_poster_keyboard(
    *,
    file_count: int,
    tmdb_id: int = 0,
    movie_token: str = "",
    back_callback: str = "disc:available:1",
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Poster action keyboard showing prominent 📥 Get File when indexed files exist."""
    rows: list[list[InlineKeyboardButton]] = []
    if file_count > 0:
        target_cb = (
            build_callback_data("getfile", int(tmdb_id))
            if tmdb_id
            else build_callback_data("getfile", "k", movie_token)
        )
        rows.append([InlineKeyboardButton(text=tr(t, "btn_get_file", "📥 Get File"), callback_data=target_cb, style=STYLE_GREEN)])
    else:
        req_cb = (
            build_callback_data("reqmv", int(tmdb_id))
            if tmdb_id
            else build_callback_data("reqmv", "k", movie_token)
        )
        rows.append([InlineKeyboardButton(text=tr(t, "btn_request_movie", "📩 Request Movie"), callback_data=req_cb, style=STYLE_BLUE)])
    rows.append(
        [
            InlineKeyboardButton(text=tr(t, "btn_back", "⬅️ Back"), callback_data=back_callback, style=STYLE_BLUE),
            InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def file_selector_keyboard(
    page_result: PageResult[dict[str, Any]],
    *,
    selector_token: str,
    back_callback: str,
    t: Translator,
) -> InlineKeyboardMarkup:
    """Paginated quality/file selector keyboard when a movie has multiple indexed files."""
    rows: list[list[InlineKeyboardButton]] = []
    for item in page_result.items:
        title = str(item.get("title") or item.get("file_name") or "Movie")[:28]
        quality = str(item.get("quality") or "Unknown")
        size_mb = int(item.get("file_size") or 0) / (1024 * 1024)
        label = f"{title} · {quality} · {size_mb:.0f}MB" if size_mb >= 1 else f"{title} · {quality}"
        fp = str(item.get("fingerprint", ""))[:24]
        item_style = STYLE_GREEN if quality in ("1080p", "2160p") else STYLE_BLUE
        rows.append(
            [InlineKeyboardButton(text=label[:60], callback_data=build_callback_data("file", fp), style=item_style)]
        )

    if page_result.total_pages > 1:
        nav: list[InlineKeyboardButton] = []
        if page_result.has_prev:
            nav.append(
                InlineKeyboardButton(
                    text=tr(t, "btn_prev", "◀ Prev"),
                    callback_data=build_callback_data("getpg", selector_token, page_result.page - 1),
                    style=STYLE_BLUE,
                )
            )
        nav.append(
            InlineKeyboardButton(text=f"{page_result.page}/{page_result.total_pages}", callback_data="noop", style=STYLE_BLUE)
        )
        if page_result.has_next:
            nav.append(
                InlineKeyboardButton(
                    text=tr(t, "btn_next", "Next ▶"),
                    callback_data=build_callback_data("getpg", selector_token, page_result.page + 1),
                    style=STYLE_BLUE,
                )
            )
        rows.append(nav)

    rows.append(
        [
            InlineKeyboardButton(text=tr(t, "btn_back", "⬅️ Back"), callback_data=back_callback, style=STYLE_BLUE),
            InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def plans_keyboard(plans: Sequence[dict[str, Any]], t: Translator) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for plan in plans:
        pid = str(plan["plan_id"])
        rows.append(
            [
                InlineKeyboardButton(
                    text=plan_button_label(plan),
                    callback_data=build_callback_data("plan", pid),
                    style=STYLE_GREEN,
                )
            ]
        )
    rows.append([InlineKeyboardButton(text=tr(t, "btn_topup", "⚡ Search Top-Up"), callback_data="menu:topup", style=STYLE_BLUE)])
    rows.append([
        InlineKeyboardButton(text=tr(t, "btn_free_credits", "🎁 Free Credits"), callback_data="menu:free_credits", style=STYLE_GREEN),
        InlineKeyboardButton(text=tr(t, "btn_voice_guide", "🎧 Voice Guide"), callback_data="voice:premium", style=STYLE_BLUE),
    ])
    rows.append([InlineKeyboardButton(text=tr(t, "btn_back_to_menu", "⬅️ Back to Menu"), callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def topup_keyboard(packs: Sequence[dict[str, Any]], *, t: Translator | None = None) -> InlineKeyboardMarkup:
    """Inline keyboard listing Search Top-Up Wallet packs with a Back button."""
    rows: list[list[InlineKeyboardButton]] = []
    for pack in packs:
        pack_id = str(pack["pack_id"])
        rows.append(
            [
                InlineKeyboardButton(
                    text=topup_button_label(pack),
                    callback_data=build_callback_data("topup", pack_id),
                    style=STYLE_GREEN,
                )
            ]
        )
    rows.append([
        InlineKeyboardButton(text=tr(t, "btn_voice_guide", "🎧 Voice Guide"), callback_data="voice:topup", style=STYLE_BLUE),
        InlineKeyboardButton(text=tr(t, "btn_back", "⬅️ Back"), callback_data="menu:premium", style=STYLE_BLUE),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def payment_qr_keyboard(plan_id: str, *, t: Translator | None = None) -> InlineKeyboardMarkup:
    """Action keyboard under the INR payment QR code card."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(t, "btn_ive_paid", "✅ I've Paid — Submit Proof"),
                    callback_data=build_callback_data("payproof", plan_id),
                    style=STYLE_GREEN,
                )
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_back_to_plans", "⬅️ Back to Plans"), callback_data="menu:premium", style=STYLE_BLUE),
                InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED),
            ],
        ]
    )


def topup_qr_keyboard(pack_id: str, *, t: Translator | None = None) -> InlineKeyboardMarkup:
    """Action keyboard under the Search Top-Up QR code card."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(t, "btn_ive_paid", "✅ I've Paid — Submit Proof"),
                    callback_data=build_callback_data("topupproof", pack_id),
                    style=STYLE_GREEN,
                )
            ],
            [
                InlineKeyboardButton(text=tr(t, "btn_back", "⬅️ Back"), callback_data="menu:topup", style=STYLE_BLUE),
                InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED),
            ],
        ]
    )


def history_keyboard(t: Translator, *, has_items: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if has_items:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_clear_history", "🗑 Clear History"), callback_data="hist:clear", style=STYLE_RED)])
    rows.append([InlineKeyboardButton(text=tr(t, "btn_back", "⬅️ Back"), callback_data="menu:more", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_home_keyboard(t: Translator) -> InlineKeyboardMarkup:
    """Single colorful Main Menu button so users never get stuck on sub-pages."""
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=tr(t, "btn_back_to_menu", "⬅️ Back to Menu"), callback_data="menu:home", style=STYLE_BLUE)]]
    )


def request_admin_keyboard(
    query_token: str,
    *,
    suggestion: str | None = None,
    is_group: bool = False,
    google_url: str = "",
    attempt: int = 2,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Keyboard shown when a movie search returns 0 DB hits (callback_data strictly <= 64 bytes)."""
    rows: list[list[InlineKeyboardButton]] = []
    if attempt == 2 and google_url:
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr(t, "btn_request_and_google", "📩 Request & Google"),
                    callback_data=build_callback_data("reqadm", query_token),
                    style=STYLE_GREEN,
                )
            ]
        )
    elif google_url:
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr(t, "btn_search_google", "🔍 Search on Google"),
                    url=google_url,
                    style=STYLE_GREEN,
                )
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr(t, "btn_request_admin", "📩 Request Admin"),
                    callback_data=build_callback_data("reqadm", query_token),
                    style=STYLE_GREEN,
                )
            ]
        )
    if suggestion:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"✨ {suggestion[:38]}",
                    callback_data=build_callback_data("sugg", query_token),
                    style=STYLE_BLUE,
                )
            ]
        )
    if is_group:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED)])
    else:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_back_to_menu", "⬅️ Back to Menu"), callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def request_confirmed_google_keyboard(
    google_url: str,
    *,
    is_group: bool = False,
    t: Translator | None = None,
) -> InlineKeyboardMarkup:
    """Keyboard shown immediately after sending an admin request, exposing direct Google Search URL."""
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=tr(t, "btn_open_google", "🔍 Open Google Search"),
                url=google_url,
                style=STYLE_GREEN,
            )
        ]
    ]
    if is_group:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_close", "✖️ Close"), callback_data="msg:close", style=STYLE_RED)])
    else:
        rows.append([InlineKeyboardButton(text=tr(t, "btn_back_to_menu", "⬅️ Back to Menu"), callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def font_style_prompt_keyboard(t: Translator | None = None) -> InlineKeyboardMarkup:
    """Keyboard shown while waiting for text to convert into stylish Unicode fonts."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                make_cancel_button(),
                InlineKeyboardButton(text=tr(t, "btn_back", "🔙 Back"), callback_data="menu:more", style=STYLE_BLUE),
            ]
        ]
    )


def font_style_result_keyboard(t: Translator | None = None) -> InlineKeyboardMarkup:
    """Keyboard shown below converted Unicode font styles."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tr(t, "btn_convert_another", "🔄 Convert Another Text"), callback_data="menu:fonts", style=STYLE_GREEN),
                InlineKeyboardButton(text=tr(t, "btn_back", "🔙 Back"), callback_data="menu:more", style=STYLE_BLUE),
            ]
        ]
    )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
