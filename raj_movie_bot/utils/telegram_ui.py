# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Safe Telegram message edit/reply helpers that handle media & unchanged messages."""

from __future__ import annotations

import inspect
import random
from typing import Any

from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import CallbackQuery, LinkPreviewOptions

from keyboards.styles import apply_button_style_mode

_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


def is_media_message(message: Any) -> bool:
    """Return True when a Telegram message carries photo/video/document/animation media."""
    return bool(
        getattr(message, "photo", None)
        or getattr(message, "video", None)
        or getattr(message, "document", None)
        or getattr(message, "animation", None)
        or getattr(message, "audio", None)
    )


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

_UNEDITABLE_MARKERS = (
    "message to edit not found",
    "message can't be edited",
    "message_id_invalid",
    "there is no text in the message to edit",
    "there is no caption in the message to edit",
    "media_caption_too_long",
    "chat_write_forbidden",
)


def _is_uneditable_error(err: str) -> bool:
    low = err.lower()
    return any(marker in low for marker in _UNEDITABLE_MARKERS)


async def _call_edit_method(fn: Any, **kwargs: Any) -> Any:
    try:
        return await fn(**kwargs)
    except TypeError:
        kwargs_no_pm = {k: v for k, v in kwargs.items() if k != "parse_mode"}
        return await fn(**kwargs_no_pm)


async def _send_fallback_answer(
    message: Any,
    text: str,
    *,
    reply_markup: Any | None,
    parse_mode: str,
) -> Any:
    kwargs: dict[str, Any] = {
        "reply_markup": reply_markup,
        "link_preview_options": _NO_PREVIEW,
        "parse_mode": parse_mode,
    }
    try:
        return await message.answer(text, **kwargs)
    except TypeError:
        kwargs.pop("parse_mode", None)
        return await message.answer(text, **kwargs)


async def safe_edit_callback(
    callback: CallbackQuery,
    text: str,
    *,
    reply_markup: Any | None = None,
    parse_mode: str = "HTML",
) -> Any:
    """Edit the tapped callback message in-place (caption for media, text for text-only).

    - Photo/video/document/animation messages: tries ``edit_caption(...)`` first.
    - Text-only messages: tries ``edit_text(...)`` first.
    - ``"message is not modified"``: ignored cleanly without sending a new message.
    - Falls back to ``message.answer(...)`` ONLY when the message is deleted/uneditable
      (or when a media caption exceeds Telegram's 1024-char limit).
    """
    reply_markup = apply_button_style_mode(reply_markup)
    message = getattr(callback, "message", None)
    if not message:
        return None

    is_media = is_media_message(message)
    if is_media and len(text) <= 1024:
        try:
            return await _call_edit_method(
                message.edit_caption,
                caption=text,
                reply_markup=reply_markup,
                parse_mode=parse_mode,
            )
        except TelegramBadRequest as exc:
            err = str(exc).lower()
            if "message is not modified" in err:
                return message
            if _is_uneditable_error(err):
                return await _send_fallback_answer(message, text, reply_markup=reply_markup, parse_mode=parse_mode)
            raise
        except TelegramAPIError:
            return await _send_fallback_answer(message, text, reply_markup=reply_markup, parse_mode=parse_mode)

    if is_media and len(text) > 1024:
        return await _send_fallback_answer(message, text, reply_markup=reply_markup, parse_mode=parse_mode)

    try:
        return await _call_edit_method(
            message.edit_text,
            text=text,
            reply_markup=reply_markup,
            parse_mode=parse_mode,
            link_preview_options=_NO_PREVIEW,
        )
    except TelegramBadRequest as exc:
        err = str(exc).lower()
        if "message is not modified" in err:
            return message
        if _is_uneditable_error(err):
            return await _send_fallback_answer(message, text, reply_markup=reply_markup, parse_mode=parse_mode)
        raise
    except TelegramAPIError:
        return await _send_fallback_answer(message, text, reply_markup=reply_markup, parse_mode=parse_mode)


async def safe_edit_or_send(
    callback: CallbackQuery,
    text: str,
    *,
    reply_markup: Any | None = None,
    delete_media: bool = True,
    parse_mode: str = "HTML",
) -> Any:
    """Safely edit a callback navigation screen in-place (never spams extra messages)."""
    del delete_media
    return await safe_edit_callback(
        callback,
        text,
        reply_markup=reply_markup,
        parse_mode=parse_mode,
    )


async def safe_edit_caption_or_text(
    callback: CallbackQuery,
    text: str,
    *,
    reply_markup: Any | None = None,
    parse_mode: str = "HTML",
) -> None:
    """Update either a media caption (e.g. payment proof photo) or plain text message."""
    await safe_edit_callback(
        callback,
        text,
        reply_markup=reply_markup,
        parse_mode=parse_mode,
    )


LIKE_REACTION_EMOJIS: tuple[str, ...] = (
    "👍",
    "❤️",
    "🔥",
    "👏",
    "🎉",
    "🤩",
    "💯",
    "⚡",
    "😍",
    "🥰",
)


def _build_reaction_payload(emoji: str) -> list[Any]:
    try:
        from aiogram.types import ReactionTypeEmoji

        return [ReactionTypeEmoji(emoji=emoji)]
    except (ImportError, AttributeError):
        return [{"type": "emoji", "emoji": emoji}]


async def react_with_like(
    bot: Any,
    chat_id: int,
    message_id: int,
    *,
    emoji: str | None = None,
    is_big: bool = True,
) -> bool:
    """Apply a random Telegram default reaction burst animation safely.

    Picks randomly from ``LIKE_REACTION_EMOJIS`` (10 official Telegram reactions)
    unless ``emoji`` is explicitly provided. Works in PM, groups, and supergroups.
    If a group restricts reactions and rejects the chosen emoji, retries once with
    ``👍`` before silently returning ``False`` so search/delivery is never blocked.
    """
    if bot is None or not chat_id or not message_id:
        return False
    setter = getattr(bot, "set_message_reaction", None)
    if setter is None or not callable(setter):
        return False

    chosen = emoji if emoji else random.choice(LIKE_REACTION_EMOJIS)
    attempts = [chosen] if chosen == "👍" else [chosen, "👍"]
    for candidate in attempts:
        try:
            res = setter(
                chat_id=int(chat_id),
                message_id=int(message_id),
                reaction=_build_reaction_payload(candidate),
                is_big=bool(is_big),
            )
            if inspect.isawaitable(res):
                await res
            return True
        except TelegramAPIError:
            continue
    return False

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
