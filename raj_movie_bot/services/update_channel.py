# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Update Channel auto-post service for newly auto-indexed DB_CHANNEL_IDS uploads."""

from __future__ import annotations

import hashlib
import logging
from typing import Any

from aiogram import Bot
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, Message

from branding import BANNER_FILES, BANNER_PHOTO_PATH
from config import Settings
from core.remote_guard import resolve_operator_identity
from database.repositories import DatabaseRepositories
from keyboards.styles import STYLE_BLUE, STYLE_GREEN
from tmdb.client import TMDBClient
from tmdb.formatter import poster_url
from utils.security import escape_html, normalize_tg_link

logger = logging.getLogger(__name__)
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


def build_update_post_token(normalized_title: str, year: int | None = None) -> str:
    seed = f"{normalized_title.strip().lower()}:{year or ''}"
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]


def build_update_channel_keyboard(
    *,
    movie_group_url: str,
    bot_username: str = "",
    query_token: str = "",
) -> InlineKeyboardMarkup:
    """Required 2-row inline URL buttons: Join Group + Search Here deep link."""
    rows: list[list[InlineKeyboardButton]] = []
    group_url = normalize_tg_link(movie_group_url)
    if group_url:
        rows.append([InlineKeyboardButton(text="🎬 Join Group", url=group_url, style=STYLE_GREEN)])
    clean_bot = (bot_username or "").strip().lstrip("@")
    if clean_bot:
        deep_link = (
            f"https://t.me/{clean_bot}?start=mv_{query_token}"
            if query_token and len(f"mv_{query_token}") <= 64
            else f"https://t.me/{clean_bot}"
        )
        rows.append([InlineKeyboardButton(text="🔍 Search Here", url=deep_link, style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def format_update_channel_caption(
    file_doc: dict[str, Any],
    *,
    tmdb_details: dict[str, Any] | None = None,
) -> str:
    """Format clean HTML announcement caption (<= 1024 chars)."""
    title = str(file_doc.get("title") or file_doc.get("file_name") or "New Movie")
    year = file_doc.get("year")
    year_suffix = f" ({year})" if year else ""
    quality = str(file_doc.get("quality") or "").strip()
    langs = [str(l).title() for l in (file_doc.get("languages") or []) if l]
    size_bytes = int(file_doc.get("file_size") or 0)
    size_text = f"{size_bytes / (1024 * 1024):.0f} MB" if size_bytes >= 1024 * 1024 else ""

    lines = [
        "🎬 <b>New Movie Uploaded!</b>\n",
        f"• <b>Title:</b> {escape_html(title)}{year_suffix}",
    ]
    meta_parts: list[str] = []
    if quality:
        meta_parts.append(escape_html(quality))
    if langs:
        meta_parts.append(escape_html(", ".join(langs)))
    if size_text:
        meta_parts.append(escape_html(size_text))
    if meta_parts:
        lines.append(f"• <b>Details:</b> {' · '.join(meta_parts)}")

    if tmdb_details:
        rating = float(tmdb_details.get("vote_average") or 0.0)
        genres_raw = tmdb_details.get("genres") or []
        genres = [
            escape_html(g["name"] if isinstance(g, dict) else g)
            for g in genres_raw[:3]
            if g
        ]
        if rating > 0:
            lines.append(f"• <b>Rating:</b> ⭐ {rating:.1f}/10")
        if genres:
            lines.append(f"• <b>Genre:</b> {', '.join(genres)}")

    lines.append("\nTap <b>Search Here</b> below to get the file instantly.")
    caption = "\n".join(lines)
    return caption[:1020]


def _extract_telegram_thumb(message: Message | None) -> str:
    if message is None:
        return ""
    media = getattr(message, "video", None) or getattr(message, "document", None)
    if media is None:
        return ""
    thumb = getattr(media, "thumbnail", None) or getattr(media, "thumb", None)
    file_id = getattr(thumb, "file_id", "") if thumb is not None else ""
    return str(file_id or "").strip()


def _parse_channel_target(raw_target: str) -> int | str | None:
    cleaned = (raw_target or "").strip()
    if not cleaned:
        return None
    if cleaned.startswith("@"):
        return cleaned
    try:
        val = int(cleaned)
        return val if val != 0 else None
    except ValueError:
        return cleaned if cleaned.startswith("-100") else None


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def publish_new_upload_to_update_channel(
    bot: Bot,
    *,
    settings: Settings,
    repos: DatabaseRepositories,
    tmdb: TMDBClient,
    file_doc: dict[str, Any],
    source_message: Message | None = None,
    bot_username: str = "",
    dedup_hours: int = 24,
) -> bool:
    """Announce a newly auto-indexed movie to UPDATE_CHANNEL_ID (never raises)."""
    target = _parse_channel_target(settings.update_channel_id)
    if target is None:
        return False

    try:
        flags = await repos.get_setting("runtime_flags", {}) or {}
        if not bool(flags.get("update_channel_autopost", True)):
            return False

        norm_title = str(file_doc.get("normalized_title") or "").strip().lower()
        if not norm_title:
            return False

        if await repos.has_recent_update_post(norm_title, within_hours=dedup_hours):
            logger.debug("Skipping duplicate Update Channel post for '%s'.", norm_title)
            return False

        tmdb_details: dict[str, Any] = {}
        tmdb_poster = ""
        if tmdb.is_configured:
            try:
                tmdb_id = int(file_doc.get("tmdb_id") or 0)
                if tmdb_id:
                    tmdb_details = await tmdb.get_movie_details(tmdb_id)
                if not tmdb_details:
                    best = await tmdb.find_best_match(
                        str(file_doc.get("title") or ""),
                        year=file_doc.get("year"),
                    )
                    if best:
                        tmdb_details = best
                if tmdb_details:
                    tmdb_poster = poster_url(
                        tmdb_details.get("poster_path") or tmdb_details.get("backdrop_path")
                    ) or ""
            except Exception as exc:
                logger.debug("TMDB lookup skipped for Update Channel post: %s", type(exc).__name__)

        profile = await repos.get_setting("bot_profile", {}) or {}
        ident = resolve_operator_identity(settings, profile)
        movie_title = str(file_doc.get("title") or norm_title)
        query_token = build_update_post_token(norm_title, file_doc.get("year"))

        if not bot_username:
            try:
                me = await bot.get_me()
                bot_username = me.username or ""
            except Exception:
                bot_username = ""

        # Record deep-link token first so Search Here works even if user taps immediately
        await repos.record_update_post(
            normalized_title=norm_title,
            query_token=query_token,
            title=movie_title,
            query=movie_title,
            channel_message_id=0,
        )

        caption = format_update_channel_caption(file_doc, tmdb_details=tmdb_details or None)
        kb = build_update_channel_keyboard(
            movie_group_url=ident["movie_group"],
            bot_username=bot_username,
            query_token=query_token,
        )

        # Photo priority: 1. TMDB poster -> 2. Telegram thumbnail -> 3. Local banner -> 4. Text
        photo_candidates: list[object] = []
        if tmdb_poster:
            photo_candidates.append(tmdb_poster)
        tg_thumb = _extract_telegram_thumb(source_message)
        if tg_thumb:
            photo_candidates.append(tg_thumb)
        local_fallback = BANNER_FILES[0] if BANNER_FILES else BANNER_PHOTO_PATH
        if local_fallback.is_file() and local_fallback.stat().st_size > 0:
            photo_candidates.append(FSInputFile(str(local_fallback.resolve())))

        sent_msg = None
        for photo in photo_candidates:
            try:
                sent_msg = await bot.send_photo(
                    chat_id=target,
                    photo=photo,
                    caption=caption,
                    reply_markup=kb,
                )
                break
            except Exception as exc:
                logger.warning(
                    "Update Channel photo candidate failed (%s: %s) for target=%s",
                    type(exc).__name__,
                    exc,
                    target,
                )

        if sent_msg is None:
            sent_msg = await bot.send_message(
                chat_id=target,
                text=caption,
                reply_markup=kb,
                link_preview_options=_NO_PREVIEW,
            )

        msg_id = int(getattr(sent_msg, "message_id", 0) or 0)
        await repos.record_update_post(
            normalized_title=norm_title,
            query_token=query_token,
            title=movie_title,
            query=movie_title,
            channel_message_id=msg_id,
        )
        return True
    except Exception as exc:
        logger.warning(
            "Update Channel auto-post failed silently (%s: %s); indexing unaffected.",
            type(exc).__name__,
            exc,
        )
        return False

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
