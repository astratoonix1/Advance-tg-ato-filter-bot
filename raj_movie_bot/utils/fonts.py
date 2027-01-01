# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unicode stylish font converter powering /start greeting and Font Style generator."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, Callable, Sequence

logger = logging.getLogger(__name__)

_ASCII_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_ASCII_LOWER = "abcdefghijklmnopqrstuvwxyz"
_ASCII_DIGITS = "0123456789"


def _make_range_table(
    upper_start: int | None = None,
    lower_start: int | None = None,
    digit_start: int | None = None,
    *,
    overrides: dict[str, str] | None = None,
) -> dict[int, str]:
    table: dict[int, str] = {}
    if upper_start is not None:
        for i, ch in enumerate(_ASCII_UPPER):
            table[ord(ch)] = chr(upper_start + i)
    if lower_start is not None:
        for i, ch in enumerate(_ASCII_LOWER):
            table[ord(ch)] = chr(lower_start + i)
    if digit_start is not None:
        for i, ch in enumerate(_ASCII_DIGITS):
            table[ord(ch)] = chr(digit_start + i)
    if overrides:
        for k, v in overrides.items():
            table[ord(k)] = v
    return table


def _make_seq_table(
    upper_seq: str | None = None,
    lower_seq: str | None = None,
    digit_seq: str | None = None,
) -> dict[int, str]:
    table: dict[int, str] = {}
    if upper_seq:
        for src, dst in zip(_ASCII_UPPER, upper_seq):
            table[ord(src)] = dst
    if lower_seq:
        for src, dst in zip(_ASCII_LOWER, lower_seq):
            table[ord(src)] = dst
    if digit_seq:
        for src, dst in zip(_ASCII_DIGITS, digit_seq):
            table[ord(src)] = dst
    return table


_BOLD_SERIF_TABLE = _make_range_table(0x1D400, 0x1D41A, 0x1D7CE)
_BOLD_SANS_TABLE = _make_range_table(0x1D5D4, 0x1D5EE, 0x1D7EC)
_ITALIC_SERIF_TABLE = _make_range_table(0x1D434, 0x1D44E, overrides={"h": "ℎ"})
_BOLD_ITALIC_TABLE = _make_range_table(0x1D468, 0x1D482)
_SCRIPT_TABLE = _make_range_table(
    0x1D49C,
    0x1D4B6,
    overrides={
        "B": "ℬ",
        "E": "ℰ",
        "F": "ℱ",
        "H": "ℋ",
        "I": "ℐ",
        "L": "ℒ",
        "M": "ℳ",
        "R": "ℛ",
        "e": "ℯ",
        "g": "ℊ",
        "o": "ℴ",
    },
)
_BOLD_SCRIPT_TABLE = _make_range_table(0x1D4D0, 0x1D4EA)
_SMALL_CAPS_SEQ = "ᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢ"
_SMALL_CAPS_TABLE = _make_seq_table(upper_seq=_SMALL_CAPS_SEQ, lower_seq=_SMALL_CAPS_SEQ)
_DOUBLE_STRUCK_TABLE = _make_range_table(
    0x1D538,
    0x1D552,
    0x1D7D8,
    overrides={
        "C": "ℂ",
        "H": "ℍ",
        "N": "ℕ",
        "P": "ℙ",
        "Q": "ℚ",
        "R": "ℝ",
        "Z": "ℤ",
    },
)
_FRAKTUR_TABLE = _make_range_table(
    0x1D504,
    0x1D51E,
    overrides={
        "C": "ℭ",
        "H": "ℌ",
        "I": "ℑ",
        "R": "ℜ",
        "Z": "ℨ",
    },
)
_BOLD_FRAKTUR_TABLE = _make_range_table(0x1D56C, 0x1D586)
_MONOSPACE_TABLE = _make_range_table(0x1D670, 0x1D68A, 0x1D7F6)
_CIRCLED_TABLE = _make_seq_table(
    upper_seq="ⒶⒷⒸⒹⒺⒻⒼⒽⒾⒿⓀⓁⓂⓃⓄⓅⓆⓇⓈⓉⓊⓋⓌⓍⓎⓏ",
    lower_seq="ⓐⓑⓒⓓⓔⓕⓖⓗⓘⓙⓚⓛⓜⓝⓞⓟⓠⓡⓢⓣⓤⓥⓦⓧⓨⓩ",
    digit_seq="⓪①②③④⑤⑥⑦⑧⑨",
)
_SQUARED_SEQ = "🄰🄱🄲🄳🄴🄵🄶🄷🄸🄹🄺🄻🄼🄽🄾🄿🅀🅁🅂🅃🅄🅅🅆🅇🅈🅉"
_SQUARED_TABLE = _make_seq_table(upper_seq=_SQUARED_SEQ, lower_seq=_SQUARED_SEQ)
_FULLWIDTH_TABLE = _make_range_table(0xFF21, 0xFF41, 0xFF10)

FONT_STYLES: tuple[tuple[str, dict[int, str]], ...] = (
    ("Bold Serif", _BOLD_SERIF_TABLE),
    ("Bold Sans", _BOLD_SANS_TABLE),
    ("Italic Serif", _ITALIC_SERIF_TABLE),
    ("Bold Italic", _BOLD_ITALIC_TABLE),
    ("Script / Cursive", _SCRIPT_TABLE),
    ("Bold Script", _BOLD_SCRIPT_TABLE),
    ("Small Caps", _SMALL_CAPS_TABLE),
    ("Double-Struck", _DOUBLE_STRUCK_TABLE),
    ("Fraktur / Gothic", _FRAKTUR_TABLE),
    ("Bold Fraktur", _BOLD_FRAKTUR_TABLE),
    ("Monospace", _MONOSPACE_TABLE),
    ("Bubble / Circled", _CIRCLED_TABLE),
    ("Squared", _SQUARED_TABLE),
    ("Wide / Fullwidth", _FULLWIDTH_TABLE),
)

_FONT_STYLE_MAP: dict[str, dict[int, str]] = {label: table for label, table in FONT_STYLES}
FONT_STYLE_NAMES: tuple[str, ...] = tuple(label for label, _ in FONT_STYLES)
COMPACT_ANIMATION_STYLES: tuple[str, ...] = ("Bold Italic", "Monospace", "Bold Sans")
# Starts away from Bold Sans (default rendered header style) so the very first 5s tick is unmistakable.
SHOWCASE_ANIMATION_STYLES: tuple[str, ...] = (
    "Bold Italic",
    "Monospace",
    "Double-Struck",
    "Script / Cursive",
    "Bold Script",
    "Small Caps",
    "Fraktur / Gothic",
    "Bold Fraktur",
    "Bubble / Circled",
    "Squared",
    "Wide / Fullwidth",
    "Italic Serif",
    "Bold Serif",
    "Bold Sans",
)

_REVERSE_UNICODE_TO_ASCII: dict[int, str] = {}
for _style_label, _tbl in FONT_STYLES:
    for _src_ord, _dst_char in _tbl.items():
        _dst_ord = ord(_dst_char)
        if _dst_ord > 127 and _dst_ord not in _REVERSE_UNICODE_TO_ASCII:
            _REVERSE_UNICODE_TO_ASCII[_dst_ord] = chr(_src_ord)

_HTML_TAG_OR_ENTITY_RE = re.compile(r"(<[^>]+>|&[a-zA-Z0-9#]+;)")
ACTIVE_ANIMATION_TASKS: dict[tuple[int, int], asyncio.Task[None]] = {}
_ACTIVE_FONT_TASKS = ACTIVE_ANIMATION_TASKS
_BACKGROUND_FONT_TASKS: set[asyncio.Task[None]] = set()

UI_DIVIDER = "━━━━━━━━━━━━━━━━"


def to_bold_serif(text: str) -> str:
    """Convert ASCII letters and digits to Unicode Bold Serif, leaving all other characters intact."""
    return (text or "").translate(_BOLD_SERIF_TABLE)


def to_bold_sans(text: str) -> str:
    """Convert ASCII letters and digits to Unicode Bold Sans, leaving all other characters intact."""
    return (text or "").translate(_BOLD_SANS_TABLE)


def to_font_style(text: str, style_label: str) -> str:
    """Convert ASCII letters/digits (or already-styled Unicode font letters) into the named style."""
    table = _FONT_STYLE_MAP.get(style_label)
    if not table:
        return text or ""
    normalized = (text or "").translate(_REVERSE_UNICODE_TO_ASCII)
    return normalized.translate(table)


def _style_html_segment(html_text: str, table: dict[int, str]) -> str:
    """Restyle text nodes in an HTML fragment without altering tags, entities, or non-Latin scripts."""
    parts = _HTML_TAG_OR_ENTITY_RE.split(html_text)
    out: list[str] = []
    for part in parts:
        if not part:
            continue
        if _HTML_TAG_OR_ENTITY_RE.fullmatch(part):
            out.append(part)
        else:
            out.append(part.translate(_REVERSE_UNICODE_TO_ASCII).translate(table))
    return "".join(out)


def swap_text_font_style(
    text: str,
    style_label: str,
    *,
    header_only: bool = True,
    target_line_contains: str | None = None,
) -> str:
    """Swap Unicode font style on the header line, a matching line, or the entire HTML message."""
    table = _FONT_STYLE_MAP.get(style_label)
    if not table or not text:
        return text or ""
    if target_line_contains:
        lines = text.split("\n")
        for idx, line in enumerate(lines):
            if target_line_contains in line:
                lines[idx] = _style_html_segment(line, table)
                return "\n".join(lines)
    if header_only and "\n" in text:
        first_line, rest = text.split("\n", 1)
        return f"{_style_html_segment(first_line, table)}\n{rest}"
    return _style_html_segment(text, table)


def ui_header(emoji: str, title: str, divider: str = UI_DIVIDER) -> str:
    """Build a uniform bold emoji + Bold Sans title header with clean divider."""
    clean_emoji = (emoji or "").strip()
    styled_title = to_bold_sans((title or "").strip().upper())
    lead = f"{clean_emoji} " if clean_emoji else ""
    return f"<b>{lead}{styled_title}</b>\n{divider}"


def convert_all_fonts(text: str) -> list[tuple[str, str]]:
    """Return list of (style_label, converted_text) across 14 stylish Unicode fonts."""
    raw = str(text or "")
    return [(label, raw.translate(table)) for label, table in FONT_STYLES]


def cancel_font_animation(chat_id: int, message_id: int) -> bool:
    """Cancel any live font-style animation task running for (chat_id, message_id)."""
    key = (int(chat_id or 0), int(message_id or 0))
    task = ACTIVE_ANIMATION_TASKS.pop(key, None)
    if task is not None and not task.done():
        task.cancel()
        return True
    return False


cancel_font_cycle = cancel_font_animation


def has_font_cycle(chat_id: int, message_id: int) -> bool:
    """Return True if a live font-style animation task is running for (chat_id, message_id)."""
    key = (int(chat_id or 0), int(message_id or 0))
    task = ACTIVE_ANIMATION_TASKS.get(key)
    return task is not None and not task.done()


async def animate_font_cycle(
    bot: Any,
    chat_id: int,
    message_id: int,
    *,
    base_text: str,
    reply_markup: Any | None = None,
    styles: Sequence[str] | None = None,
    interval_seconds: float = 5.0,
    max_cycles: int = 3,
    is_caption: bool = False,
    header_only: bool = True,
    render_fn: Callable[[str], str] | None = None,
) -> int:
    """Safely cycle a sent message's Unicode font style on a finite FloodWait-safe schedule.

    - Never loops infinitely: stops strictly after ``max_cycles`` edits (capped at 14 styles).
    - Always passes ``parse_mode='HTML'`` and ``reply_markup`` so tags & buttons stay intact.
    - Ignores ``MessageNotModified`` silently; logs all other Telegram errors at WARNING.
    - Returns the number of successful edits applied.
    """
    cid = int(chat_id or 0)
    mid = int(message_id or 0)
    if bot is None or cid == 0 or mid <= 0 or not base_text:
        return 0

    style_pool = tuple(s for s in (styles or SHOWCASE_ANIMATION_STYLES) if s in _FONT_STYLE_MAP)
    if not style_pool:
        return 0

    total_steps = max(0, min(int(max_cycles or 0), len(FONT_STYLE_NAMES)))
    if total_steps <= 0:
        return 0

    wait_s = max(0.0, float(interval_seconds))
    edit_fn = (
        getattr(bot, "edit_message_caption", None)
        if is_caption
        else getattr(bot, "edit_message_text", None)
    )
    if not callable(edit_fn):
        return 0

    try:
        from aiogram.exceptions import (
            TelegramBadRequest,
            TelegramForbiddenError,
            TelegramRetryAfter,
        )
    except ImportError:  # pragma: no cover - lightweight unit test fallback
        TelegramBadRequest = type("TelegramBadRequest", (Exception,), {})  # type: ignore[assignment,misc]
        TelegramForbiddenError = type("TelegramForbiddenError", (Exception,), {})  # type: ignore[assignment,misc]
        TelegramRetryAfter = type("TelegramRetryAfter", (Exception,), {})  # type: ignore[assignment,misc]

    edits_done = 0
    for step in range(total_steps):
        if wait_s > 0:
            await asyncio.sleep(wait_s)

        style_label = style_pool[step % len(style_pool)]
        new_text = (
            render_fn(style_label)
            if callable(render_fn)
            else swap_text_font_style(base_text, style_label, header_only=header_only)
        )
        if is_caption:
            new_text = new_text[:1024]

        try:
            if is_caption:
                await edit_fn(
                    chat_id=cid,
                    message_id=mid,
                    caption=new_text,
                    parse_mode="HTML",
                    reply_markup=reply_markup,
                )
            else:
                await edit_fn(
                    chat_id=cid,
                    message_id=mid,
                    text=new_text,
                    parse_mode="HTML",
                    reply_markup=reply_markup,
                )
            edits_done += 1
        except asyncio.CancelledError:
            raise
        except TelegramRetryAfter as exc:
            retry_after = float(getattr(exc, "retry_after", 5.0) or 5.0)
            logger.warning(
                "Font animation rate-limited for %.1fs (chat=%s msg=%s style=%s).",
                retry_after,
                cid,
                mid,
                style_label,
            )
            await asyncio.sleep(min(max(0.1, retry_after), 30.0))
        except TelegramForbiddenError as exc:
            logger.warning(
                "Font animation stopped: forbidden (chat=%s msg=%s): %s",
                cid,
                mid,
                exc,
            )
            break
        except TelegramBadRequest as exc:
            err_msg = str(exc).lower()
            if "message is not modified" in err_msg:
                continue
            if any(
                token in err_msg
                for token in (
                    "message to edit not found",
                    "message can't be edited",
                    "chat not found",
                    "message identifier is not specified",
                )
            ):
                logger.warning(
                    "Font animation stopped: %s (chat=%s msg=%s style=%s).",
                    exc,
                    cid,
                    mid,
                    style_label,
                )
                break
            logger.warning(
                "Font animation stopped on BadRequest (chat=%s msg=%s style=%s): %s",
                cid,
                mid,
                style_label,
                exc,
            )
            break
        except Exception as exc:
            err_msg = str(exc).lower()
            if "message is not modified" in err_msg:
                continue
            if "retry after" in err_msg:
                retry_val = float(getattr(exc, "retry_after", 5.0) or 5.0)
                logger.warning(
                    "Font animation retry-after %.1fs (chat=%s msg=%s style=%s): %s",
                    retry_val,
                    cid,
                    mid,
                    style_label,
                    exc,
                )
                await asyncio.sleep(min(max(0.1, retry_val), 30.0))
                continue
            if any(
                token in err_msg
                for token in ("message to edit not found", "message can't be edited", "chat not found")
            ):
                logger.warning(
                    "Font animation stopped (chat=%s msg=%s style=%s): %s",
                    cid,
                    mid,
                    style_label,
                    exc,
                )
                break
            logger.warning(
                "Font animation stopped unexpectedly (%s: %s) chat=%s msg=%s style=%s",
                type(exc).__name__,
                exc,
                cid,
                mid,
                style_label,
            )
            break

    return edits_done


def start_font_cycle(
    bot: Any,
    chat_id: int,
    message_id: int,
    *,
    base_text: str,
    reply_markup: Any | None = None,
    styles: Sequence[str] | None = None,
    interval_seconds: float = 5.0,
    max_cycles: int = len(SHOWCASE_ANIMATION_STYLES),
    is_caption: bool = False,
    header_only: bool = True,
    render_fn: Callable[[str], str] | None = None,
) -> asyncio.Task[None] | None:
    """Spawn a managed background font-style animation task for (chat_id, message_id).

    Replaces/cancels any prior animation on the same message and cleans up automatically on exit.
    """
    cid = int(chat_id or 0)
    mid = int(message_id or 0)
    if bot is None or cid == 0 or mid <= 0 or not base_text:
        return None
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return None

    key = (cid, mid)
    old_task = ACTIVE_ANIMATION_TASKS.pop(key, None)
    if old_task is not None and not old_task.done():
        old_task.cancel()

    async def _runner() -> None:
        current = asyncio.current_task()
        try:
            await animate_font_cycle(
                bot,
                cid,
                mid,
                base_text=base_text,
                reply_markup=reply_markup,
                styles=styles,
                interval_seconds=interval_seconds,
                max_cycles=max_cycles,
                is_caption=is_caption,
                header_only=header_only,
                render_fn=render_fn,
            )
        except asyncio.CancelledError:
            raise
        finally:
            if ACTIVE_ANIMATION_TASKS.get(key) is current:
                ACTIVE_ANIMATION_TASKS.pop(key, None)

    task = loop.create_task(_runner())
    ACTIVE_ANIMATION_TASKS[key] = task
    _BACKGROUND_FONT_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_FONT_TASKS.discard)
    return task


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
