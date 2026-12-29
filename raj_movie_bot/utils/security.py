# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Security helpers for sanitization, validation, escaping, and secret masking."""

from __future__ import annotations

import html
import re
from pathlib import Path
from urllib.parse import urlparse

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_MULTI_SPACE_RE = re.compile(r"\s+")
_SAFE_REF_RE = re.compile(r"^[A-Za-z0-9._:@/-]{4,64}$")
_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def escape_html(value: object) -> str:
    """Safely escape user-supplied values for Telegram HTML parse mode."""
    return html.escape(str(value if value is not None else ""), quote=True)


def mask_secret(value: str, visible_chars: int = 4) -> str:
    """Mask a secret string so logs and admin displays never reveal credentials."""
    if not value:
        return "(not set)"
    if len(value) <= visible_chars * 2:
        return "*" * len(value)
    return f"{value[:visible_chars]}...{value[-visible_chars:]}"


def sanitize_query(raw: str, max_length: int = 120) -> str:
    """Strip control characters, collapse whitespace, and bound query length."""
    cleaned = _CONTROL_CHARS_RE.sub(" ", raw or "")
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned).strip()
    return cleaned[:max_length]


def sanitize_text_input(raw: str, max_length: int = 1000) -> str:
    """Clean free-form admin/user text while keeping newlines intact."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+", "", raw or "")
    return cleaned.strip()[:max_length]


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def validate_telegram_id(raw: str | int) -> int | None:
    """Parse and validate a Telegram numeric user or channel ID."""
    if isinstance(raw, int):
        return raw if raw != 0 and abs(raw) < 10**16 else None
    text = str(raw).strip()
    if not re.fullmatch(r"-?\d{5,16}", text):
        return None
    val = int(text)
    return val if val != 0 else None


def is_valid_url(url: str) -> bool:
    """Validate HTTP(S) URLs and Telegram invite links safely."""
    if not url:
        return False
    cleaned = url.strip()
    if cleaned.startswith("@") and re.fullmatch(r"@[A-Za-z][A-Za-z0-9_]{3,31}", cleaned):
        return True
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https"):
        return False
    if not parsed.netloc or "." not in parsed.netloc:
        return False
    return True


def normalize_tg_link(raw: str) -> str:
    """Convert @username to https://t.me/username or validate full URL."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return ""
    if cleaned.startswith("@"):
        return f"https://t.me/{cleaned.lstrip('@')}"
    if is_valid_url(cleaned):
        return cleaned
    return ""


def is_valid_payment_reference(ref: str) -> bool:
    """Ensure manual payment references match a clean alphanumeric format."""
    return bool(_SAFE_REF_RE.fullmatch((ref or "").strip()))


def safe_backup_path(base_dir: Path, filename: str) -> Path:
    """Prevent path traversal when accessing backup files."""
    if not _SAFE_FILENAME_RE.fullmatch(filename):
        raise ValueError("Invalid backup filename.")
    resolved_base = base_dir.resolve()
    target = (resolved_base / filename).resolve()
    if target.parent != resolved_base:
        raise ValueError("Backup path escapes allowed directory.")
    return target

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
