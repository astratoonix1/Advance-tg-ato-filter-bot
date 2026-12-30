# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Single-page in-place Telegram screen renderer avoiding stacked duplicate messages."""

from __future__ import annotations

import logging
from typing import Any

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InputMediaPhoto, LinkPreviewOptions, Message

from keyboards.styles import apply_button_style_mode

logger = logging.getLogger(__name__)
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


def has_photo(message: Any) -> bool:
    """Return True when a message currently carries a photo attachment."""
    return bool(getattr(message, "photo", None))


def is_delivered_file_media(message: Any) -> bool:
    """Return True for video/document/audio/animation messages (never edit/delete these)."""
    return bool(
        getattr(message, "video", None)
        or getattr(message, "document", None)
        or getattr(message, "animation", None)
        or getattr(message, "audio", None)
    )


async def _safe_delete(message: Any) -> None:
    try:
        await message.delete()
    except TelegramBadRequest:
        pass
    except Exception as exc:
        logger.debug("Ignoring delete failure during screen transition: %s", exc)


async def _send_fresh(
    message: Any,
    *,
    text: str,
    reply_markup: Any | None,
    photo: Any | None,
    parse_mode: str,
    disable_preview: bool,
) -> Any:
    reply_markup = apply_button_style_mode(reply_markup)
    if photo is not None:
        return await message.answer_photo(
            photo=photo,
            caption=text[:1024],
            reply_markup=reply_markup,
            parse_mode=parse_mode,
        )
    kwargs: dict[str, Any] = {"reply_markup": reply_markup, "parse_mode": parse_mode}
    if disable_preview:
        kwargs["link_preview_options"] = _NO_PREVIEW
    return await message.answer(text, **kwargs)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def render_screen(
    event: CallbackQuery | Message,
    *,
    text: str,
    reply_markup: Any | None = None,
    photo: Any | None = None,
    parse_mode: str = "HTML",
    disable_preview: bool = True,
    preserve_media: bool = False,
) -> Any:
    """Render a UI screen cleanly in-place whenever possible (single active message).

    Transition rules for CallbackQuery:
      1. If preserve_media=True on a delivered video/document/audio/animation: send a new
         card without editing or deleting the user's movie file.
      2. Photo -> Photo: edit_media(InputMediaPhoto(...)); fallback to send-then-delete.
      3. Photo -> Text (len <= 1024): edit_caption(...) keeping current banner photo intact.
      4. Text  -> Text: edit_text(...) with link_preview_options disabled.
      5. Photo -> Text (len > 1024) or Text -> Photo: send replacement first, then delete old.
      6. Silently ignores Telegram's 'message is not modified' error.
    """
    reply_markup = apply_button_style_mode(reply_markup)
    if isinstance(event, Message):
        return await _send_fresh(
            event,
            text=text,
            reply_markup=reply_markup,
            photo=photo,
            parse_mode=parse_mode,
            disable_preview=disable_preview,
        )

    message = getattr(event, "message", None)
    if message is None:
        return None

    if preserve_media and is_delivered_file_media(message):
        return await _send_fresh(
            message,
            text=text,
            reply_markup=reply_markup,
            photo=photo,
            parse_mode=parse_mode,
            disable_preview=disable_preview,
        )

    current_is_photo = has_photo(message)

    # Case 2: Photo -> Photo (edit_media)
    if current_is_photo and photo is not None:
        try:
            media = InputMediaPhoto(media=photo, caption=text[:1024], parse_mode=parse_mode)
            return await message.edit_media(media=media, reply_markup=reply_markup)
        except TelegramBadRequest as exc:
            err = str(exc).lower()
            if "message is not modified" in err:
                return message
            logger.debug("edit_media failed (%s); falling back to send-then-delete.", exc)
        except Exception as exc:
            logger.debug("edit_media unexpected error (%s); falling back to send-then-delete.", exc)
        sent = await _send_fresh(
            message,
            text=text,
            reply_markup=reply_markup,
            photo=photo,
            parse_mode=parse_mode,
            disable_preview=disable_preview,
        )
        await _safe_delete(message)
        return sent

    # Case 3: Same Photo, Caption Only (<= 1024 chars)
    if current_is_photo and photo is None and len(text) <= 1024:
        try:
            return await message.edit_caption(
                caption=text,
                reply_markup=reply_markup,
                parse_mode=parse_mode,
            )
        except TelegramBadRequest as exc:
            err = str(exc).lower()
            if "message is not modified" in err:
                return message
            logger.debug("edit_caption failed (%s); falling back to send-then-delete.", exc)
        sent = await _send_fresh(
            message,
            text=text,
            reply_markup=reply_markup,
            photo=None,
            parse_mode=parse_mode,
            disable_preview=disable_preview,
        )
        await _safe_delete(message)
        return sent

    # Case 4: Text -> Text (edit_text)
    if not current_is_photo and not is_delivered_file_media(message) and photo is None:
        try:
            kwargs: dict[str, Any] = {"reply_markup": reply_markup, "parse_mode": parse_mode}
            if disable_preview:
                kwargs["link_preview_options"] = _NO_PREVIEW
            return await message.edit_text(text, **kwargs)
        except TelegramBadRequest as exc:
            err = str(exc).lower()
            if "message is not modified" in err:
                return message
            logger.debug("edit_text failed (%s); falling back to send-then-delete.", exc)
        sent = await _send_fresh(
            message,
            text=text,
            reply_markup=reply_markup,
            photo=None,
            parse_mode=parse_mode,
            disable_preview=disable_preview,
        )
        await _safe_delete(message)
        return sent

    # Case 5: Photo -> Long Text (>1024) OR Text -> Photo (send replacement first, then delete old)
    sent = await _send_fresh(
        message,
        text=text,
        reply_markup=reply_markup,
        photo=photo,
        parse_mode=parse_mode,
        disable_preview=disable_preview,
    )
    if not is_delivered_file_media(message):
        await _safe_delete(message)
    return sent

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
