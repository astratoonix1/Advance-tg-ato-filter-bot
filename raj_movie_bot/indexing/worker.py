# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Authorized channel indexing, bulk job tracking, and failed item recovery."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramRetryAfter
from aiogram.types import Message

from database.repositories import DatabaseRepositories
from indexing.dedup import build_file_fingerprint
from indexing.parser import parse_media_metadata
from tmdb.client import TMDBClient
from utils.time_utils import utc_now

logger = logging.getLogger(__name__)


class IndexingWorker:
    """Indexes authorized Telegram channel posts, enriches metadata via TMDB, and recovers failures."""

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

    async def index_message(self, message: Message, *, force_update_movie: bool = False) -> tuple[bool, str]:
        """Extract metadata from a single authorized channel media message and persist it."""
        media = message.document or message.video
        if media is None:
            return False, "no_supported_media"

        file_name = getattr(media, "file_name", None) or f"media_{message.message_id}.mp4"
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

        # Optional TMDB enrichment for richer discovery cards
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
            "channel_id": message.chat.id,
            "message_id": message.message_id,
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
        await self._repos.update_channel_cursor(message.chat.id, message.message_id)
        return inserted, reason

    async def start_bulk_index(
        self,
        *,
        bot: Bot,
        channel_id: int,
        start_msg_id: int,
        end_msg_id: int,
        started_by: int,
        log_channel_id: int = 0,
        mode: str = "bulk",
    ) -> dict[str, Any]:
        """Scan an authorized channel message range safely via forward/copy to log_channel or get_chat.

        Because Telegram Bot API cannot enumerate arbitrary history directly,
        bots index ranges using a dedicated staging/log channel or forwarded probe.
        """
        job = await self._repos.create_indexing_job(channel_id, started_by, mode=mode)
        self._stop_flags[channel_id] = False
        target_chat_id = log_channel_id or started_by

        async def _runner() -> dict[str, Any]:
            processed = 0
            inserted = 0
            duplicates = 0
            failed = 0
            failed_ids: list[int] = []

            low = max(1, min(start_msg_id, end_msg_id))
            high = max(start_msg_id, end_msg_id)
            try:
                for msg_id in range(low, high + 1):
                    if self._stop_flags.get(channel_id):
                        await self._repos.update_indexing_job(
                            job["job_id"],
                            status="stopped",
                            processed=processed,
                            inserted=inserted,
                            duplicates=duplicates,
                            failed=failed,
                            failed_message_ids=failed_ids[:200],
                        )
                        return {"job_id": job["job_id"], "status": "stopped", "inserted": inserted}

                    processed += 1
                    try:
                        # Copy/probe silently into authorized staging chat to inspect media metadata
                        copied = await bot.forward_message(
                            chat_id=target_chat_id,
                            from_chat_id=channel_id,
                            message_id=msg_id,
                            disable_notification=True,
                        )
                        ok, reason = await self.index_message(copied)
                        try:
                            await bot.delete_message(chat_id=target_chat_id, message_id=copied.message_id)
                        except TelegramAPIError:
                            pass
                        if ok:
                            inserted += 1
                        elif reason == "duplicate":
                            duplicates += 1
                    except TelegramRetryAfter as exc:
                        await asyncio.sleep(exc.retry_after + 0.5)
                        failed += 1
                        failed_ids.append(msg_id)
                    except TelegramBadRequest:
                        # Deleted message or service event in channel range
                        continue
                    except Exception as exc:
                        logger.warning("Failed indexing %s:%d -> %s", channel_id, msg_id, exc)
                        failed += 1
                        failed_ids.append(msg_id)

                    if processed % 25 == 0:
                        await self._repos.update_indexing_job(
                            job["job_id"],
                            processed=processed,
                            inserted=inserted,
                            duplicates=duplicates,
                            failed=failed,
                            failed_message_ids=failed_ids[:200],
                        )
                    await asyncio.sleep(0.08)

                await self._repos.update_indexing_job(
                    job["job_id"],
                    status="completed",
                    processed=processed,
                    inserted=inserted,
                    duplicates=duplicates,
                    failed=failed,
                    failed_message_ids=failed_ids[:200],
                    completed_at=utc_now(),
                )
                return {
                    "job_id": job["job_id"],
                    "status": "completed",
                    "processed": processed,
                    "inserted": inserted,
                    "duplicates": duplicates,
                    "failed": failed,
                }
            except Exception as exc:
                logger.exception("Bulk indexing job %s aborted: %s", job["job_id"], exc)
                await self._repos.update_indexing_job(
                    job["job_id"],
                    status="failed",
                    error=str(exc)[:300],
                    processed=processed,
                    inserted=inserted,
                    duplicates=duplicates,
                    failed=failed,
                    failed_message_ids=failed_ids[:200],
                )
                return {"job_id": job["job_id"], "status": "failed", "error": str(exc)}

        task = asyncio.create_task(_runner())
        self._active_tasks[channel_id] = task
        return job


def _safe_year(release_date: Any) -> int | None:
    if isinstance(release_date, str) and len(release_date) >= 4 and release_date[:4].isdigit():
        return int(release_date[:4])
    return None
