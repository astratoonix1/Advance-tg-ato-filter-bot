# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""TMDB & Available Movies discovery handlers with poster Get File & selector flows."""

from __future__ import annotations

import hashlib
import logging
from typing import Any, Callable

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, LinkPreviewOptions, Message

from config import Settings
from database.repositories import DatabaseRepositories
from keyboards.user_kb import (
    back_home_keyboard,
    discovery_pagination_keyboard,
    file_selector_keyboard,
    movie_poster_keyboard,
    quota_exceeded_keyboard,
    top_searches_keyboard,
)
from localization.manager import tr
from services.cache import CacheService
from services.movie_requests import submit_movie_request
from services.premium import QUOTA_ERROR_TEXT, PremiumService, format_quota_exceeded_text
from tmdb.client import TMDBClient
from tmdb.formatter import format_movie_card, poster_url
from utils.log_channel import LogChannelService
from utils.pagination import paginate_items, parse_callback_data
from utils.security import escape_html, sanitize_query
from utils.telegram_ui import is_media_message, safe_edit_or_send
from utils.ui import render_screen

logger = logging.getLogger(__name__)
router = Router(name="user_discovery")
Translator = Callable[..., str]
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


def _short_token(raw: str) -> str:
    return hashlib.sha1((raw or "movie").encode("utf-8")).hexdigest()[:10]


def _extract_year(movie: dict[str, Any]) -> int | None:
    raw = str(movie.get("release_date") or movie.get("year") or "").strip()[:4]
    if raw.isdigit():
        return int(raw)
    return None


def _serialize_selector_file(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "fingerprint": str(doc.get("fingerprint", "")),
        "title": str(doc.get("title") or doc.get("file_name") or "Movie"),
        "file_name": str(doc.get("file_name", "")),
        "quality": str(doc.get("quality") or "Unknown"),
        "file_size": int(doc.get("file_size") or 0),
    }


async def _show_discovery(
    *,
    category: str,
    page: int,
    tmdb: TMDBClient,
    repos: DatabaseRepositories,
    t: Translator,
) -> tuple[str, object]:
    title_map = {
        "trending": tr(t, "btn_trending", "🔥 Trending Movies"),
        "top": tr(t, "btn_top", "⭐ Top Rated Movies"),
        "popular": tr(t, "btn_popular", "🎬 Popular Movies"),
        "latest": tr(t, "discovery_latest_indexed", "🆕 Latest Indexed Movies"),
        "available": tr(t, "btn_available", "📂 Available Movies"),
    }
    heading = title_map.get(category, tr(t, "discovery_movies_fallback", "Movies"))

    if category in ("trending", "top", "popular") and tmdb.is_configured:
        if category == "trending":
            items = await tmdb.get_trending(page=page)
        elif category == "top":
            items = await tmdb.get_top_rated(page=page)
        else:
            items = await tmdb.get_popular(page=page)
        lines = [tr(t, "discovery_page_header", "<b>{heading}</b> · Page {page}", heading=heading, page=page)]
        for idx, movie in enumerate(items[:8], start=1):
            year = str(movie.get("release_date") or "")[:4] or "N/A"
            rating = float(movie.get("vote_average") or 0.0)
            lines.append(f"{idx}. <b>{escape_html(movie.get('title'))}</b> ({year}) · ⭐ {rating:.1f}")
        kb = discovery_pagination_keyboard(
            category=category,
            page=page,
            total_pages=5,
            items=items[:8],
            t=t,
        )
        return "\n".join(lines), kb

    if category == "available":
        movies = await repos.list_movies(sort_field="popularity", limit=40)
        paged = paginate_items(movies, page=page, per_page=8)
        lines = [
            tr(
                t,
                "discovery_page_of_header",
                "<b>{heading}</b> · Page {page}/{total_pages}",
                heading=heading,
                page=paged.page,
                total_pages=paged.total_pages,
            )
        ]
        for idx, movie in enumerate(paged.items, start=1):
            lines.append(f"{idx}. <b>{escape_html(movie.get('title'))}</b> ({movie.get('year') or 'N/A'})")
        if not paged.items:
            lines.append(tr(t, "discovery_no_movies", "No movies indexed yet. Add an authorized channel to begin."))
        kb = discovery_pagination_keyboard(
            category=category,
            page=paged.page,
            total_pages=paged.total_pages,
            items=paged.items,
            t=t,
        )
        return "\n".join(lines), kb

    files = await repos.get_latest_files(limit=40)
    paged = paginate_items(files, page=page, per_page=8)
    lines = [
        tr(
            t,
            "discovery_page_of_header",
            "<b>{heading}</b> · Page {page}/{total_pages}",
            heading=heading,
            page=paged.page,
            total_pages=paged.total_pages,
        )
    ]
    for idx, doc in enumerate(paged.items, start=1):
        lines.append(
            f"{idx}. <b>{escape_html(doc.get('title'))}</b> · {escape_html(doc.get('quality', 'Unknown'))}"
        )
    if not paged.items:
        lines.append(tr(t, "discovery_no_files", "No files indexed yet."))
    kb = discovery_pagination_keyboard(
        category=category,
        page=paged.page,
        total_pages=paged.total_pages,
        items=paged.items,
        t=t,
    )
    return "\n".join(lines), kb


async def _send_movie_poster_card(
    target_event: CallbackQuery | Message,
    *,
    details: dict[str, Any],
    tmdb_id: int,
    movie_token: str,
    repos: DatabaseRepositories,
    back_callback: str = "disc:available:1",
    t: Translator | None = None,
) -> None:
    title = str(details.get("title") or "")
    year = _extract_year(details)
    matching_files = await repos.find_files_for_movie(
        tmdb_id=tmdb_id or None,
        title=title,
        year=year,
        limit=50,
    )
    file_count = len(matching_files)
    caption = format_movie_card(details, available_files=file_count, t=t)
    poster = poster_url(details.get("poster_path"))
    kb = movie_poster_keyboard(
        file_count=file_count,
        tmdb_id=tmdb_id,
        movie_token=movie_token,
        back_callback=back_callback,
        t=t,
    )

    if poster:
        try:
            await render_screen(
                target_event,
                text=caption[:1020],
                reply_markup=kb,
                photo=poster,
                preserve_media=True,
            )
            return
        except Exception as exc:
            logger.warning(
                "Poster photo failed (%s) for tmdb_id=%s; falling back to text card.",
                type(exc).__name__,
                tmdb_id,
            )
    await render_screen(
        target_event,
        text=caption,
        reply_markup=kb,
        photo=None,
        preserve_media=True,
    )


@router.message(Command("trending"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cmd_trending(
    message: Message,
    tmdb: TMDBClient,
    repos: DatabaseRepositories,
    premium: PremiumService,
    t: Translator,
    is_admin: bool = False,
) -> None:
    allowed, tier_info = await premium.check_search_allowed(
        message.from_user.id,
        is_admin=is_admin,
        handler="cmd_trending",
    )
    if not allowed:
        if tier_info.get("error"):
            await message.answer(tr(t, "quota_error_text", QUOTA_ERROR_TEXT), link_preview_options=_NO_PREVIEW)
            return
        await message.answer(
            format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=getattr(message.chat, "type", "") in ("group", "supergroup"), t=t),
            link_preview_options=_NO_PREVIEW,
        )
        return
    text, kb = await _show_discovery(category="trending", page=1, tmdb=tmdb, repos=repos, t=t)
    await message.answer(text, reply_markup=kb, link_preview_options=_NO_PREVIEW)


@router.message(Command("top"))
async def cmd_top(
    message: Message,
    premium: PremiumService,
    t: Translator,
    is_admin: bool = False,
) -> None:
    allowed, tier_info = await premium.check_search_allowed(
        message.from_user.id,
        is_admin=is_admin,
        handler="cmd_top",
    )
    if not allowed:
        if tier_info.get("error"):
            await message.answer(tr(t, "quota_error_text", QUOTA_ERROR_TEXT), link_preview_options=_NO_PREVIEW)
            return
        await message.answer(
            format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=getattr(message.chat, "type", "") in ("group", "supergroup"), t=t),
            link_preview_options=_NO_PREVIEW,
        )
        return
    text = tr(
        t,
        "top_searches_text",
        "<b>🔥 𝗧𝗢𝗣 𝗦𝗘𝗔𝗥𝗖𝗛𝗘𝗦</b>\n━━━━━━━━━━━━━━━━\n"
        "Pick a category below to explore trending, popular, latest, or top rated movies.",
    )
    await message.answer(text, reply_markup=top_searches_keyboard(t), link_preview_options=_NO_PREVIEW)


@router.message(Command("latest"))
async def cmd_latest(
    message: Message,
    tmdb: TMDBClient,
    repos: DatabaseRepositories,
    premium: PremiumService,
    t: Translator,
    is_admin: bool = False,
) -> None:
    allowed, tier_info = await premium.check_search_allowed(
        message.from_user.id,
        is_admin=is_admin,
        handler="cmd_latest",
    )
    if not allowed:
        if tier_info.get("error"):
            await message.answer(tr(t, "quota_error_text", QUOTA_ERROR_TEXT), link_preview_options=_NO_PREVIEW)
            return
        await message.answer(
            format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=getattr(message.chat, "type", "") in ("group", "supergroup"), t=t),
            link_preview_options=_NO_PREVIEW,
        )
        return
    text, kb = await _show_discovery(category="latest", page=1, tmdb=tmdb, repos=repos, t=t)
    await message.answer(text, reply_markup=kb, link_preview_options=_NO_PREVIEW)


@router.message(Command("tmdb"))
async def cmd_tmdb_search(
    message: Message,
    tmdb: TMDBClient,
    premium: PremiumService,
    t: Translator,
    is_admin: bool = False,
) -> None:
    allowed, tier_info = await premium.check_search_allowed(
        message.from_user.id,
        is_admin=is_admin,
        handler="cmd_tmdb",
    )
    if not allowed:
        if tier_info.get("error"):
            await message.answer(tr(t, "quota_error_text", QUOTA_ERROR_TEXT), link_preview_options=_NO_PREVIEW)
            return
        await message.answer(
            format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=getattr(message.chat, "type", "") in ("group", "supergroup"), t=t),
            link_preview_options=_NO_PREVIEW,
        )
        return
    if not tmdb.is_configured:
        await message.answer(
            tr(
                t,
                "tmdb_not_configured",
                "TMDB search is not configured yet. Please send any movie name to search indexed files directly.",
            ),
            link_preview_options=_NO_PREVIEW,
        )
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer(
            tr(
                t,
                "tmdb_usage",
                "Usage: <code>/tmdb Inception</code>\nSend a movie title to view posters and fetch files.",
            ),
            link_preview_options=_NO_PREVIEW,
        )
        return
    query = sanitize_query(parts[1], max_length=100)
    results = await tmdb.search_movie(query, page=1)
    if not results:
        await message.answer(
            tr(t, "tmdb_no_matches", "No TMDB matches found for <b>{query}</b>.", query=escape_html(query)),
            link_preview_options=_NO_PREVIEW,
        )
        return
    lines = [tr(t, "tmdb_results_header", "<b>🎬 TMDB Results for:</b> <code>{query}</code>", query=escape_html(query))]
    for idx, movie in enumerate(results[:8], start=1):
        year = str(movie.get("release_date") or "")[:4] or "N/A"
        rating = float(movie.get("vote_average") or 0.0)
        lines.append(f"{idx}. <b>{escape_html(movie.get('title'))}</b> ({year}) · ⭐ {rating:.1f}")
    kb = discovery_pagination_keyboard(
        category="popular",
        page=1,
        total_pages=1,
        items=results[:8],
        t=t,
    )
    await message.answer("\n".join(lines), reply_markup=kb, link_preview_options=_NO_PREVIEW)


@router.callback_query(F.data.startswith("disc:"))
async def cb_discovery(
    callback: CallbackQuery,
    tmdb: TMDBClient,
    repos: DatabaseRepositories,
    premium: PremiumService,
    t: Translator,
    is_admin: bool = False,
) -> None:
    allowed, tier_info = await premium.check_search_allowed(
        callback.from_user.id,
        is_admin=is_admin,
        handler="cb_discovery",
    )
    if not allowed:
        if tier_info.get("error"):
            await render_screen(callback, text=tr(t, "quota_error_text", QUOTA_ERROR_TEXT), reply_markup=None, photo=None, preserve_media=True)
            await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=False)
            return
        await render_screen(
            callback,
            text=format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=False, t=t),
            photo=None,
            preserve_media=True,
        )
        await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=False)
        return
    parts = parse_callback_data(callback.data, "disc")
    if not parts or len(parts) < 2:
        await callback.answer()
        return
    category = parts[0]
    try:
        page = max(1, int(parts[1]))
    except ValueError:
        page = 1
    text, kb = await _show_discovery(category=category, page=page, tmdb=tmdb, repos=repos, t=t)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("tmdb:"))
async def cb_tmdb_details(
    callback: CallbackQuery,
    tmdb: TMDBClient,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    is_admin: bool = False,
    t: Translator | None = None,
) -> None:
    allowed, tier_info = await premium.check_search_allowed(
        callback.from_user.id,
        is_admin=is_admin,
        handler="cb_tmdb_details",
    )
    if not allowed:
        if tier_info.get("error"):
            await render_screen(callback, text=tr(t, "quota_error_text", QUOTA_ERROR_TEXT), reply_markup=None, photo=None, preserve_media=True)
            await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=False)
            return
        await render_screen(
            callback,
            text=format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=False, t=t),
            photo=None,
            preserve_media=True,
        )
        await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=False)
        return
    parts = parse_callback_data(callback.data, "tmdb")
    if not parts:
        await callback.answer()
        return
    try:
        tmdb_id = int(parts[0])
    except ValueError:
        await callback.answer(tr(t, "tmdb_invalid_id", "Invalid movie ID."), show_alert=False)
        return

    details = await tmdb.get_movie_details(tmdb_id) if tmdb.is_configured else {}
    if not details:
        details = await repos.get_movie_by_tmdb_id(tmdb_id) or {}
    if not details:
        await callback.answer(tr(t, "tmdb_unavailable", "Movie details unavailable."), show_alert=False)
        return

    token = _short_token(f"tmdb:{tmdb_id}")
    await cache.set_json(
        f"mvtok:{token}",
        {
            "tmdb_id": tmdb_id,
            "title": str(details.get("title") or ""),
            "year": _extract_year(details),
            "back": "disc:available:1",
        },
        ttl=3600,
    )
    await _send_movie_poster_card(
        callback,
        details=details,
        tmdb_id=tmdb_id,
        movie_token=token,
        repos=repos,
        back_callback="disc:available:1",
        t=t,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("dbmv:"))
async def cb_db_movie_details(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    is_admin: bool = False,
    t: Translator | None = None,
) -> None:
    """Open poster/detail card for an indexed Available Movie lacking a TMDB ID."""
    allowed, tier_info = await premium.check_search_allowed(
        callback.from_user.id,
        is_admin=is_admin,
        handler="cb_db_movie_details",
    )
    if not allowed:
        if tier_info.get("error"):
            await render_screen(callback, text=tr(t, "quota_error_text", QUOTA_ERROR_TEXT), reply_markup=None, photo=None, preserve_media=True)
            await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=False)
            return
        await render_screen(
            callback,
            text=format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=False, t=t),
            photo=None,
            preserve_media=True,
        )
        await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=False)
        return
    parts = parse_callback_data(callback.data, "dbmv")
    if not parts:
        await callback.answer()
        return
    movie = await repos.get_movie_by_id(parts[0])
    if not movie:
        await callback.answer(tr(t, "db_movie_not_found", "Movie not found in database."), show_alert=False)
        return

    tmdb_id = int(movie.get("tmdb_id") or 0)
    token = _short_token(f"dbmv:{parts[0]}")
    await cache.set_json(
        f"mvtok:{token}",
        {
            "tmdb_id": tmdb_id,
            "title": str(movie.get("title") or ""),
            "year": _extract_year(movie),
            "back": "disc:available:1",
        },
        ttl=3600,
    )
    await _send_movie_poster_card(
        callback,
        details=movie,
        tmdb_id=tmdb_id,
        movie_token=token,
        repos=repos,
        back_callback="disc:available:1",
        t=t,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("getfile:"))
async def cb_get_file(
    callback: CallbackQuery,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    t: Translator,
    is_admin: bool = False,
) -> None:
    """Deliver immediately to PM if 1 file matches, else open a paginated quality/file selector."""
    parts = parse_callback_data(callback.data, "getfile")
    if not parts:
        await callback.answer()
        return

    tmdb_id = 0
    title = ""
    year: int | None = None
    back_cb = "disc:available:1"

    if parts[0] == "k" and len(parts) >= 2:
        meta = await cache.get_json(f"mvtok:{parts[1]}")
        if not isinstance(meta, dict):
            await callback.answer(tr(t, "getfile_session_expired", "Session expired. Please open the movie again."), show_alert=False)
            return
        tmdb_id = int(meta.get("tmdb_id") or 0)
        title = str(meta.get("title") or "")
        year = int(meta["year"]) if meta.get("year") else None
        back_cb = str(meta.get("back") or "disc:available:1")
    else:
        try:
            tmdb_id = int(parts[0])
        except ValueError:
            await callback.answer(tr(t, "getfile_invalid_selection", "Invalid movie selection."), show_alert=False)
            return
        meta = await cache.get_json(f"mvtok:{_short_token(f'tmdb:{tmdb_id}')}")
        if isinstance(meta, dict):
            title = str(meta.get("title") or "")
            year = int(meta["year"]) if meta.get("year") else None
        else:
            db_movie = await repos.get_movie_by_tmdb_id(tmdb_id)
            if db_movie:
                title = str(db_movie.get("title") or "")
                year = _extract_year(db_movie)

    matches = await repos.find_files_for_movie(
        tmdb_id=tmdb_id or None,
        title=title,
        year=year,
        limit=50,
    )
    if not matches:
        await callback.answer(
            tr(t, "getfile_not_available_alert", "❌ Not available yet. Tap Request Movie to ask the admin."),
            show_alert=False,
        )
        return

    if len(matches) == 1:
        from handlers.user.search import handle_file_delivery_callback

        await handle_file_delivery_callback(
            callback,
            bot=bot,
            settings=settings,
            repos=repos,
            cache=cache,
            premium=premium,
            doc=matches[0],
            t=t,
            is_admin=is_admin,
        )
        return

    allowed, tier_info = await premium.check_search_allowed(
        callback.from_user.id,
        is_admin=is_admin,
        handler="cb_get_file_selector",
    )
    if not allowed:
        if tier_info.get("error"):
            await render_screen(callback, text=tr(t, "quota_error_text", QUOTA_ERROR_TEXT), reply_markup=None, photo=None, preserve_media=True)
            await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=False)
            return
        await render_screen(
            callback,
            text=format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=False, t=t),
            photo=None,
            preserve_media=True,
        )
        await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=False)
        return

    serialized = [_serialize_selector_file(doc) for doc in matches]
    sel_token = _short_token(f"sel:{tmdb_id}:{title}:{len(serialized)}")
    await cache.set_json(
        f"gsel:{sel_token}",
        {"items": serialized, "title": title or serialized[0]["title"], "back": back_cb},
        ttl=1800,
    )
    paged = paginate_items(serialized, page=1, per_page=8)
    header = tr(
        t,
        "getfile_selector_header",
        "<b>📥 𝗦𝗘𝗟𝗘𝗖𝗧 𝗙𝗜𝗟𝗘 / 𝗤𝗨𝗔𝗟𝗜𝗧𝗬</b>\n━━━━━━━━━━━━━━━━\n"
        "Movie: <b>{title}</b>\n"
        "Found <b>{count}</b> files · Page {page}/{total_pages}",
        title=escape_html(title or serialized[0]["title"]),
        count=len(serialized),
        page=paged.page,
        total_pages=paged.total_pages,
    )
    kb = file_selector_keyboard(paged, selector_token=sel_token, back_callback=back_cb, t=t)
    await render_screen(
        callback,
        text=header,
        reply_markup=kb,
        photo=None,
        preserve_media=True,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("getpg:"))
async def cb_get_file_page(
    callback: CallbackQuery,
    cache: CacheService,
    premium: PremiumService,
    t: Translator,
    is_admin: bool = False,
) -> None:
    allowed, tier_info = await premium.check_search_allowed(
        callback.from_user.id,
        is_admin=is_admin,
        handler="cb_get_file_page",
    )
    if not allowed:
        if tier_info.get("error"):
            await safe_edit_or_send(callback, tr(t, "quota_error_text", QUOTA_ERROR_TEXT))
            await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=False)
            return
        await safe_edit_or_send(
            callback,
            format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=False, t=t),
        )
        await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=False)
        return
    parts = parse_callback_data(callback.data, "getpg")
    if not parts or len(parts) < 2:
        await callback.answer()
        return
    sel_token = parts[0]
    try:
        page = max(1, int(parts[1]))
    except ValueError:
        page = 1

    stored = await cache.get_json(f"gsel:{sel_token}")
    if not isinstance(stored, dict) or not stored.get("items"):
        await callback.answer(tr(t, "getfile_selector_expired", "File selector expired. Please tap Get File again."), show_alert=False)
        return

    items = list(stored["items"])
    title = str(stored.get("title") or "Movie")
    back_cb = str(stored.get("back") or "disc:available:1")
    paged = paginate_items(items, page=page, per_page=8)
    header = tr(
        t,
        "getfile_selector_header",
        "<b>📥 𝗦𝗘𝗟𝗘𝗖𝗧 𝗙𝗜𝗟𝗘 / 𝗤𝗨𝗔𝗟𝗜𝗧𝗬</b>\n━━━━━━━━━━━━━━━━\n"
        "Movie: <b>{title}</b>\n"
        "Found <b>{count}</b> files · Page {page}/{total_pages}",
        title=escape_html(title),
        count=len(items),
        page=paged.page,
        total_pages=paged.total_pages,
    )
    kb = file_selector_keyboard(paged, selector_token=sel_token, back_callback=back_cb, t=t)
    await safe_edit_or_send(callback, header, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("reqmv:"))
async def cb_request_movie(
    callback: CallbackQuery,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    cache: CacheService,
    log_channel: LogChannelService,
    t: Translator,
    tmdb: TMDBClient | None = None,
) -> None:
    """Persist & forward a TMDB poster movie request using the shared dedup workflow."""
    parts = parse_callback_data(callback.data, "reqmv")
    if not parts:
        await callback.answer()
        return

    tmdb_id = 0
    title = "Unknown Movie"
    try:
        if parts[0] == "k" and len(parts) >= 2:
            meta = await cache.get_json(f"mvtok:{parts[1]}")
            if isinstance(meta, dict):
                tmdb_id = int(meta.get("tmdb_id") or 0)
                title = str(meta.get("title") or title)
        else:
            try:
                tmdb_id = int(parts[0])
            except ValueError:
                tmdb_id = 0
            meta = await cache.get_json(f"mvtok:{_short_token(f'tmdb:{tmdb_id}')}")
            if isinstance(meta, dict) and meta.get("title"):
                title = str(meta["title"])
            elif tmdb_id:
                db_movie = await repos.get_movie_by_tmdb_id(tmdb_id)
                if db_movie and db_movie.get("title"):
                    title = str(db_movie["title"])
                elif tmdb is not None and tmdb.is_configured:
                    try:
                        details = await tmdb.get_movie_details(tmdb_id)
                        if isinstance(details, dict) and details.get("title"):
                            title = str(details["title"])
                    except Exception as exc:
                        logger.debug("TMDB fallback title lookup failed for %s: %s", tmdb_id, type(exc).__name__)
    except Exception as exc:
        logger.warning("Failed resolving movie request metadata (%s: %s).", type(exc).__name__, exc)

    user = callback.from_user
    full_name = " ".join(p for p in (getattr(user, "first_name", ""), getattr(user, "last_name", "")) if p).strip() or "User"
    username = str(getattr(user, "username", "") or "")

    try:
        res = await submit_movie_request(
            bot=bot,
            settings=settings,
            repos=repos,
            log_channel=log_channel,
            user_id=user.id,
            full_name=full_name,
            username=username,
            query=title,
            tmdb_id=tmdb_id or None,
        )
    except Exception:
        logger.exception("Movie request submission failed for user=%s tmdb_id=%s title=%r", getattr(user, "id", 0), tmdb_id, title)
        confirm_text = tr(
            t,
            "req_error_text",
            "⚠️ We noted your request for <b>{title}</b>, but couldn't forward it right now. "
            "Please try again shortly.",
            title=escape_html(title),
        )
        await callback.answer(tr(t, "req_error_toast", "Please try again shortly."), show_alert=False)
        await render_screen(
            callback,
            text=confirm_text,
            reply_markup=back_home_keyboard(t),
            photo=None,
            preserve_media=True,
        )
        return

    if res["status"] == "duplicate":
        confirm_text = tr(
            t,
            "req_duplicate_text",
            "ℹ️ You've already requested <b>{title}</b> recently. "
            "Our admin has it in the queue and will check it soon!",
            title=escape_html(title),
        )
        await callback.answer(tr(t, "req_duplicate_toast", "Already requested recently."))
    else:
        confirm_text = tr(
            t,
            "req_submitted_text",
            "✅ Your request for <b>{title}</b> has been sent to the admin! "
            "We'll try to upload it soon.",
            title=escape_html(title),
        )
        await callback.answer(tr(t, "req_submitted_toast", "Request sent!"))

    await render_screen(
        callback,
        text=confirm_text,
        reply_markup=back_home_keyboard(t),
        photo=None,
        preserve_media=True,
    )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
