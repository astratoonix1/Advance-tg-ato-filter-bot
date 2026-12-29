# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Centralized Telegram Bot API colorful button style tokens.

Telegram Bot API (aiogram>=3.25.0) officially supports three inline button
accent styles via InlineKeyboardButton(..., style=...):
  - 'primary'  -> Blue accent
  - 'success'  -> Green accent
  - 'danger'   -> Red accent
"""

from __future__ import annotations

from typing import Final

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
