# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Repeated missing-movie search tracker (15-min window) and 3-step escalation replies."""

from __future__ import annotations

import os
import re
import time
from typing import Sequence
from urllib.parse import quote_plus

from utils.security import escape_html

REPEATED_SEARCH_WINDOW_SECONDS = 900  # 15 minutes
_MAX_TRACKED_ENTRIES = 5000

_SEARCH_COUNTS: dict[tuple[int, str], tuple[int, float]] = {}
_ROAST_CURSOR: dict[int, int] = {}

REPEATED_SEARCH_ROASTS: tuple[str, ...] = (
    "Are bhai nahi mil raha hai to baar-baar kyun wahi copy-paste kar raha hai? 🙄",
    "Ek baar bola na database mein nahi hai, patience ka naam suna hai? 😤",
    "Kitni baar search karega bhai? Admin ko request bhej de ya Google pe dekh le, yahan magic nahi chalega! 🤪",
    "Same naam dubara bhejega to kya aasmaan se movie tapak padegi? Thoda sabar rakh! 😅",
    "Arre legend, database mein nahi hai abhi! Request bhej di na, ab thoda chill kar. 😎",
    "Bhai lagta hai tere keyboard ka paste button atak gaya hai — Google pe jaake check kar le! 😂",
)


def normalize_search_key(query: str) -> str:
    """Normalize query for per-user repeated search tracking."""
    return re.sub(r"\s+", " ", (query or "").lower().strip())[:120]


def clean_display_name(query: str) -> str:
    """Clean movie name for 1-tap copy <code> tag and Google search URL."""
    return re.sub(r"\s+", " ", (query or "").strip())[:120] or "Movie"


def build_google_search_url(query: str) -> str:
    """Build URL-encoded Google search link for a movie name."""
    cleaned = clean_display_name(query)
    return f"https://www.google.com/search?q={quote_plus(cleaned)}"


def _prune_expired(now: float) -> None:
    if len(_SEARCH_COUNTS) < _MAX_TRACKED_ENTRIES:
        return
    expired = [k for k, (_, ts) in _SEARCH_COUNTS.items() if (now - ts) > REPEATED_SEARCH_WINDOW_SECONDS]
    for k in expired:
        _SEARCH_COUNTS.pop(k, None)
    if len(_SEARCH_COUNTS) >= _MAX_TRACKED_ENTRIES:
        # Drop oldest half if still saturated
        sorted_keys = sorted(_SEARCH_COUNTS.items(), key=lambda kv: kv[1][1])
        for k, _ in sorted_keys[: len(sorted_keys) // 2]:
            _SEARCH_COUNTS.pop(k, None)


def record_missing_search(user_id: int, query: str, *, now: float | None = None) -> int:
    """Increment and return missing-search count for (user_id, query) within 15 minutes."""
    current = time.monotonic() if now is None else float(now)
    _prune_expired(current)
    key = (int(user_id), normalize_search_key(query))
    prev = _SEARCH_COUNTS.get(key)
    if prev is None or (current - prev[1]) > REPEATED_SEARCH_WINDOW_SECONDS:
        count = 1
    else:
        count = int(prev[0]) + 1
    _SEARCH_COUNTS[key] = (count, current)
    return count


def get_missing_search_count(user_id: int, query: str, *, now: float | None = None) -> int:
    """Return active missing-search count for (user_id, query) without incrementing."""
    current = time.monotonic() if now is None else float(now)
    key = (int(user_id), normalize_search_key(query))
    prev = _SEARCH_COUNTS.get(key)
    if prev is None or (current - prev[1]) > REPEATED_SEARCH_WINDOW_SECONDS:
        return 0
    return int(prev[0])


def reset_search_tracker() -> None:
    """Clear in-memory tracker state (used by unit tests)."""
    _SEARCH_COUNTS.clear()
    _ROAST_CURSOR.clear()


def parse_custom_roasts(raw: str | None) -> list[str]:
    """Split comma-separated Funny_dubed string, stripping outer whitespace and empty items."""
    return [msg.strip() for msg in (raw or "").split(",") if msg.strip()]


def pick_repeated_search_roast(user_id: int, *, funny_dubed: str | None = None) -> str:
    """Rotate cleanly through Funny_dubed custom roasts when set, else built-in default roasts."""
    raw = os.getenv("Funny_dubed", "") if funny_dubed is None else funny_dubed
    custom_list = parse_custom_roasts(raw)
    pool: Sequence[str] = custom_list if custom_list else REPEATED_SEARCH_ROASTS
    uid = int(user_id)
    idx = _ROAST_CURSOR.get(uid, 0) % len(pool)
    _ROAST_CURSOR[uid] = idx + 1
    return pool[idx]


def format_missing_movie_reply(
    user_id: int,
    query: str,
    attempt: int,
    *,
    funny_dubed: str | None = None,
) -> str:
    """Format 3-step reply for missing movie searches with 1-tap copy <code> tag."""
    cleaned = clean_display_name(query)
    safe_name = escape_html(cleaned)
    if attempt <= 1:
        return (
            "❌ Couldn't find your request in database. Tap the name below to copy and try searching again:\n"
            f"<code>{safe_name}</code>"
        )
    if attempt == 2:
        return (
            "⚠️ This movie is not in the database right now. You can send a request to the Admin!\n"
            f"<code>{safe_name}</code>"
        )
    roast = pick_repeated_search_roast(user_id, funny_dubed=funny_dubed)
    return f"{escape_html(roast)}\n<code>{safe_name}</code>"


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
