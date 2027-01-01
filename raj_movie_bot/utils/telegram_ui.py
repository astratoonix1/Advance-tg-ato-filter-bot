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

async def safe_edit_or_send(
    callback: CallbackQuery,
    text: str,
    *,
    reply_markup: Any | None = None,
    delete_media: bool = True,
) -> Any:
    """Safely navigate from a callback button to a text screen and return the rendered Message.

    Fixes Telegram's 'there is no text in the message to edit' error when pressing
    Main Menu / Back from photo or document messages (such as /developer or TMDB cards),
    and silently ignores 'message is not modified' on repeated taps.
    """
    from utils.ui import render_screen

    reply_markup = apply_button_style_mode(reply_markup)
    message = callback.message
    if not message:
        return None

    if delete_media:
        return await render_screen(
            callback,
            text=text,
            reply_markup=reply_markup,
            photo=None,
            disable_preview=True,
            preserve_media=True,
        )

    if is_media_message(message):
        return await message.answer(text, reply_markup=reply_markup, link_preview_options=_NO_PREVIEW)

    try:
        return await message.edit_text(text, reply_markup=reply_markup, link_preview_options=_NO_PREVIEW)
    except TelegramBadRequest as exc:
        err = str(exc).lower()
        if "message is not modified" in err:
            return message
        if (
            "there is no text in the message to edit" in err
            or "message can't be edited" in err
            or "message to edit not found" in err
        ):
            return await message.answer(text, reply_markup=reply_markup, link_preview_options=_NO_PREVIEW)
        raise


async def safe_edit_caption_or_text(
    callback: CallbackQuery,
    text: str,
    *,
    reply_markup: Any | None = None,
) -> None:
    """Update either a media caption (e.g. payment proof photo) or plain text message."""
    reply_markup = apply_button_style_mode(reply_markup)
    message = callback.message
    if not message:
        return

    try:
        if is_media_message(message):
            await message.edit_caption(caption=text, reply_markup=reply_markup)
        else:
            await message.edit_text(text, reply_markup=reply_markup, link_preview_options=_NO_PREVIEW)
    except TelegramBadRequest as exc:
        err = str(exc).lower()
        if "message is not modified" in err:
            return
        await message.answer(text, reply_markup=reply_markup, link_preview_options=_NO_PREVIEW)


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
