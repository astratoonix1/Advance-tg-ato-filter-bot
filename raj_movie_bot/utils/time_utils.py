# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""UTC-safe datetime, uptime, and duration formatting utilities."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

IST_TZ = ZoneInfo("Asia/Kolkata")


def ist_now() -> datetime:
    """Return timezone-aware current Asia/Kolkata (IST) datetime."""
    return datetime.now(IST_TZ)


def utc_now() -> datetime:
    """Return timezone-aware current UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Ensure a datetime loaded from MongoDB is timezone-aware UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_datetime(dt: datetime | None, fmt: str = "%Y-%m-%d %H:%M UTC") -> str:
    """Format a datetime safely in UTC."""
    aware = ensure_utc(dt)
    if aware is None:
        return "N/A"
    return aware.strftime(fmt)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def format_uptime(started_at: datetime, now: datetime | None = None) -> str:
    """Format bot uptime as concise human-readable duration."""
    current = ensure_utc(now) or utc_now()
    start = ensure_utc(started_at) or current
    seconds = max(0, int((current - start).total_seconds()))
    return format_duration(seconds)


def format_duration(total_seconds: int) -> str:
    """Format seconds into days, hours, minutes, seconds."""
    remaining = max(0, int(total_seconds))
    days, remaining = divmod(remaining, 86400)
    hours, remaining = divmod(remaining, 3600)
    minutes, seconds = divmod(remaining, 60)
    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    if minutes or hours or days:
        parts.append(f"{minutes}m")
    parts.append(f"{seconds}s")
    return " ".join(parts)


def today_key(now: datetime | None = None) -> str:
    """Return YYYY-MM-DD key in Asia/Kolkata (IST) for daily quotas (resets 12:00 AM IST)."""
    current = ensure_utc(now) or utc_now()
    return current.astimezone(IST_TZ).strftime("%Y-%m-%d")


def month_key(now: datetime | None = None) -> str:
    """Return YYYY-MM key for monthly statistics."""
    return (ensure_utc(now) or utc_now()).strftime("%Y-%m")

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
