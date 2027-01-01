# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Update Channel grouped auto-post service (1 post per movie+year, edits on new qualities)."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from typing import Any

from aiogram import Bot
from aiogram import exceptions as _aiogram_exceptions
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, Message


class _FallbackBadRequest(Exception):
    pass


class _FallbackForbiddenError(Exception):
    pass


class _FallbackRetryAfter(Exception):
    pass


TelegramBadRequest = getattr(_aiogram_exceptions, "TelegramBadRequest", _FallbackBadRequest)
TelegramForbiddenError = getattr(_aiogram_exceptions, "TelegramForbiddenError", _FallbackForbiddenError)
TelegramRetryAfter = getattr(_aiogram_exceptions, "TelegramRetryAfter", _FallbackRetryAfter)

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

_QUALITY_ORDER: dict[str, int] = {
    "240p": 1,
    "360p": 2,
    "480p": 3,
    "540p": 4,
    "576p": 5,
    "720p": 6,
    "1080p": 7,
    "1440p": 8,
    "2k": 8,
    "2160p": 9,
    "4k": 10,
    "hd": 5,
    "fhd": 7,
    "uhd": 9,
}


def build_update_post_token(normalized_title: str, year: int | None = None) -> str:
    seed = f"{normalized_title.strip().lower()}:{year or ''}"
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]


def build_movie_key(normalized_title: str, year: int | None = None) -> str:
    """Build stable Telegram-safe movie_key (<= 58 chars so 'movie_' + key <= 64)."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (normalized_title or "").strip().lower())
    slug = re.sub(r"\s+", "_", cleaned).strip("_") or "movie"
    year_int = 0
    if year is not None:
        try:
            year_int = int(year)
        except (TypeError, ValueError):
            year_int = 0
    suffix = f"_{year_int}" if year_int >= 1900 else ""
    max_slug = 58 - len(suffix)
    if len(slug) > max_slug:
        digest = hashlib.sha1(f"{slug}{suffix}".encode("utf-8")).hexdigest()[:6]
        slug = slug[: max(1, max_slug - 7)].rstrip("_") + f"_{digest}"
    return f"{slug}{suffix}"[:58]


def _normalize_quality_label(raw: str) -> str:
    txt = str(raw or "").strip()
    if not txt:
        return ""
    low = txt.lower()
    if low in ("unknown", "n/a", "none"):
        return ""
    if low in ("4k", "2k", "hd", "fhd", "uhd"):
        return low.upper()
    return txt


def _merge_qualities(existing: list[str], incoming: list[str]) -> list[str]:
    seen: dict[str, str] = {}
    for item in list(existing or []) + list(incoming or []):
        label = _normalize_quality_label(item)
        if not label:
            continue
        key = label.lower()
        if key not in seen:
            seen[key] = label
    return sorted(seen.values(), key=lambda q: (_QUALITY_ORDER.get(q.lower(), 50), q.lower()))


def _merge_languages(existing: list[str], incoming: list[str]) -> list[str]:
    seen: dict[str, str] = {}
    for item in list(existing or []) + list(incoming or []):
        label = str(item or "").strip()
        if not label:
            continue
        key = label.lower()
        if key not in seen:
            seen[key] = label.title()
    return list(seen.values())


def _is_message_not_found_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        needle in msg
        for needle in (
            "message to edit not found",
            "message_id_invalid",
            "message not found",
            "chat not found",
            "message can't be edited",
        )
    )


def _is_not_modified_error(exc: Exception) -> bool:
    return "message is not modified" in str(exc).lower()


def build_update_channel_keyboard(
    *,
    movie_group_url: str,
    bot_username: str = "",
    query_token: str = "",
    action_label: str = "🔍 Search Here",
    file_fingerprint: str = "",
    movie_key: str = "",
) -> InlineKeyboardMarkup:
    """2-row inline URL buttons: Join Group + deep-link action button to the bot."""
    rows: list[list[InlineKeyboardButton]] = []
    group_url = normalize_tg_link(movie_group_url)
    if group_url:
        rows.append([InlineKeyboardButton(text="🎬 Join Group", url=group_url, style=STYLE_GREEN)])
    clean_bot = (bot_username or "").strip().lstrip("@")
    if clean_bot:
        clean_mk = (movie_key or "").strip().lower()
        clean_fp = (file_fingerprint or "").strip()
        if clean_mk and len(f"movie_{clean_mk}") <= 64:
            deep_link = f"https://t.me/{clean_bot}?start=movie_{clean_mk}"
        elif clean_fp and len(f"file_{clean_fp[:32]}") <= 64:
            deep_link = f"https://t.me/{clean_bot}?start=file_{clean_fp[:32]}"
        elif query_token and len(f"mv_{query_token}") <= 64:
            deep_link = f"https://t.me/{clean_bot}?start=mv_{query_token}"
        else:
            deep_link = f"https://t.me/{clean_bot}"
        rows.append([InlineKeyboardButton(text=action_label, url=deep_link, style=STYLE_BLUE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def format_update_channel_caption(
    file_doc: dict[str, Any],
    *,
    tmdb_details: dict[str, Any] | None = None,
    qualities: list[str] | None = None,
    languages: list[str] | None = None,
    rating: float | None = None,
    genres: list[str] | None = None,
) -> str:
    """Format clean HTML grouped movie announcement caption (<= 1024 chars)."""
    title = str(file_doc.get("title") or file_doc.get("file_name") or "New Movie").strip()
    if len(title) > 180:
        title = title[:177] + "..."
    year = file_doc.get("year")
    year_suffix = f" ({year})" if year else ""

    if qualities is not None:
        merged_qualities = _merge_qualities([], qualities)
    else:
        raw_q = str(file_doc.get("quality") or "").strip()
        merged_qualities = _merge_qualities([], [raw_q]) if raw_q else []

    if languages is not None:
        merged_langs = _merge_languages([], languages)
    else:
        merged_langs = _merge_languages([], [str(l) for l in (file_doc.get("languages") or [])])

    size_bytes = int(file_doc.get("file_size") or 0)
    size_text = ""
    if len(merged_qualities) <= 1:
        if size_bytes >= 1024 * 1024 * 1024:
            size_text = f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"
        elif size_bytes >= 1024 * 1024:
            size_text = f"{size_bytes / (1024 * 1024):.0f} MB"

    lines = [
        "<b>🎬 𝗡𝗘𝗪 𝗥𝗘𝗟𝗘𝗔𝗦𝗘 𝗨𝗣𝗟𝗢𝗔𝗗𝗘𝗗</b>\n━━━━━━━━━━━━━━━━\n",
        f"▸ <b>Title:</b> {escape_html(title)}{year_suffix}",
    ]

    rating_val = 0.0
    if rating is not None:
        try:
            rating_val = float(rating or 0.0)
        except (TypeError, ValueError):
            rating_val = 0.0
    genres_list: list[str] = [escape_html(g) for g in (genres or [])[:3] if g]

    if tmdb_details:
        if rating_val <= 0:
            try:
                rating_val = float(tmdb_details.get("vote_average") or 0.0)
            except (TypeError, ValueError):
                rating_val = 0.0
        if not genres_list:
            genres_raw = tmdb_details.get("genres") or []
            genres_list = [
                escape_html(g["name"] if isinstance(g, dict) else g)
                for g in genres_raw[:3]
                if g
            ]

    if rating_val > 0:
        lines.append(f"▸ ⭐ <b>Rating:</b> {rating_val:.1f}/10")
    if merged_langs:
        lines.append(f"▸ 🔊 <b>Languages:</b> {escape_html(', '.join(merged_langs))}")
    if merged_qualities:
        qual_line = " | ".join(escape_html(q) for q in merged_qualities)
        if size_text:
            lines.append(f"▸ 🎞 <b>Quality:</b> {qual_line} · {escape_html(size_text)}")
        else:
            lines.append(f"▸ 🎞 <b>Quality:</b> {qual_line}")
    elif size_text:
        lines.append(f"▸ 🎞 <b>Size:</b> {escape_html(size_text)}")
    if genres_list:
        lines.append(f"▸ <b>Genre:</b> {', '.join(genres_list)}")

    lines.append("\nTap <b>Get File</b> below to view all qualities.")
    caption = "\n".join(lines)
    return caption[:1020]


def _extract_telegram_thumb(message: Message | None) -> str:
    if message is None:
        return ""
    media = getattr(message, "video", None) or getattr(message, "document", None)
    if media is None:
        return ""
    thumb = getattr(media, "thumbnail", None) or getattr(message, "thumb", None)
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


async def _persist_update_post(
    repos: DatabaseRepositories,
    *,
    movie_key: str,
    channel_id: int | str,
    message_id: int,
    title: str,
    norm_title: str,
    query: str,
    query_token: str,
    available_qualities: list[str],
    available_languages: list[str],
    year: int | None,
    is_photo: bool,
    rating: float,
    genres: list[str],
) -> None:
    upsert_fn = getattr(repos, "upsert_update_channel_post", None)
    if callable(upsert_fn):
        await upsert_fn(
            movie_key=movie_key,
            channel_id=channel_id,
            message_id=message_id,
            title=title,
            normalized_title=norm_title,
            query=query,
            query_token=query_token,
            available_qualities=available_qualities,
            available_languages=available_languages,
            year=year,
            is_photo=is_photo,
            rating=rating,
            genres=genres,
        )
        return
    await repos.record_update_post(
        normalized_title=norm_title,
        query_token=query_token,
        title=title,
        query=query,
        channel_message_id=message_id,
    )


async def _edit_existing_post(
    bot: Bot,
    *,
    target: int | str,
    message_id: int,
    caption: str,
    reply_markup: InlineKeyboardMarkup,
    is_photo: bool,
) -> str:
    """Edit existing post in place. Returns 'ok', 'missing', or 'failed'."""
    async def _try_edit(photo_mode: bool) -> Any:
        if photo_mode:
            return await bot.edit_message_caption(
                chat_id=target,
                message_id=message_id,
                caption=caption,
                reply_markup=reply_markup,
            )
        return await bot.edit_message_text(
            chat_id=target,
            message_id=message_id,
            text=caption,
            reply_markup=reply_markup,
            link_preview_options=_NO_PREVIEW,
        )

    modes = [True, False] if is_photo else [False, True]
    for mode in modes:
        try:
            await _try_edit(mode)
            return "ok"
        except TelegramRetryAfter as exc:
            wait_s = min(max(0.0, float(getattr(exc, "retry_after", 1) or 1)) + 0.5, 30.0)
            logger.warning("Update Channel edit hit FloodWait (%.1fs); retrying once.", wait_s)
            await asyncio.sleep(wait_s)
            try:
                await _try_edit(mode)
                return "ok"
            except Exception as retry_exc:
                if _is_not_modified_error(retry_exc):
                    return "ok"
                if _is_message_not_found_error(retry_exc):
                    return "missing"
                logger.warning("Update Channel edit retry failed (%s: %s)", type(retry_exc).__name__, retry_exc)
        except TelegramForbiddenError as exc:
            logger.warning("Bot lacks permission to edit UPDATE_CHANNEL_ID=%s (%s).", target, exc)
            return "forbidden"
        except Exception as exc:
            if _is_not_modified_error(exc):
                return "ok"
            if _is_message_not_found_error(exc):
                return "missing"
            logger.debug("Update Channel edit mode=%s failed (%s: %s); trying fallback.", mode, type(exc).__name__, exc)
    return "failed"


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
    """Create or edit 1 grouped post per movie+year in UPDATE_CHANNEL_ID (never raises)."""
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

        year = file_doc.get("year")
        movie_title = str(file_doc.get("title") or norm_title)
        query_token = build_update_post_token(norm_title, year)
        movie_key = build_movie_key(norm_title, year)

        incoming_qual = [str(file_doc.get("quality") or "").strip()]
        incoming_langs = [str(l) for l in (file_doc.get("languages") or []) if l]

        get_grouped_fn = getattr(repos, "get_update_post_by_movie_key", None)
        existing_post: dict[str, Any] | None = None
        if callable(get_grouped_fn):
            existing_post = await get_grouped_fn(movie_key)
        else:
            # Backwards-compat path for legacy stub repositories lacking grouped lookup
            if await repos.has_recent_update_post(norm_title, within_hours=dedup_hours):
                logger.debug("Skipping duplicate Update Channel post for '%s'.", norm_title)
                return False

        if not bot_username:
            try:
                me = await bot.get_me()
                bot_username = me.username or ""
            except Exception:
                bot_username = ""

        profile = await repos.get_setting("bot_profile", {}) or {}
        ident = resolve_operator_identity(settings, profile)

        kb = build_update_channel_keyboard(
            movie_group_url=ident["movie_group"],
            bot_username=bot_username,
            query_token=query_token,
            action_label="🎬 Get File",
            movie_key=movie_key,
        )

        # ---- EDIT EXISTING GROUPED POST ----
        if isinstance(existing_post, dict) and int(existing_post.get("message_id") or existing_post.get("channel_message_id") or 0) > 0:
            existing_quals = list(existing_post.get("available_qualities") or [])
            existing_langs = list(existing_post.get("available_languages") or [])
            merged_quals = _merge_qualities(existing_quals, incoming_qual)
            merged_langs = _merge_languages(existing_langs, incoming_langs)

            prev_q_set = {q.lower() for q in existing_quals if q}
            prev_l_set = {l.lower() for l in existing_langs if l}
            new_q_set = {q.lower() for q in merged_quals if q}
            new_l_set = {l.lower() for l in merged_langs if l}
            if new_q_set == prev_q_set and new_l_set == prev_l_set:
                logger.debug("No new quality/language for grouped post '%s'; skipping edit.", movie_key)
                return False

            saved_rating = float(existing_post.get("rating") or 0.0)
            saved_genres = list(existing_post.get("genres") or [])
            edit_caption = format_update_channel_caption(
                file_doc,
                qualities=merged_quals,
                languages=merged_langs,
                rating=saved_rating if saved_rating > 0 else None,
                genres=saved_genres or None,
            )
            existing_msg_id = int(existing_post.get("message_id") or existing_post.get("channel_message_id") or 0)
            existing_target = existing_post.get("channel_id") or target
            edit_status = await _edit_existing_post(
                bot,
                target=existing_target,
                message_id=existing_msg_id,
                caption=edit_caption,
                reply_markup=kb,
                is_photo=bool(existing_post.get("is_photo", True)),
            )
            if edit_status == "ok":
                await _persist_update_post(
                    repos,
                    movie_key=movie_key,
                    channel_id=existing_target,
                    message_id=existing_msg_id,
                    title=str(existing_post.get("title") or movie_title),
                    norm_title=norm_title,
                    query=str(existing_post.get("query") or movie_title),
                    query_token=str(existing_post.get("query_token") or query_token),
                    available_qualities=merged_quals,
                    available_languages=merged_langs,
                    year=year,
                    is_photo=bool(existing_post.get("is_photo", True)),
                    rating=saved_rating,
                    genres=saved_genres,
                )
                return True
            if edit_status == "forbidden":
                return False
            if edit_status == "failed":
                return False
            # edit_status == "missing": deleted in channel -> fall through to post a fresh grouped message
            logger.info("Update Channel post msg_id=%s missing for '%s'; posting fresh grouped post.", existing_msg_id, movie_key)
            final_quals = merged_quals
            final_langs = merged_langs
        else:
            final_quals = _merge_qualities([], incoming_qual)
            final_langs = _merge_languages([], incoming_langs)

        # ---- CREATE NEW GROUPED POST ----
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
                        year=year,
                    )
                    if best:
                        tmdb_details = best
                if tmdb_details:
                    tmdb_poster = poster_url(
                        tmdb_details.get("poster_path") or tmdb_details.get("backdrop_path")
                    ) or ""
            except Exception as exc:
                logger.debug("TMDB lookup skipped for Update Channel post: %s", type(exc).__name__)

        rating_val = 0.0
        genres_list: list[str] = []
        if tmdb_details:
            try:
                rating_val = float(tmdb_details.get("vote_average") or 0.0)
            except (TypeError, ValueError):
                rating_val = 0.0
            genres_list = [
                str(g["name"] if isinstance(g, dict) else g)
                for g in (tmdb_details.get("genres") or [])[:3]
                if g
            ]

        caption = format_update_channel_caption(
            file_doc,
            tmdb_details=tmdb_details or None,
            qualities=final_quals,
            languages=final_langs,
            rating=rating_val if rating_val > 0 else None,
            genres=genres_list or None,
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
        sent_is_photo = False
        for photo in photo_candidates:
            try:
                sent_msg = await bot.send_photo(
                    chat_id=target,
                    photo=photo,
                    caption=caption,
                    reply_markup=kb,
                )
                sent_is_photo = True
                break
            except TelegramRetryAfter as exc:
                wait_s = min(max(0.0, float(getattr(exc, "retry_after", 1) or 1)) + 0.5, 30.0)
                logger.warning("Update Channel photo hit FloodWait (%.1fs); retrying once.", wait_s)
                await asyncio.sleep(wait_s)
                try:
                    sent_msg = await bot.send_photo(
                        chat_id=target,
                        photo=photo,
                        caption=caption,
                        reply_markup=kb,
                    )
                    sent_is_photo = True
                    break
                except Exception as retry_exc:
                    logger.warning(
                        "Update Channel photo retry failed (%s: %s) for target=%s",
                        type(retry_exc).__name__,
                        retry_exc,
                        target,
                    )
            except TelegramForbiddenError as exc:
                logger.warning(
                    "Bot lacks permission to post in UPDATE_CHANNEL_ID=%s (%s); skipping auto-post.",
                    target,
                    exc,
                )
                return False
            except Exception as exc:
                logger.warning(
                    "Update Channel photo candidate failed (%s: %s) for target=%s",
                    type(exc).__name__,
                    exc,
                    target,
                )

        if sent_msg is None:
            try:
                sent_msg = await bot.send_message(
                    chat_id=target,
                    text=caption,
                    reply_markup=kb,
                    link_preview_options=_NO_PREVIEW,
                )
                sent_is_photo = False
            except TelegramRetryAfter as exc:
                wait_s = min(max(0.0, float(getattr(exc, "retry_after", 1) or 1)) + 0.5, 30.0)
                logger.warning("Update Channel text hit FloodWait (%.1fs); retrying once.", wait_s)
                await asyncio.sleep(wait_s)
                sent_msg = await bot.send_message(
                    chat_id=target,
                    text=caption,
                    reply_markup=kb,
                    link_preview_options=_NO_PREVIEW,
                )
                sent_is_photo = False

        msg_id = int(getattr(sent_msg, "message_id", 0) or 0)
        await _persist_update_post(
            repos,
            movie_key=movie_key,
            channel_id=target,
            message_id=msg_id,
            title=movie_title,
            norm_title=norm_title,
            query=movie_title,
            query_token=query_token,
            available_qualities=final_quals,
            available_languages=final_langs,
            year=year,
            is_photo=sent_is_photo,
            rating=rating_val,
            genres=genres_list,
        )
        return True
    except (TelegramForbiddenError, TelegramBadRequest) as exc:
        logger.warning(
            "Update Channel auto-post skipped (%s: %s) for target=%s; indexing unaffected.",
            type(exc).__name__,
            exc,
            target,
        )
        return False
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
