# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""User-facing colorful inline keyboard builders using Telegram ButtonStyle (blue/green/red)."""

from __future__ import annotations

from typing import Any, Callable, Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from keyboards.styles import STYLE_BLUE, STYLE_GREEN, STYLE_RED
from localization.manager import SUPPORTED_LANGUAGES
from utils.pagination import PageResult, build_callback_data
from utils.security import normalize_tg_link

Translator = Callable[..., str]


def main_menu_keyboard(
    t: Translator,
    *,
    is_admin: bool = False,
    update_channel: str = "",
    support_group: str = "",
) -> InlineKeyboardMarkup:
    """Premium 12-item colorful main menu plus channel/support and admin buttons."""
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(text=t("btn_search"), callback_data="menu:search", style=STYLE_BLUE),
            InlineKeyboardButton(text=t("btn_trending"), callback_data="disc:trending:1", style=STYLE_GREEN),
        ],
        [
            InlineKeyboardButton(text=t("btn_top"), callback_data="disc:top:1", style=STYLE_BLUE),
            InlineKeyboardButton(text=t("btn_popular"), callback_data="disc:popular:1", style=STYLE_BLUE),
        ],
        [
            InlineKeyboardButton(text=t("btn_latest"), callback_data="disc:latest:1", style=STYLE_GREEN),
            InlineKeyboardButton(text=t("btn_available"), callback_data="disc:available:1", style=STYLE_BLUE),
        ],
        [
            InlineKeyboardButton(text=t("btn_account"), callback_data="menu:account", style=STYLE_BLUE),
            InlineKeyboardButton(text=t("btn_premium"), callback_data="menu:premium", style=STYLE_GREEN),
        ],
        [
            InlineKeyboardButton(text=t("btn_history"), callback_data="menu:history", style=STYLE_BLUE),
            InlineKeyboardButton(text=t("btn_language"), callback_data="menu:language", style=STYLE_BLUE),
        ],
        [
            InlineKeyboardButton(text=t("btn_help"), callback_data="menu:help", style=STYLE_BLUE),
            InlineKeyboardButton(text=t("btn_about"), callback_data="menu:about", style=STYLE_BLUE),
        ],
    ]

    ext_row: list[InlineKeyboardButton] = []
    update_url = normalize_tg_link(update_channel)
    support_url = normalize_tg_link(support_group)
    if update_url:
        ext_row.append(InlineKeyboardButton(text=t("btn_update_channel"), url=update_url, style=STYLE_GREEN))
    if support_url:
        ext_row.append(InlineKeyboardButton(text=t("btn_support_group"), url=support_url, style=STYLE_BLUE))
    if ext_row:
        rows.append(ext_row)

    rows.append(
        [
            InlineKeyboardButton(
                text=t("btn_developer"),
                callback_data="menu:developer",
                style=STYLE_GREEN,
            ),
            InlineKeyboardButton(
                text=t("btn_developer_profile"),
                url="https://t.me/raj_dev_01",
                style=STYLE_BLUE,
            ),
        ]
    )

    if is_admin:
        rows.append([InlineKeyboardButton(text=t("btn_admin"), callback_data="adm:dash", style=STYLE_RED)])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def developer_profile_keyboard(
    t: Translator,
    *,
    update_channel: str = "",
) -> InlineKeyboardMarkup:
    """Colorful keyboard attached to the Developer Profile photo card."""
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="👤 Contact @raj_dev_01",
                url="https://t.me/raj_dev_01",
                style=STYLE_BLUE,
            )
        ]
    ]
    update_url = normalize_tg_link(update_channel)
    if update_url:
        rows.append([InlineKeyboardButton(text=t("btn_update_channel"), url=update_url, style=STYLE_GREEN)])
    rows.append([InlineKeyboardButton(text=t("btn_home"), callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def search_results_keyboard(
    page_result: PageResult[dict[str, Any]],
    *,
    query_token: str,
    t: Translator,
    quality_filter: str = "all",
    suggestion: str | None = None,
) -> InlineKeyboardMarkup:
    """Build paginated colorful file list keyboard with quality filter strip and suggestion."""
    rows: list[list[InlineKeyboardButton]] = []

    for item in page_result.items:
        title = str(item.get("title") or item.get("file_name") or "Movie")[:30]
        quality = str(item.get("quality") or "")
        size_mb = int(item.get("file_size") or 0) / (1024 * 1024)
        label = f"{title} · {quality} · {size_mb:.0f}MB" if size_mb >= 1 else f"{title} · {quality}"
        fp = str(item.get("fingerprint", ""))[:24]
        item_style = STYLE_GREEN if quality in ("1080p", "2160p") else STYLE_BLUE
        rows.append(
            [InlineKeyboardButton(text=label[:60], callback_data=build_callback_data("file", fp), style=item_style)]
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

    # Quality filter bar: active filter is Green, others Blue
    qual_row: list[InlineKeyboardButton] = []
    for q in ("all", "480p", "720p", "1080p", "2160p"):
        mark = "• " if quality_filter == q else ""
        label = "All" if q == "all" else q
        qual_row.append(
            InlineKeyboardButton(
                text=f"{mark}{label}",
                callback_data=build_callback_data("sq", query_token, q, 1),
                style=STYLE_GREEN if quality_filter == q else STYLE_BLUE,
            )
        )
    rows.append(qual_row)

    nav_row: list[InlineKeyboardButton] = []
    if page_result.has_prev:
        nav_row.append(
            InlineKeyboardButton(
                text=t("btn_prev"),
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
                text=t("btn_next"),
                callback_data=build_callback_data("sq", query_token, quality_filter, page_result.page + 1),
                style=STYLE_BLUE,
            )
        )
    rows.append(nav_row)
    rows.append([InlineKeyboardButton(text=t("btn_home"), callback_data="menu:home", style=STYLE_BLUE)])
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
                text=t("btn_prev"),
                callback_data=build_callback_data("disc", category, page - 1),
                style=STYLE_BLUE,
            )
        )
    nav.append(InlineKeyboardButton(text=f"{page}/{max(1, total_pages)}", callback_data="noop", style=STYLE_BLUE))
    if page < total_pages:
        nav.append(
            InlineKeyboardButton(
                text=t("btn_next"),
                callback_data=build_callback_data("disc", category, page + 1),
                style=STYLE_BLUE,
            )
        )
    rows.append(nav)
    rows.append([InlineKeyboardButton(text=t("btn_home"), callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def force_sub_keyboard(missing_channels: Sequence[dict[str, Any]], verify_label: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for idx, ch in enumerate(missing_channels, start=1):
        title = str(ch.get("title") or f"Channel {idx}")[:30]
        link = ch.get("resolved_link") or normalize_tg_link(ch.get("invite_link", ""))
        if link:
            rows.append([InlineKeyboardButton(text=f"Join {title}", url=link, style=STYLE_BLUE)])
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
    rows.append([InlineKeyboardButton(text=t("btn_home"), callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def plans_keyboard(plans: Sequence[dict[str, Any]], t: Translator) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for plan in plans:
        pid = str(plan["plan_id"])
        name = str(plan["name"])
        price = int(plan["price"])
        cur = str(plan.get("currency", "INR"))
        days = int(plan["duration_days"])
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{name} · {days}d · {cur} {price}",
                    callback_data=build_callback_data("plan", pid),
                    style=STYLE_GREEN,
                )
            ]
        )
    rows.append([InlineKeyboardButton(text=t("btn_home"), callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def history_keyboard(t: Translator, *, has_items: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if has_items:
        rows.append([InlineKeyboardButton(text=t("btn_clear_history"), callback_data="hist:clear", style=STYLE_RED)])
    rows.append([InlineKeyboardButton(text=t("btn_home"), callback_data="menu:home", style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_home_keyboard(t: Translator) -> InlineKeyboardMarkup:
    """Single colorful Main Menu button so users never get stuck on sub-pages."""
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=t("btn_home"), callback_data="menu:home", style=STYLE_BLUE)]]
    )
