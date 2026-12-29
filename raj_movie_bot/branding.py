# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Canonical runtime branding derived from core.remote_guard (no hardcoded handle literals)."""

from __future__ import annotations

from pathlib import Path

from core.remote_guard import assemble_creator_handle, build_telegram_url

DEVELOPER_NAME = "Raj Dev"
DEVELOPER_HANDLE = assemble_creator_handle()
DEVELOPER_USERNAME = f"@{DEVELOPER_HANDLE}"
DEVELOPER_URL = build_telegram_url(DEVELOPER_HANDLE)
DEVELOPER_CREDIT = f"{DEVELOPER_NAME} ({DEVELOPER_USERNAME})"
DEVELOPER_HTML_LINK = f'<a href="{DEVELOPER_URL}">{DEVELOPER_USERNAME}</a>'
CREDIT_FOOTER = f"© Creator: {DEVELOPER_NAME} ({DEVELOPER_HTML_LINK})"

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
BANNER_PHOTO_PATH = ASSETS_DIR / "banner.jpg"
DEVELOPER_PHOTO_PATH = ASSETS_DIR / "developer_profile.jpg"
DEVELOPER_ALT_PHOTO_PATH = ASSETS_DIR / "developer.jpg"

__author__ = DEVELOPER_USERNAME
__creator_url__ = DEVELOPER_URL


def banner_photo_exists() -> bool:
    """Return True if the local fallback /start banner image is present."""
    return BANNER_PHOTO_PATH.is_file() and BANNER_PHOTO_PATH.stat().st_size > 0


def resolve_developer_photo_path() -> Path | None:
    """Return the first existing developer photo path (developer.jpg or developer_profile.jpg)."""
    for candidate in (DEVELOPER_ALT_PHOTO_PATH, DEVELOPER_PHOTO_PATH):
        if candidate.is_file() and candidate.stat().st_size > 0:
            return candidate
    return None


def developer_photo_exists() -> bool:
    """Return True if a bundled developer profile photo is present on disk."""
    return resolve_developer_photo_path() is not None


def ensure_developer_credit(text: str) -> str:
    """Append the assembled creator credit line if not already present."""
    if DEVELOPER_HANDLE in (text or "").lower():
        return text
    return f"{text.rstrip()}\n\n{CREDIT_FOOTER}"

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
