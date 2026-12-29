# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""TMDB discovery handlers: Trending, Top Rated, Popular, Latest, Available Movies."""

from __future__ import annotations

from typing import Callable

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from database.repositories import DatabaseRepositories
from keyboards.user_kb import back_home_keyboard, discovery_pagination_keyboard, top_searches_keyboard
from tmdb.client import TMDBClient
from tmdb.formatter import format_movie_card, poster_url
from utils.pagination import paginate_items, parse_callback_data
from utils.security import escape_html
from utils.telegram_ui import safe_edit_or_send

router = Router(name="user_discovery")
Translator = Callable[..., str]


async def _show_discovery(
    *,
    category: str,
    page: int,
    tmdb: TMDBClient,
    repos: DatabaseRepositories,
    t: Translator,
) -> tuple[str, object]:
    title_map = {
        "trending": "🔥 Trending Movies",
        "top": "⭐ Top Rated Movies",
        "popular": "🎬 Popular Movies",
        "latest": "🆕 Latest Indexed Movies",
        "available": "📂 Available Movies",
    }
    heading = title_map.get(category, "Movies")

    if category in ("trending", "top", "popular") and tmdb.is_configured:
        if category == "trending":
            items = await tmdb.get_trending(page=page)
        elif category == "top":
            items = await tmdb.get_top_rated(page=page)
        else:
            items = await tmdb.get_popular(page=page)
        lines = [f"<b>{heading}</b> · Page {page}"]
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

    # Database fallback for Latest, Available, or when TMDB key is not set
    if category == "available":
        movies = await repos.list_movies(sort_field="popularity", limit=40)
        paged = paginate_items(movies, page=page, per_page=8)
        lines = [f"<b>{heading}</b> · Page {paged.page}/{paged.total_pages}"]
        for idx, movie in enumerate(paged.items, start=1):
            lines.append(f"{idx}. <b>{escape_html(movie.get('title'))}</b> ({movie.get('year') or 'N/A'})")
        if not paged.items:
            lines.append("No movies indexed yet. Add an authorized channel to begin.")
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
    lines = [f"<b>{heading}</b> · Page {paged.page}/{paged.total_pages}"]
    for idx, doc in enumerate(paged.items, start=1):
        lines.append(
            f"{idx}. <b>{escape_html(doc.get('title'))}</b> · {escape_html(doc.get('quality', 'Unknown'))}"
        )
    if not paged.items:
        lines.append("No files indexed yet.")
    kb = discovery_pagination_keyboard(
        category=category,
        page=paged.page,
        total_pages=paged.total_pages,
        items=paged.items,
        t=t,
    )
    return "\n".join(lines), kb


@router.message(Command("trending"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cmd_trending(message: Message, tmdb: TMDBClient, repos: DatabaseRepositories, t: Translator) -> None:
    text, kb = await _show_discovery(category="trending", page=1, tmdb=tmdb, repos=repos, t=t)
    await message.answer(text, reply_markup=kb)


@router.message(Command("top"))
async def cmd_top(message: Message, t: Translator) -> None:
    text = (
        "🔥 <b>Top Searches</b>\n\n"
        "Pick a category below to explore trending, popular, latest, or top rated movies."
    )
    await message.answer(text, reply_markup=top_searches_keyboard(t))


@router.message(Command("latest"))
async def cmd_latest(message: Message, tmdb: TMDBClient, repos: DatabaseRepositories, t: Translator) -> None:
    text, kb = await _show_discovery(category="latest", page=1, tmdb=tmdb, repos=repos, t=t)
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("disc:"))
async def cb_discovery(
    callback: CallbackQuery,
    tmdb: TMDBClient,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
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
    t: Translator,
) -> None:
    parts = parse_callback_data(callback.data, "tmdb")
    if not parts:
        await callback.answer()
        return
    try:
        tmdb_id = int(parts[0])
    except ValueError:
        await callback.answer("Invalid movie ID.", show_alert=True)
        return

    details = await tmdb.get_movie_details(tmdb_id) if tmdb.is_configured else {}
    if not details:
        details = await repos.get_movie_by_tmdb_id(tmdb_id) or {}
    if not details:
        await callback.answer("Movie details unavailable.", show_alert=True)
        return

    file_count = await repos.db["files"].count_documents({"tmdb_id": tmdb_id})
    caption = format_movie_card(details, available_files=file_count)
    poster = poster_url(details.get("poster_path"))
    kb = back_home_keyboard(t)

    await callback.answer()
    if callback.message:
        if poster:
            try:
                await callback.message.answer_photo(photo=poster, caption=caption, reply_markup=kb)
                return
            except Exception:
                pass
        await callback.message.answer(caption, reply_markup=kb)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
