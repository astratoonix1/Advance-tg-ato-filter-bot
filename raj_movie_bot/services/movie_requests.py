# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Shared movie request workflow: dedup, DB persistence, admin alert, and silent fallbacks."""

from __future__ import annotations

import logging
import re
from typing import Any

from aiogram import Bot
from aiogram.types import LinkPreviewOptions

from config import Settings
from database.repositories import DatabaseRepositories
from keyboards.admin_kb import movie_request_admin_keyboard
from localization.manager import tr
from utils.log_channel import LogChannelService
from utils.security import escape_html

logger = logging.getLogger(__name__)
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


def normalize_request_query(raw_query: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (raw_query or "").lower())
    return " ".join(cleaned.split())[:100]


def format_movie_not_found_text(query: str, *, t: Any | None = None) -> str:
    safe_q = escape_html(query)
    return tr(
        t,
        "movie_not_found_text",
        "Sorry, I couldn't find <b>{query}</b> right now. "
        "It probably hasn't been uploaded yet. "
        "Please submit a request below and our admin will check it.",
        query=safe_q,
    )


def format_movie_request_alert(
    *,
    request_id: str,
    user_id: int,
    full_name: str,
    username: str,
    query: str,
    tmdb_id: int | None = None,
    chat_id: int | None = None,
) -> str:
    user_line = f"{escape_html(full_name or 'User')}"
    if username:
        user_line += f" (@{escape_html(username.lstrip('@'))})"
    lines = [
        "<b>📩 𝗡𝗘𝗪 𝗠𝗢𝗩𝗜𝗘 𝗥𝗘𝗤𝗨𝗘𝗦𝗧</b>\n━━━━━━━━━━━━━━━━\n",
        f"▸ <b>Request ID:</b> <code>{escape_html(request_id)}</code>",
        f"▸ <b>Movie / Query:</b> <b>{escape_html(query)}</b>",
    ]
    if tmdb_id:
        lines.append(f"▸ <b>TMDB ID:</b> <code>{int(tmdb_id)}</code>")
    lines.extend(
        [
            f"▸ <b>User:</b> {user_line}",
            f"▸ <b>User ID:</b> <code>{int(user_id)}</code>",
        ]
    )
    if chat_id:
        lines.append(f"▸ <b>Chat ID:</b> <code>{int(chat_id)}</code>")
    lines.append("▸ <b>Status:</b> <b>PENDING</b>")
    return "\n".join(lines)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def submit_movie_request(
    *,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None,
    user_id: int,
    full_name: str,
    username: str,
    query: str,
    tmdb_id: int | None = None,
    chat_id: int | None = None,
    dedup_hours: int = 24,
) -> dict[str, Any]:
    """Persist a user movie request, deduplicate repeats, and notify log channel/admins safely.

    Never leaks channel/configuration/DM errors to regular users.
    Returns dict: {"status": "submitted" | "duplicate", "request": doc, "notified": bool}.
    """
    clean_query = (query or "").strip()[:120] or "Unknown Movie"
    norm_query = normalize_request_query(clean_query) or "unknown"

    existing = await repos.find_recent_movie_request(
        user_id=int(user_id),
        normalized_query=norm_query,
        within_hours=dedup_hours,
    )
    if existing:
        return {
            "status": "duplicate",
            "request": existing,
            "notified": False,
        }

    doc = await repos.create_movie_request(
        user_id=int(user_id),
        full_name=full_name,
        username=username,
        query=clean_query,
        normalized_query=norm_query,
        tmdb_id=tmdb_id or None,
    )
    request_id = str(doc.get("request_id") or "")

    try:
        await repos.log_activity(
            "movie_request",
            f"User {user_id} requested '{clean_query}' (request_id={request_id}).",
            actor_id=int(user_id),
            metadata={"request_id": request_id, "query": clean_query, "tmdb_id": tmdb_id or 0, "chat_id": chat_id or 0},
        )
    except Exception as exc:
        logger.warning("Failed to log activity for movie request %s (%s).", request_id, type(exc).__name__)

    alert_text = format_movie_request_alert(
        request_id=request_id,
        user_id=int(user_id),
        full_name=full_name,
        username=username,
        query=clean_query,
        tmdb_id=tmdb_id,
        chat_id=chat_id,
    )
    kb = movie_request_admin_keyboard(request_id)

    notified = False
    req_ch_target = int(getattr(settings, "request_channel_id", 0) or 0)
    log_target = req_ch_target or int(getattr(settings, "log_channel_id", 0) or 0)
    if (
        log_channel is not None
        and not log_target
        and getattr(log_channel, "enabled", False)
        and getattr(log_channel, "channel_id", 0)
    ):
        log_target = int(log_channel.channel_id)

    if log_target != 0:
        try:
            await bot.send_message(
                chat_id=log_target,
                text=alert_text,
                reply_markup=kb,
                link_preview_options=_NO_PREVIEW,
            )
            notified = True
        except Exception as exc:
            logger.warning(
                "Could not send movie request %s to LOG_CHANNEL_ID=%s (%s: %s).",
                request_id,
                log_target,
                type(exc).__name__,
                exc,
            )

    if not notified:
        fallback_targets: list[int] = []
        owner_id = int(getattr(settings, "owner_id", 0) or 0)
        if owner_id > 0:
            fallback_targets.append(owner_id)
        for aid in (getattr(settings, "all_admin_ids", ()) or ()):
            try:
                int_aid = int(aid)
            except (TypeError, ValueError):
                continue
            if int_aid > 0 and int_aid not in fallback_targets:
                fallback_targets.append(int_aid)

        for target_id in fallback_targets:
            try:
                await bot.send_message(
                    chat_id=target_id,
                    text=alert_text,
                    reply_markup=kb,
                    link_preview_options=_NO_PREVIEW,
                )
                notified = True
            except Exception as exc:
                logger.warning(
                    "Admin/Owner DM fallback failed for movie request %s target=%s (%s).",
                    request_id,
                    target_id,
                    type(exc).__name__,
                )

    return {
        "status": "submitted",
        "request": doc,
        "notified": notified,
    }

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
