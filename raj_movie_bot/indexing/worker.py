# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Authorized channel indexing with retry backoff, 10s live progress card, and log summaries."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Awaitable, Callable, TypeVar

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramRetryAfter,
)
from aiogram.types import InlineKeyboardMarkup, Message

from database.repositories import DatabaseRepositories
from indexing.dedup import build_file_fingerprint
from indexing.parser import parse_media_metadata
from keyboards.admin_kb import indexing_cancel_keyboard
from tmdb.client import TMDBClient
from utils.log_channel import LogChannelService
from utils.time_utils import utc_now

logger = logging.getLogger(__name__)
T = TypeVar("T")

PROGRESS_REFRESH_SECONDS = 10.0
NETWORK_BACKOFF_SECONDS = (1.0, 2.0, 4.0, 8.0)


def _format_duration(seconds: float) -> str:
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _build_progress_bar(pct: float, width: int = 12) -> str:
    clamped = max(0.0, min(100.0, pct))
    filled = int(round((clamped / 100.0) * width))
    return "█" * filled + "░" * (width - filled)


def format_indexing_progress(
    *,
    job_id: str,
    channel_id: int,
    status: str,
    current_msg_id: int,
    end_msg_id: int,
    processed: int,
    total_messages: int,
    saved: int,
    duplicates: int,
    non_media: int,
    failed: int,
    elapsed_seconds: float,
    clone_mode: bool = False,
) -> str:
    """Format the live 10-second progress card with percentages, counts, speed, and ETA."""
    safe_total = max(1, total_messages)
    completed_pct = min(100.0, (processed / safe_total) * 100.0)
    remaining_pct = max(0.0, 100.0 - completed_pct)
    remaining = max(0, total_messages - processed)
    speed = processed / elapsed_seconds if elapsed_seconds > 0 else 0.0
    eta = remaining / speed if speed > 0 else 0.0
    bar = _build_progress_bar(completed_pct)

    header_map = (
        {
            "running": "⏳ <b>Clone &amp; Index in Progress</b>",
            "completed": "✅ <b>Clone &amp; Index Completed</b>",
            "stopped": "🛑 <b>Clone &amp; Index Cancelled</b>",
            "failed": "❌ <b>Clone &amp; Index Failed</b>",
        }
        if clone_mode
        else {
            "running": "⏳ <b>Channel Indexing in Progress</b>",
            "completed": "✅ <b>Channel Indexing Completed</b>",
            "stopped": "🛑 <b>Channel Indexing Cancelled</b>",
            "failed": "❌ <b>Channel Indexing Failed</b>",
        }
    )
    header = header_map.get(status, "🗂 <b>Channel Indexing</b>")
    saved_label = "Cloned &amp; Saved" if clone_mode else "Saved"
    dup_label = "Skipped (Duplicates)" if clone_mode else "Duplicates"

    return (
        f"{header}\n"
        f"Job: <code>{job_id}</code> · Channel: <code>{channel_id}</code>\n\n"
        f"<code>[{bar}]</code> <b>{completed_pct:.1f}%</b> done · <b>{remaining_pct:.1f}%</b> left\n\n"
        f"• Processed: <b>{processed:,}</b> / <b>{total_messages:,}</b>\n"
        f"• Remaining: <b>{remaining:,}</b>\n"
        f"• Current / End Msg ID: <code>{current_msg_id}</code> / <code>{end_msg_id}</code>\n\n"
        f"• {saved_label}: <b>{saved:,}</b>\n"
        f"• {dup_label}: <b>{duplicates:,}</b>\n"
        f"• Non-Media / Deleted: <b>{non_media:,}</b>\n"
        f"• Failed: <b>{failed:,}</b>\n\n"
        f"• Elapsed: <b>{_format_duration(elapsed_seconds)}</b>\n"
        f"• Speed: <b>{speed:.2f} msg/s</b>\n"
        f"• ETA: <b>{'--:--' if status != 'running' else _format_duration(eta)}</b>"
    )


async def retry_telegram_call(call: Callable[[], Awaitable[T]]) -> T:
    """Retry transient TelegramNetworkError (1s/2s/4s/8s) and TelegramRetryAfter (wait+1s)."""
    attempt = 0
    while True:
        try:
            return await call()
        except TelegramRetryAfter as exc:
            wait_s = max(1.0, float(exc.retry_after) + 1.0)
            logger.warning("FloodWait hit; sleeping %.1fs before retry.", wait_s)
            await asyncio.sleep(wait_s)
        except TelegramNetworkError as exc:
            if attempt >= len(NETWORK_BACKOFF_SECONDS):
                raise
            delay = NETWORK_BACKOFF_SECONDS[attempt]
            attempt += 1
            logger.warning("TelegramNetworkError (%s); retrying in %.1fs.", exc, delay)
            await asyncio.sleep(delay)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class IndexingWorker:
    """Indexes authorized Telegram channel posts with live progress updates and recovery."""

    def __init__(self, repos: DatabaseRepositories, tmdb: TMDBClient) -> None:
        self._repos = repos
        self._tmdb = tmdb
        self._stop_flags: dict[int, bool] = {}
        self._active_tasks: dict[int, asyncio.Task[dict[str, Any]]] = {}

    def is_running(self, channel_id: int) -> bool:
        task = self._active_tasks.get(channel_id)
        return task is not None and not task.done()

    def request_stop(self, channel_id: int) -> bool:
        if not self.is_running(channel_id):
            return False
        self._stop_flags[channel_id] = True
        return True

    async def index_message(
        self,
        message: Message,
        *,
        origin_channel_id: int | None = None,
        origin_message_id: int | None = None,
        force_update_movie: bool = False,
    ) -> tuple[bool, str]:
        """Extract metadata from a single authorized channel media message and persist it."""
        media = message.document or message.video
        if media is None:
            return False, "no_supported_media"

        target_channel_id = origin_channel_id if origin_channel_id is not None else message.chat.id
        target_message_id = origin_message_id if origin_message_id is not None else message.message_id

        file_name = getattr(media, "file_name", None) or f"media_{target_message_id}.mp4"
        caption = message.caption or ""
        file_size = int(getattr(media, "file_size", 0) or 0)
        file_id = str(media.file_id)
        file_unique_id = str(media.file_unique_id)
        mime_type = str(getattr(media, "mime_type", "video/mp4") or "video/mp4")

        parsed = parse_media_metadata(file_name, caption)
        fingerprint = build_file_fingerprint(
            file_unique_id=file_unique_id,
            file_size=file_size,
            title=parsed.title,
            quality=parsed.quality,
            year=parsed.year,
        )

        movie_id: str | None = None
        tmdb_id: int | None = None
        imdb_id: str | None = parsed.imdb_id
        if self._tmdb.is_configured:
            try:
                match = await self._tmdb.find_best_match(parsed.title, year=parsed.year)
                if match:
                    tmdb_id = int(match["id"])
                    existing_movie = await self._repos.get_movie_by_tmdb_id(tmdb_id)
                    if existing_movie and not force_update_movie:
                        movie_id = str(existing_movie["_id"])
                        imdb_id = imdb_id or existing_movie.get("imdb_id")
                    else:
                        details = await self._tmdb.get_movie_details(tmdb_id)
                        if details:
                            imdb_id = imdb_id or details.get("imdb_id")
                            movie_id = await self._repos.upsert_movie(
                                {
                                    "tmdb_id": tmdb_id,
                                    "imdb_id": imdb_id,
                                    "title": details.get("title") or parsed.title,
                                    "original_title": details.get("original_title") or parsed.title,
                                    "normalized_title": parsed.normalized_title,
                                    "aliases": [parsed.title],
                                    "year": parsed.year or _safe_year(details.get("release_date")),
                                    "rating": float(details.get("vote_average") or 0.0),
                                    "popularity": float(details.get("popularity") or 0.0),
                                    "overview": str(details.get("overview") or "")[:900],
                                    "genres": [g["name"] for g in details.get("genres", []) if "name" in g],
                                    "poster_path": details.get("poster_path"),
                                    "backdrop_path": details.get("backdrop_path"),
                                    "original_language": details.get("original_language", ""),
                                    "runtime": details.get("runtime"),
                                    "release_date": details.get("release_date", ""),
                                }
                            )
            except Exception as exc:
                logger.warning("TMDB enrichment skipped for '%s': %s", parsed.title, exc)

        if movie_id is None:
            movie_id = await self._repos.upsert_movie(
                {
                    "tmdb_id": tmdb_id,
                    "imdb_id": imdb_id,
                    "title": parsed.title,
                    "original_title": parsed.title,
                    "normalized_title": parsed.normalized_title,
                    "aliases": [parsed.title],
                    "year": parsed.year,
                    "rating": 0.0,
                    "popularity": 0.0,
                    "overview": "",
                    "genres": [],
                }
            )

        file_doc = {
            "fingerprint": fingerprint,
            "channel_id": target_channel_id,
            "message_id": target_message_id,
            "file_id": file_id,
            "file_unique_id": file_unique_id,
            "file_name": file_name[:256],
            "caption": caption[:1000],
            "file_size": file_size,
            "mime_type": mime_type,
            "media_type": "video" if message.video else "document",
            "title": parsed.title,
            "normalized_title": parsed.normalized_title,
            "year": parsed.year,
            "quality": parsed.quality,
            "languages": parsed.languages,
            "dual_audio": parsed.dual_audio,
            "codec": parsed.codec,
            "source": parsed.source,
            "season": parsed.season,
            "episode": parsed.episode,
            "imdb_id": imdb_id,
            "tmdb_id": tmdb_id,
            "movie_id": movie_id,
            "indexed_at": utc_now(),
        }
        inserted, reason = await self._repos.insert_file(file_doc)
        await self._repos.update_channel_cursor(target_channel_id, target_message_id)
        return inserted, reason

    async def _is_duplicate_media(self, message: Message, *, message_id: int) -> tuple[bool, bool]:
        """Return (is_supported_media, is_duplicate) before cloning to a DB channel."""
        media = message.document or message.video
        if media is None:
            return False, False
        file_name = getattr(media, "file_name", None) or f"media_{message_id}.mp4"
        caption = message.caption or ""
        file_size = int(getattr(media, "file_size", 0) or 0)
        file_unique_id = str(getattr(media, "file_unique_id", "") or "")
        parsed = parse_media_metadata(file_name, caption)
        fingerprint = build_file_fingerprint(
            file_unique_id=file_unique_id,
            file_size=file_size,
            title=parsed.title,
            quality=parsed.quality,
            year=parsed.year,
        )
        exists_fn = getattr(self._repos, "file_exists_by_identity", None)
        if callable(exists_fn):
            dup = bool(await exists_fn(file_unique_id=file_unique_id, fingerprint=fingerprint))
            return True, dup
        if fingerprint and callable(getattr(self._repos, "get_file_by_fingerprint", None)):
            if await self._repos.get_file_by_fingerprint(fingerprint):
                return True, True
        if file_unique_id and callable(getattr(self._repos, "get_file_by_unique_id", None)):
            if await self._repos.get_file_by_unique_id(file_unique_id):
                return True, True
        return True, False

    async def clone_and_index_message(
        self,
        bot: Bot,
        message: Message,
        *,
        dest_channel_id: int,
        source_channel_id: int | None = None,
        source_message_id: int | None = None,
    ) -> tuple[bool, str]:
        """Duplicate-check first; if new, clone to dest_channel_id via copy_message and index it."""
        src_ch = int(source_channel_id if source_channel_id is not None else message.chat.id)
        src_mid = int(source_message_id if source_message_id is not None else message.message_id)
        has_media, is_dup = await self._is_duplicate_media(message, message_id=src_mid)
        if not has_media:
            return False, "no_supported_media"
        if is_dup:
            return False, "duplicate"

        cloned = await retry_telegram_call(
            lambda: bot.copy_message(
                chat_id=int(dest_channel_id),
                from_chat_id=src_ch,
                message_id=src_mid,
                disable_notification=True,
            )
        )
        cloned_mid = int(getattr(cloned, "message_id", 0) or src_mid)
        inserted, reason = await self.index_message(
            message,
            origin_channel_id=int(dest_channel_id),
            origin_message_id=cloned_mid,
        )
        return inserted, ("cloned" if inserted else reason)

    async def start_bulk_index(
        self,
        *,
        bot: Bot,
        channel_id: int,
        start_msg_id: int,
        end_msg_id: int,
        started_by: int,
        log_channel_id: int = 0,
        status_chat_id: int | None = None,
        status_message_id: int | None = None,
        log_service: LogChannelService | None = None,
        mode: str = "bulk",
        clone_to_channel_id: int | None = None,
    ) -> dict[str, Any]:
        """Scan an authorized channel message range with 10-second live progress updates."""
        clone_dest = int(clone_to_channel_id) if clone_to_channel_id and int(clone_to_channel_id) != int(channel_id) else 0
        clone_mode = clone_dest != 0
        job = await self._repos.create_indexing_job(channel_id, started_by, mode=mode)
        self._stop_flags[channel_id] = False
        target_chat_id = log_channel_id or started_by
        progress_chat_id = status_chat_id or started_by
        low = max(1, min(start_msg_id, end_msg_id))
        high = max(low, max(start_msg_id, end_msg_id))
        total_messages = (high - low) + 1
        started_mono = time.monotonic()

        async def _edit_progress(
            *,
            status: str,
            current_msg_id: int,
            processed: int,
            saved: int,
            duplicates: int,
            non_media: int,
            failed: int,
            markup: InlineKeyboardMarkup | None = None,
        ) -> None:
            if status_message_id is None:
                return
            text = format_indexing_progress(
                job_id=job["job_id"],
                channel_id=channel_id,
                status=status,
                current_msg_id=current_msg_id,
                end_msg_id=high,
                processed=processed,
                total_messages=total_messages,
                saved=saved,
                duplicates=duplicates,
                non_media=non_media,
                failed=failed,
                elapsed_seconds=time.monotonic() - started_mono,
                clone_mode=clone_mode,
            )
            try:
                await bot.edit_message_text(
                    chat_id=progress_chat_id,
                    message_id=status_message_id,
                    text=text,
                    reply_markup=markup,
                )
            except TelegramBadRequest as exc:
                if "message is not modified" not in str(exc).lower():
                    logger.debug("Progress edit skipped: %s", exc)
            except TelegramAPIError as exc:
                logger.debug("Progress edit API warning: %s", exc)

        async def _runner() -> dict[str, Any]:
            processed = 0
            saved = 0
            duplicates = 0
            non_media = 0
            failed = 0
            current_id = low
            failed_ids: list[int] = []
            last_progress_edit = time.monotonic()
            cancel_kb = indexing_cancel_keyboard(channel_id)

            try:
                await _edit_progress(
                    status="running",
                    current_msg_id=low,
                    processed=0,
                    saved=0,
                    duplicates=0,
                    non_media=0,
                    failed=0,
                    markup=cancel_kb,
                )

                for msg_id in range(low, high + 1):
                    current_id = msg_id
                    if self._stop_flags.get(channel_id):
                        await self._repos.update_indexing_job(
                            job["job_id"],
                            status="stopped",
                            processed=processed,
                            inserted=saved,
                            duplicates=duplicates,
                            failed=failed,
                            failed_message_ids=failed_ids[:200],
                            completed_at=utc_now(),
                        )
                        await _edit_progress(
                            status="stopped",
                            current_msg_id=current_id,
                            processed=processed,
                            saved=saved,
                            duplicates=duplicates,
                            non_media=non_media,
                            failed=failed,
                            markup=None,
                        )
                        if log_service and log_service.enabled:
                            await log_service.log_event(
                                bot,
                                "🛑 Indexing Cancelled",
                                job_id=job["job_id"],
                                channel_id=channel_id,
                                processed=f"{processed}/{total_messages}",
                                saved=saved,
                                duplicates=duplicates,
                                non_media=non_media,
                                failed=failed,
                            )
                        return {
                            "job_id": job["job_id"],
                            "status": "stopped",
                            "processed": processed,
                            "inserted": saved,
                            "duplicates": duplicates,
                            "non_media": non_media,
                            "failed": failed,
                        }

                    processed += 1
                    try:
                        copied = await retry_telegram_call(
                            lambda mid=msg_id: bot.forward_message(
                                chat_id=target_chat_id,
                                from_chat_id=channel_id,
                                message_id=mid,
                                disable_notification=True,
                            )
                        )
                        if clone_mode:
                            ok, reason = await self.clone_and_index_message(
                                bot,
                                copied,
                                dest_channel_id=clone_dest,
                                source_channel_id=channel_id,
                                source_message_id=msg_id,
                            )
                        else:
                            ok, reason = await self.index_message(
                                copied,
                                origin_channel_id=channel_id,
                                origin_message_id=msg_id,
                            )
                        try:
                            await bot.delete_message(chat_id=target_chat_id, message_id=copied.message_id)
                        except TelegramAPIError:
                            pass
                        if ok:
                            saved += 1
                        elif reason == "duplicate":
                            duplicates += 1
                        else:
                            non_media += 1
                    except TelegramBadRequest:
                        # Deleted message or service event inside channel history
                        non_media += 1
                    except Exception as exc:
                        logger.warning("Failed indexing %s:%d -> %s", channel_id, msg_id, exc)
                        failed += 1
                        failed_ids.append(msg_id)

                    now_mono = time.monotonic()
                    if (now_mono - last_progress_edit) >= PROGRESS_REFRESH_SECONDS:
                        last_progress_edit = now_mono
                        await self._repos.update_indexing_job(
                            job["job_id"],
                            processed=processed,
                            inserted=saved,
                            duplicates=duplicates,
                            failed=failed,
                            failed_message_ids=failed_ids[:200],
                        )
                        await _edit_progress(
                            status="running",
                            current_msg_id=current_id,
                            processed=processed,
                            saved=saved,
                            duplicates=duplicates,
                            non_media=non_media,
                            failed=failed,
                            markup=cancel_kb,
                        )
                    await asyncio.sleep(0.06)

                await self._repos.update_indexing_job(
                    job["job_id"],
                    status="completed",
                    processed=processed,
                    inserted=saved,
                    duplicates=duplicates,
                    failed=failed,
                    failed_message_ids=failed_ids[:200],
                    completed_at=utc_now(),
                )
                await _edit_progress(
                    status="completed",
                    current_msg_id=high,
                    processed=processed,
                    saved=saved,
                    duplicates=duplicates,
                    non_media=non_media,
                    failed=failed,
                    markup=None,
                )
                if log_service and log_service.enabled:
                    await log_service.log_event(
                        bot,
                        "✅ Indexing Completed",
                        job_id=job["job_id"],
                        channel_id=channel_id,
                        range=f"{low}->{high}",
                        saved=saved,
                        duplicates=duplicates,
                        non_media=non_media,
                        failed=failed,
                        elapsed=_format_duration(time.monotonic() - started_mono),
                    )
                return {
                    "job_id": job["job_id"],
                    "status": "completed",
                    "processed": processed,
                    "inserted": saved,
                    "cloned": saved if clone_mode else 0,
                    "duplicates": duplicates,
                    "non_media": non_media,
                    "failed": failed,
                }
            except Exception as exc:
                logger.exception("Bulk indexing job %s aborted: %s", job["job_id"], exc)
                await self._repos.update_indexing_job(
                    job["job_id"],
                    status="failed",
                    error=str(exc)[:300],
                    processed=processed,
                    inserted=saved,
                    duplicates=duplicates,
                    failed=failed,
                    failed_message_ids=failed_ids[:200],
                    completed_at=utc_now(),
                )
                await _edit_progress(
                    status="failed",
                    current_msg_id=current_id,
                    processed=processed,
                    saved=saved,
                    duplicates=duplicates,
                    non_media=non_media,
                    failed=failed,
                    markup=None,
                )
                if log_service and log_service.enabled:
                    await log_service.log_event(
                        bot,
                        "❌ Indexing Failed",
                        job_id=job["job_id"],
                        channel_id=channel_id,
                        error=str(exc)[:180],
                        saved=saved,
                    )
                return {"job_id": job["job_id"], "status": "failed", "error": str(exc)}

        task = asyncio.create_task(_runner())
        self._active_tasks[channel_id] = task
        return job


def _safe_year(release_date: Any) -> int | None:
    if isinstance(release_date, str) and len(release_date) >= 4 and release_date[:4].isdigit():
        return int(release_date[:4])
    return None

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
