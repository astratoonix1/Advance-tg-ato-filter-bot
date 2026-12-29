# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Auto-filter search engine handler with fuzzy suggestions, filters, and pagination."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Callable

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from config import Settings
from core.remote_guard import resolve_operator_identity
from database.repositories import DatabaseRepositories
from indexing.matcher import correct_spelling, rank_file_matches
from indexing.parser import parse_search_filters
from keyboards.user_kb import back_home_keyboard, file_delivery_keyboard, search_results_keyboard
from services.cache import CacheService
from services.premium import PremiumService
from utils.pagination import paginate_items, parse_callback_data
from utils.security import escape_html, sanitize_query
from utils.telegram_ui import safe_edit_or_send

router = Router(name="user_search")
Translator = Callable[..., str]


def _query_token(raw_query: str) -> str:
    return hashlib.sha1(raw_query.lower().encode("utf-8")).hexdigest()[:10]


async def _execute_search(
    *,
    user_id: int,
    raw_query: str,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    t: Translator,
    is_admin: bool = False,
    quality_override: str = "all",
    page: int = 1,
    count_quota: bool = True,
) -> tuple[str, Any | None]:
    flags = await repos.get_setting("runtime_flags", {}) or {}
    if flags.get("maintenance_mode") and not is_admin:
        return t("maintenance_notice"), None

    query = sanitize_query(raw_query, max_length=100)
    if len(query) < 2:
        return t("search_prompt"), None

    if count_quota:
        allowed, tier_info = await premium.check_search_allowed(user_id, is_admin=is_admin)
        if not allowed:
            return t("search_limit_reached", limit=tier_info["daily_limit"]), None

    q_token = _query_token(query)
    await cache.set_json(f"qtok:{q_token}", {"query": query}, ttl=1800)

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
                await cache.set_json(f"sugg:{q_token}", {"query": suggestion}, ttl=1800)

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

    if not paged.items:
        lines = [t("search_no_results", query=escape_html(query))]
        if suggestion:
            lines.append(t("search_did_you_mean", suggestion=escape_html(suggestion)))
        kb = search_results_keyboard(
            paged,
            query_token=q_token,
            t=t,
            quality_filter=quality_override,
            suggestion=suggestion,
        )
        return "\n".join(lines), kb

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
    return header, kb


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
    t: Translator,
    is_admin: bool = False,
) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer(t("search_prompt"))
        return
    text, kb = await _execute_search(
        user_id=message.from_user.id,
        raw_query=parts[1],
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        t=t,
        is_admin=is_admin,
    )
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("sq:"))
async def cb_search_paginate(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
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

    text, kb = await _execute_search(
        user_id=callback.from_user.id,
        raw_query=str(stored["query"]),
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        t=t,
        is_admin=is_admin,
        quality_override=quality_filter,
        page=page,
        count_quota=False,
    )
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("sugg:"))
async def cb_search_suggestion(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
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
    text, kb = await _execute_search(
        user_id=callback.from_user.id,
        raw_query=str(stored["query"]),
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        t=t,
        is_admin=is_admin,
        count_quota=False,
    )
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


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

    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)
    delivery_kb = file_delivery_keyboard(
        movie_group=ident["movie_group"],
        update_channel=ident["update_channel"],
    )

    year_val = doc.get("year")
    year_suffix = f" ({year_val})" if year_val else ""
    langs_list = doc.get("languages") or []
    lang_text = ", ".join(str(lang).title() for lang in langs_list)
    lang_suffix = f" · Languages: {escape_html(lang_text)}" if lang_text else ""
    caption = (
        f"<b>{escape_html(doc.get('title', 'Movie'))}</b>{year_suffix}\n"
        f"Quality: <b>{escape_html(doc.get('quality', 'Unknown'))}</b>{lang_suffix}\n"
        f"File: <code>{escape_html(doc.get('file_name', ''))}</code>"
    )
    await callback.answer("Sending authorized file...")
    try:
        await bot.copy_message(
            chat_id=callback.from_user.id,
            from_chat_id=int(doc["channel_id"]),
            message_id=int(doc["message_id"]),
            caption=caption,
            reply_markup=delivery_kb,
        )
        await repos.increment_file_access(str(doc["fingerprint"]))
    except TelegramAPIError:
        # Fallback using stored file_id if original channel copy fails
        try:
            if doc.get("media_type") == "video":
                await bot.send_video(
                    callback.from_user.id,
                    str(doc["file_id"]),
                    caption=caption,
                    reply_markup=delivery_kb,
                )
            else:
                await bot.send_document(
                    callback.from_user.id,
                    str(doc["file_id"]),
                    caption=caption,
                    reply_markup=delivery_kb,
                )
            await repos.increment_file_access(str(doc["fingerprint"]))
        except TelegramAPIError:
            if callback.message:
                await callback.message.answer(t("file_not_found"))


@router.message(F.text & ~F.text.startswith("/"))
async def handle_plain_text_search(
    message: Message,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    t: Translator,
    is_admin: bool = False,
) -> None:
    if message.chat.type == "channel":
        return
    query = (message.text or "").strip()
    if len(query) < 2:
        return
    text, kb = await _execute_search(
        user_id=message.from_user.id,
        raw_query=query,
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        t=t,
        is_admin=is_admin,
    )
    await message.answer(text, reply_markup=kb)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
