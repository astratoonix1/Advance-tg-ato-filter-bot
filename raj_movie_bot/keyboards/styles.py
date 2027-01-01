# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Centralized Telegram Bot API colorful button style tokens.

Telegram Bot API (aiogram>=3.25.0) officially supports three inline button
accent styles via InlineKeyboardButton(..., style=...):
  - 'primary'  -> Blue accent
  - 'success'  -> Green accent
  - 'danger'   -> Red accent
"""

from __future__ import annotations

from typing import Any, Final

try:
    from aiogram.enums import ButtonStyle

    STYLE_BLUE: Final[str] = ButtonStyle.PRIMARY.value
    STYLE_GREEN: Final[str] = ButtonStyle.SUCCESS.value
    STYLE_RED: Final[str] = ButtonStyle.DANGER.value
except Exception:
    STYLE_BLUE = "primary"
    STYLE_GREEN = "success"
    STYLE_RED = "danger"

VALID_BUTTON_STYLES: Final[frozenset[str]] = frozenset({STYLE_BLUE, STYLE_GREEN, STYLE_RED})
BUTTON_STYLE_COLORFUL: Final[str] = "colorful"
BUTTON_STYLE_DEFAULT: Final[str] = "default"
VALID_BUTTON_STYLE_MODES: Final[frozenset[str]] = frozenset(
    {BUTTON_STYLE_COLORFUL, BUTTON_STYLE_DEFAULT}
)

_CURRENT_BUTTON_STYLE_MODE: str = BUTTON_STYLE_COLORFUL


def normalize_button_style_mode(mode: Any) -> str:
    """Normalize runtime_flags.button_style_mode to 'colorful' or 'default'."""
    cleaned = str(mode or BUTTON_STYLE_COLORFUL).strip().lower()
    if cleaned in ("default", "white", "clean", "plain", "none", "off"):
        return BUTTON_STYLE_DEFAULT
    return BUTTON_STYLE_COLORFUL


def get_button_style_mode() -> str:
    """Return active in-process button style mode ('colorful' or 'default')."""
    return _CURRENT_BUTTON_STYLE_MODE


def set_button_style_mode(mode: Any) -> str:
    """Update active in-process button style mode and return normalized value."""
    global _CURRENT_BUTTON_STYLE_MODE
    _CURRENT_BUTTON_STYLE_MODE = normalize_button_style_mode(mode)
    return _CURRENT_BUTTON_STYLE_MODE


async def sync_button_style_mode(repos: Any, cache: Any = None, *, ttl: int = 60) -> str:
    """Sync button_style_mode from cache-backed runtime_flags (fails soft to current mode)."""
    try:
        flags: Any = None
        if cache is not None:
            flags = await cache.get_json("runtime_flags")
        if not isinstance(flags, dict):
            flags = await repos.get_setting("runtime_flags", {}) or {}
            if cache is not None and isinstance(flags, dict):
                try:
                    await cache.set_json("runtime_flags", flags, ttl=ttl)
                except TypeError:
                    await cache.set_json("runtime_flags", flags)
        return set_button_style_mode(flags.get("button_style_mode", BUTTON_STYLE_COLORFUL))
    except Exception:
        return get_button_style_mode()


def _strip_button_style(btn: Any) -> Any:
    """Clone an InlineKeyboardButton with 'style' omitted so Telegram renders default white."""
    if getattr(btn, "style", None) is None:
        return btn
    btn_cls = type(btn)
    if hasattr(btn, "model_dump"):
        payload = btn.model_dump(exclude={"style"}, exclude_none=True)
        return btn_cls(**payload)
    payload = {k: v for k, v in vars(btn).items() if k != "style" and v is not None}
    return btn_cls(**payload)


def apply_button_style_mode(reply_markup: Any, mode: str | None = None) -> Any:
    """Return reply_markup unchanged in 'colorful' mode, or strip all button styles in 'default' mode."""
    effective = (
        normalize_button_style_mode(mode) if mode is not None else get_button_style_mode()
    )
    if effective == BUTTON_STYLE_COLORFUL or reply_markup is None:
        return reply_markup
    rows = getattr(reply_markup, "inline_keyboard", None)
    if not rows:
        return reply_markup
    new_rows = [[_strip_button_style(btn) for btn in row] for row in rows]
    markup_cls = type(reply_markup)
    if hasattr(reply_markup, "model_copy"):
        return reply_markup.model_copy(update={"inline_keyboard": new_rows})
    return markup_cls(inline_keyboard=new_rows)


CANCEL_CALLBACK_DATA: Final[str] = "fsm:cancel"
CANCEL_BUTTON_TEXT: Final[str] = "🔴 Cancel"


def make_cancel_button(
    *,
    text: str = CANCEL_BUTTON_TEXT,
    callback_data: str = CANCEL_CALLBACK_DATA,
) -> Any:
    """Build a red inline Cancel button using style='danger' when supported by aiogram."""
    from aiogram.types import InlineKeyboardButton

    try:
        return InlineKeyboardButton(text=text, callback_data=callback_data, style=STYLE_RED)
    except TypeError:
        return InlineKeyboardButton(text=text, callback_data=callback_data)


def cancel_inline_keyboard(
    *,
    text: str = CANCEL_BUTTON_TEXT,
    callback_data: str = CANCEL_CALLBACK_DATA,
) -> Any:
    """Single-row inline keyboard containing the reusable red Cancel button."""
    from aiogram.types import InlineKeyboardMarkup

    return InlineKeyboardMarkup(
        inline_keyboard=[[make_cancel_button(text=text, callback_data=callback_data)]]
    )


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
