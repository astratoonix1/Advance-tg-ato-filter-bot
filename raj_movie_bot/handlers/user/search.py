# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Auto-filter search engine with Request Admin, TMDB search banner, and in-place UI."""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any, Callable

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, LinkPreviewOptions, Message

from config import Settings
from database.repositories import DatabaseRepositories
from indexing.matcher import correct_spelling, rank_file_matches
from indexing.parser import parse_search_filters
from keyboards.user_kb import (
    back_home_keyboard,
    request_admin_keyboard,
    search_results_keyboard,
)
from services.ai_messages import get_friendly_message
from services.cache import CacheService
from services.file_delivery import deliver_indexed_file
from services.movie_requests import format_movie_not_found_text, submit_movie_request
from services.premium import PremiumService
from tmdb.client import TMDBClient
from tmdb.formatter import poster_url
from utils.log_channel import LogChannelService
from utils.pagination import paginate_items, parse_callback_data
from utils.security import escape_html, sanitize_query
from utils.telegram_ui import safe_edit_or_send
from utils.ui import render_screen

logger = logging.getLogger(__name__)
router = Router(name="user_search")
Translator = Callable[..., str]
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


def _query_token(raw_query: str) -> str:
    return hashlib.sha1(raw_query.lower().encode("utf-8")).hexdigest()[:10]


async def _fetch_search_tmdb_poster(
    *,
    tmdb: TMDBClient | None,
    clean_title: str,
    year: int | None,
    enabled: bool,
) -> str | None:
    """Fetch top TMDB poster URL when toggle is ON; silently skip/return None otherwise."""
    if not enabled or tmdb is None or not tmdb.is_configured or not clean_title:
        return None
    try:
        best = await tmdb.find_best_match(clean_title, year=year)
        if not best:
            return None
        path = best.get("poster_path") or best.get("backdrop_path")
        return poster_url(path) if path else None
    except Exception as exc:
        logger.debug("TMDB search banner fetch skipped (%s).", type(exc).__name__)
        return None


async def execute_search_screen(
    *,
    user_id: int,
    raw_query: str,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    t: Translator,
    tmdb: TMDBClient | None = None,
    is_admin: bool = False,
    quality_override: str = "all",
    page: int = 1,
    count_quota: bool = True,
) -> tuple[str, Any | None, str | None]:
    """Run auto-filter search returning (text, reply_markup, optional_tmdb_poster_url)."""
    flags = await repos.get_setting("runtime_flags", {}) or {}
    if flags.get("maintenance_mode") and not is_admin:
        return t("maintenance_notice"), None, None

    query = sanitize_query(raw_query, max_length=100)
    if len(query) < 2:
        return t("search_prompt"), None, None

    if count_quota:
        allowed, tier_info = await premium.check_search_allowed(user_id, is_admin=is_admin)
        if not allowed:
            return t("search_limit_reached", limit=tier_info["daily_limit"]), None, None

    q_token = _query_token(query)
    await cache.set_json(f"qtok:{q_token}", {"query": query}, ttl=3600)

    clean_title, parsed_quality, parsed_lang, parsed_year = parse_search_filters(query)
    effective_quality = quality_override if quality_override != "all" else parsed_quality

    cache_key = f"srch:{q_token}:{effective_quality or 'all'}:{parsed_lang or 'all'}:{parsed_year or 0}"
    cached = await cache.get_json(cache_key)

    suggestion: str | None = None
    if isinstance(cached, dict) and "items" in cached:
        items = list(cached["items"])
        suggestion = cached.get("suggestion")
    else:
        tokens = [re.escape(tok) for tok in clean_title.split() if len(tok) >= 2][:6]
        db_hits = await repos.search_files(
            tokens=tokens,
            quality=effective_quality,
            language=parsed_lang,
            year=parsed_year,
            limit=80,
        )
        ranked = rank_file_matches(clean_title, db_hits, min_score=38.0)
        items = [_serialize_file_hit(m.item) for m in ranked]

        if not items and flags.get("fuzzy_search_enabled", True):
            vocab = await repos.list_all_file_titles(limit=2500)
            suggestion = correct_spelling(clean_title, vocab)
            if suggestion:
                await cache.set_json(f"sugg:{q_token}", {"query": suggestion}, ttl=3600)

        await cache.set_json(
            cache_key,
            {"items": items, "suggestion": suggestion},
            ttl=settings.search_cache_ttl_seconds,
        )

    if count_quota:
        await repos.increment_user_search(user_id)
        await repos.record_search(user_id, query, len(items))

    per_page = int(flags.get("results_per_page", settings.results_per_page))
    paged = paginate_items(items, page=page, per_page=per_page)

    tmdb_banner_on = bool(flags.get("tmdb_banner_enabled", True))
    banner_poster: str | None = None

    if not paged.items:
        default_msg = format_movie_not_found_text(query)
        raw_default = (
            f"Sorry, I couldn't find {query} right now. "
            "It probably hasn't been uploaded yet. "
            "Please submit a request below and our admin will check it."
        )
        varied = await get_friendly_message("movie_not_found", raw_default, query=query)
        if varied and varied != raw_default:
            safe_varied = escape_html(varied)
            safe_q = escape_html(query)
            # Highlight movie title cleanly in HTML without breaking markup
            not_found_text = safe_varied.replace(safe_q, f"<b>{safe_q}</b>", 1) if safe_q else safe_varied
        else:
            not_found_text = default_msg

        lines = [not_found_text]
        if suggestion:
            lines.append(t("search_did_you_mean", suggestion=escape_html(suggestion)))
        kb = request_admin_keyboard(q_token, suggestion=suggestion)
        return "\n\n".join(lines), kb, None

    banner_poster = await _fetch_search_tmdb_poster(
        tmdb=tmdb,
        clean_title=clean_title,
        year=parsed_year,
        enabled=tmdb_banner_on,
    )

    header = t(
        "search_results_header",
        query=escape_html(query),
        count=paged.total_items,
        page=paged.page,
        total_pages=paged.total_pages,
    )
    filters_line: list[str] = []
    if effective_quality:
        filters_line.append(effective_quality)
    if parsed_lang:
        filters_line.append(parsed_lang.title())
    if parsed_year:
        filters_line.append(str(parsed_year))
    if filters_line:
        header += f"\nFilters: <code>{' · '.join(filters_line)}</code>"

    kb = search_results_keyboard(
        paged,
        query_token=q_token,
        t=t,
        quality_filter=quality_override,
        suggestion=suggestion,
    )
    return header[:1020] if banner_poster else header, kb, banner_poster


async def _execute_search(
    *,
    user_id: int,
    raw_query: str,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    t: Translator,
    tmdb: TMDBClient | None = None,
    is_admin: bool = False,
    quality_override: str = "all",
    page: int = 1,
    count_quota: bool = True,
) -> tuple[str, Any | None]:
    text, kb, _ = await execute_search_screen(
        user_id=user_id,
        raw_query=raw_query,
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        t=t,
        tmdb=tmdb,
        is_admin=is_admin,
        quality_override=quality_override,
        page=page,
        count_quota=count_quota,
    )
    return text, kb


def _serialize_file_hit(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "fingerprint": str(doc.get("fingerprint", "")),
        "title": str(doc.get("title") or doc.get("file_name") or "Movie"),
        "file_name": str(doc.get("file_name", "")),
        "quality": str(doc.get("quality") or "Unknown"),
        "year": doc.get("year"),
        "languages": list(doc.get("languages") or []),
        "file_size": int(doc.get("file_size") or 0),
    }


async def _send_search_output(
    event: CallbackQuery | Message,
    *,
    text: str,
    reply_markup: Any | None,
    poster: str | None,
) -> None:
    if poster:
        try:
            await render_screen(
                event,
                text=text[:1020],
                reply_markup=reply_markup,
                photo=poster,
                preserve_media=True,
            )
            return
        except Exception as exc:
            logger.warning("Search TMDB banner send failed (%s); falling back to text.", type(exc).__name__)
    await render_screen(
        event,
        text=text,
        reply_markup=reply_markup,
        photo=None,
        preserve_media=True,
    )


@router.callback_query(F.data == "menu:search")
async def cb_search_prompt(callback: CallbackQuery, t: Translator) -> None:
    await safe_edit_or_send(callback, t("search_prompt"), reply_markup=back_home_keyboard(t))
    await callback.answer()


@router.message(Command("search"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cmd_search(
    message: Message,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool = False,
) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer(t("search_prompt"), link_preview_options=_NO_PREVIEW)
        return
    text, kb, poster = await execute_search_screen(
        user_id=message.from_user.id,
        raw_query=parts[1],
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        tmdb=tmdb,
        t=t,
        is_admin=is_admin,
    )
    await _send_search_output(message, text=text, reply_markup=kb, poster=poster)


@router.callback_query(F.data.startswith("sq:"))
async def cb_search_paginate(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool = False,
) -> None:
    parts = parse_callback_data(callback.data, "sq")
    if not parts or len(parts) < 3:
        await callback.answer()
        return
    q_token, quality_filter, page_str = parts[0], parts[1], parts[2]
    stored = await cache.get_json(f"qtok:{q_token}")
    if not isinstance(stored, dict) or not stored.get("query"):
        await callback.answer("Search session expired. Please search again.", show_alert=True)
        return
    try:
        page = int(page_str)
    except ValueError:
        page = 1

    text, kb, poster = await execute_search_screen(
        user_id=callback.from_user.id,
        raw_query=str(stored["query"]),
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        tmdb=tmdb,
        t=t,
        is_admin=is_admin,
        quality_override=quality_filter,
        page=page,
        count_quota=False,
    )
    await _send_search_output(callback, text=text, reply_markup=kb, poster=poster)
    await callback.answer()


@router.callback_query(F.data.startswith("sugg:"))
async def cb_search_suggestion(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool = False,
) -> None:
    parts = parse_callback_data(callback.data, "sugg")
    if not parts:
        await callback.answer()
        return
    stored = await cache.get_json(f"sugg:{parts[0]}")
    if not isinstance(stored, dict) or not stored.get("query"):
        await callback.answer("Suggestion expired.", show_alert=True)
        return
    text, kb, poster = await execute_search_screen(
        user_id=callback.from_user.id,
        raw_query=str(stored["query"]),
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        tmdb=tmdb,
        t=t,
        is_admin=is_admin,
        count_quota=False,
    )
    await _send_search_output(callback, text=text, reply_markup=kb, poster=poster)
    await callback.answer()


@router.callback_query(F.data.startswith("reqadm:"))
async def cb_request_admin(
    callback: CallbackQuery,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    cache: CacheService,
    log_channel: LogChannelService,
    t: Translator,
) -> None:
    """Handle 📩 Request Admin click from a 0-result search screen."""
    parts = parse_callback_data(callback.data, "reqadm")
    if not parts:
        await callback.answer()
        return
    stored = await cache.get_json(f"qtok:{parts[0]}")
    if not isinstance(stored, dict) or not stored.get("query"):
        await callback.answer("Request session expired. Please search the movie name again.", show_alert=True)
        return

    query = str(stored["query"]).strip()
    user = callback.from_user
    full_name = " ".join(p for p in (getattr(user, "first_name", ""), getattr(user, "last_name", "")) if p).strip() or "User"
    username = str(getattr(user, "username", "") or "")

    res = await submit_movie_request(
        bot=bot,
        settings=settings,
        repos=repos,
        log_channel=log_channel,
        user_id=user.id,
        full_name=full_name,
        username=username,
        query=query,
    )

    if res["status"] == "duplicate":
        confirm_text = (
            f"ℹ️ You've already requested <b>{escape_html(query)}</b> recently. "
            "Our admin has it in the queue and will check it soon!"
        )
        await callback.answer("Already requested recently.")
    else:
        confirm_text = (
            f"✅ Your request for <b>{escape_html(query)}</b> has been sent to the admin! "
            "We'll try to upload it soon."
        )
        await callback.answer("Request submitted!")

    await render_screen(
        callback,
        text=confirm_text,
        reply_markup=back_home_keyboard(t),
        photo=None,
        preserve_media=True,
    )


@router.callback_query(F.data.startswith("file:"))
async def cb_send_file(
    callback: CallbackQuery,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    parts = parse_callback_data(callback.data, "file")
    if not parts:
        await callback.answer()
        return
    fp_prefix = parts[0]
    doc = await repos.get_file_by_fingerprint(fp_prefix)
    if not doc:
        # Fallback match if callback carried truncated prefix
        doc = await repos.db["files"].find_one({"fingerprint": {"$regex": f"^{re.escape(fp_prefix)}"}})
    if not doc:
        await callback.answer(t("file_not_found"), show_alert=True)
        return

    await callback.answer("Sending authorized file...")
    await deliver_indexed_file(
        bot,
        chat_id=callback.from_user.id,
        doc=doc,
        settings=settings,
        repos=repos,
        t=t,
        fallback_message=callback.message,
    )


@router.message(F.text & ~F.text.startswith("/"))
async def handle_plain_text_search(
    message: Message,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool = False,
) -> None:
    if message.chat.type == "channel":
        return
    query = (message.text or "").strip()
    if len(query) < 2:
        return
    text, kb, poster = await execute_search_screen(
        user_id=message.from_user.id,
        raw_query=query,
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        tmdb=tmdb,
        t=t,
        is_admin=is_admin,
    )
    await _send_search_output(message, text=text, reply_markup=kb, poster=poster)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
