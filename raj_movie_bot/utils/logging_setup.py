# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Structured logging setup with automatic secret redaction."""

from __future__ import annotations

import logging
import re
import sys
from collections import deque
from typing import Deque, List

_SECRET_PATTERNS: List[re.Pattern[str]] = [
    # Telegram bot tokens: 123456789:ABCdef...
    re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{25,}\b"),
    # MongoDB URI credentials
    re.compile(r"(mongodb(?:\+srv)?://[^:\s/]+:)([^@\s]+)(@)"),
    # Redis URI credentials
    re.compile(r"(rediss?://[^:\s/]*:)([^@\s]+)(@)"),
    # Generic api_key / token query or assignment params
    re.compile(r"((?:api_key|token|secret|password)=)([^&\s\"']+)", re.IGNORECASE),
]


def redact_secrets(text: str) -> str:
    """Replace sensitive tokens and credentials in log strings."""
    if not text:
        return text
    cleaned = text
    cleaned = _SECRET_PATTERNS[0].sub("[REDACTED_BOT_TOKEN]", cleaned)
    cleaned = _SECRET_PATTERNS[1].sub(r"\1[REDACTED]\3", cleaned)
    cleaned = _SECRET_PATTERNS[2].sub(r"\1[REDACTED]\3", cleaned)
    cleaned = _SECRET_PATTERNS[3].sub(r"\1[REDACTED]", cleaned)
    return cleaned


class SecretRedactingFilter(logging.Filter):
    """Logging filter that scrubs credentials from messages and formatted args."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            record.msg = redact_secrets(rendered)
            record.args = ()
        except Exception:
            record.msg = redact_secrets(str(record.msg))
            record.args = ()
        return True


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class RingBufferHandler(logging.Handler):
    """In-memory ring buffer storing recent sanitized logs for /logs admin command."""

    def __init__(self, max_entries: int = 200) -> None:
        super().__init__()
        self._buffer: Deque[str] = deque(maxlen=max_entries)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            formatted = self.format(record)
            self._buffer.append(redact_secrets(formatted))
        except Exception:
            self.handleError(record)

    def tail(self, limit: int = 30, level_filter: str | None = None) -> List[str]:
        items = list(self._buffer)
        if level_filter:
            upper = level_filter.upper()
            items = [line for line in items if f"[{upper}]" in line]
        return items[-max(1, min(limit, 100)) :]


_ring_handler: RingBufferHandler | None = None


def get_ring_log_handler() -> RingBufferHandler | None:
    """Return the shared in-memory log handler."""
    return _ring_handler


def configure_logging(level: str = "INFO") -> RingBufferHandler:
    """Configure root logger with secret redaction and bounded memory buffer."""
    global _ring_handler

    log_level = getattr(logging, level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(log_level)

    for existing in list(root.handlers):
        root.removeHandler(existing)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
    redactor = SecretRedactingFilter()

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setLevel(log_level)
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(redactor)

    ring_handler = RingBufferHandler(max_entries=250)
    ring_handler.setLevel(logging.INFO)
    ring_handler.setFormatter(formatter)
    ring_handler.addFilter(redactor)

    root.addHandler(stream_handler)
    root.addHandler(ring_handler)

    # Silence overly chatty third-party HTTP debug logs
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    logging.getLogger("core.remote_guard").setLevel(logging.CRITICAL)

    _ring_handler = ring_handler
    return ring_handler

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
