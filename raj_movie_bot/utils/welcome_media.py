# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Shared local welcome media sender (GIF priority -> PNG/JPG fallback + safe cache)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from aiogram.types import FSInputFile

from branding import resolve_welcome_intro_path

logger = logging.getLogger(__name__)

TELEGRAM_CAPTION_LIMIT = 1024
WELCOME_ASSET_FILE_ID_CACHE: dict[str, str] = {}


def clear_welcome_asset_cache() -> None:
    """Clear optional in-memory file_id cache for local welcome media assets."""
    WELCOME_ASSET_FILE_ID_CACHE.clear()


def extract_media_file_id(sent_msg: Any, *, is_gif: bool) -> str:
    """Extract Telegram file_id from a sent animation or photo message."""
    if sent_msg is None:
        return ""
    if is_gif:
        anim = getattr(sent_msg, "animation", None)
        fid = getattr(anim, "file_id", "") if anim is not None else ""
        return fid if isinstance(fid, str) else ""
    photos = getattr(sent_msg, "photo", None) or ()
    if isinstance(photos, (list, tuple)) and photos:
        fid = getattr(photos[-1], "file_id", "")
        return fid if isinstance(fid, str) else ""
    return ""


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def send_local_welcome_asset(
    target_message: Any,
    *,
    asset_path: Path | None = None,
    caption: str | None = None,
    reply_markup: Any | None = None,
    link_preview_options: Any | None = None,
    fallback_to_text: bool = False,
) -> Any | None:
    """Send local welcome.gif (priority) or welcome.png/banner.jpg fallback.

    Uses optional in-memory ``file_id`` caching for speed, and automatically
    re-uploads from disk via ``FSInputFile`` if a cached ID fails (restart / token change).
    When ``fallback_to_text=True`` and media sending fails or caption exceeds 1,024 chars,
    falls back cleanly to a text message.
    """
    if target_message is None:
        return None

    async def _send_text_fallback() -> Any | None:
        if not fallback_to_text or caption is None:
            return None
        answer_fn = getattr(target_message, "answer", None)
        if not callable(answer_fn):
            return None
        text_kwargs: dict[str, Any] = {}
        if reply_markup is not None:
            text_kwargs["reply_markup"] = reply_markup
        if link_preview_options is not None:
            text_kwargs["link_preview_options"] = link_preview_options
        try:
            return await answer_fn(caption, **text_kwargs)
        except Exception as exc:
            logger.debug("Text fallback send failed (%s).", type(exc).__name__)
            return None

    if caption is not None and len(caption) > TELEGRAM_CAPTION_LIMIT:
        return await _send_text_fallback()

    chosen_path = asset_path if asset_path is not None else resolve_welcome_intro_path()
    if chosen_path is None:
        return await _send_text_fallback()

    resolved = chosen_path.resolve()
    cache_key = str(resolved)
    is_gif = chosen_path.suffix.lower() == ".gif"
    sender_name = "answer_animation" if is_gif else "answer_photo"
    media_key = "animation" if is_gif else "photo"
    sender = getattr(target_message, sender_name, None)
    if not callable(sender):
        return await _send_text_fallback()

    extra_kwargs: dict[str, Any] = {}
    if caption is not None:
        extra_kwargs["caption"] = caption
    if reply_markup is not None:
        extra_kwargs["reply_markup"] = reply_markup

    sent_msg: Any | None = None
    cached_id = WELCOME_ASSET_FILE_ID_CACHE.get(cache_key, "")
    if cached_id:
        try:
            sent_msg = await sender(**{media_key: cached_id, **extra_kwargs})
        except Exception as exc:
            logger.debug(
                "Cached welcome asset file_id failed (%s); re-uploading local file %s.",
                type(exc).__name__,
                resolved,
            )
            WELCOME_ASSET_FILE_ID_CACHE.pop(cache_key, None)

    if sent_msg is None:
        try:
            local_file = FSInputFile(str(resolved))
            sent_msg = await sender(**{media_key: local_file, **extra_kwargs})
        except Exception as exc:
            logger.warning(
                "Local welcome asset send failed (%s: %s) at path=%s.",
                type(exc).__name__,
                exc,
                resolved,
            )
            return await _send_text_fallback()

        new_fid = extract_media_file_id(sent_msg, is_gif=is_gif)
        if new_fid:
            WELCOME_ASSET_FILE_ID_CACHE[cache_key] = new_fid

    return sent_msg

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
