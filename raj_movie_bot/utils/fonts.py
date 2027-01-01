# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unicode stylish font converter powering /start greeting and Font Style generator."""

from __future__ import annotations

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


UI_DIVIDER = "━━━━━━━━━━━━━━━━"


def to_bold_serif(text: str) -> str:
    """Convert ASCII letters and digits to Unicode Bold Serif, leaving all other characters intact."""
    return (text or "").translate(_BOLD_SERIF_TABLE)


def to_bold_sans(text: str) -> str:
    """Convert ASCII letters and digits to Unicode Bold Sans, leaving all other characters intact."""
    return (text or "").translate(_BOLD_SANS_TABLE)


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


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
