# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Canonical runtime branding derived from core.remote_guard (no hardcoded handle literals)."""

from __future__ import annotations

import random
from pathlib import Path
from typing import Sequence, TypeVar

from core.remote_guard import assemble_creator_handle, build_telegram_url

_T = TypeVar("_T")

DEVELOPER_NAME = "Raj Dev"
DEVELOPER_HANDLE = assemble_creator_handle()
DEVELOPER_USERNAME = f"@{DEVELOPER_HANDLE}"
DEVELOPER_URL = build_telegram_url(DEVELOPER_HANDLE)
DEVELOPER_CREDIT = f"{DEVELOPER_NAME} ({DEVELOPER_USERNAME})"
DEVELOPER_HTML_LINK = f'<a href="{DEVELOPER_URL}">{DEVELOPER_USERNAME}</a>'
CREDIT_FOOTER = f"© Creator: {DEVELOPER_NAME} ({DEVELOPER_HTML_LINK})"

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
BANNERS_DIR = ASSETS_DIR / "banners"
BANNER_FILES: tuple[Path, ...] = tuple(BANNERS_DIR / f"banner_{idx}.jpg" for idx in range(1, 6))
BANNER_PHOTO_PATH = ASSETS_DIR / "banner.jpg"
START_VIDEO_PATH = ASSETS_DIR / "rajdev.mp4"
DEVELOPER_PHOTO_PATH = ASSETS_DIR / "developer_profile.jpg"
DEVELOPER_ALT_PHOTO_PATH = ASSETS_DIR / "developer.jpg"

WELCOME_GIF_PATH = ASSETS_DIR / "welcome.gif"
WELCOME_PNG_PATH = ASSETS_DIR / "welcome.png"
WELCOME_FALLBACK_PATHS: tuple[Path, ...] = (
    WELCOME_GIF_PATH,
    WELCOME_PNG_PATH,
    BANNER_PHOTO_PATH,
)

__author__ = DEVELOPER_USERNAME
__creator_url__ = DEVELOPER_URL


def list_local_banner_paths() -> list[Path]:
    """Return existing non-empty rotating banner paths from assets/banners/ (fallback banner.jpg)."""
    banners = [p for p in BANNER_FILES if p.is_file() and p.stat().st_size > 0]
    if BANNERS_DIR.is_dir():
        for extra in sorted(BANNERS_DIR.iterdir()):
            if (
                extra.is_file()
                and extra.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
                and extra.stat().st_size > 0
                and extra not in banners
            ):
                banners.append(extra)
    if banners:
        return banners
    if banner_photo_exists():
        return [BANNER_PHOTO_PATH]
    return []


def select_rotating_banner(
    candidates: Sequence[_T],
    last_index: int | None = None,
    *,
    rng: random.Random | None = None,
) -> tuple[int, _T]:
    """Pick a banner index different from last_index whenever multiple candidates exist."""
    if not candidates:
        raise ValueError("Cannot select banner from empty candidates list.")
    if len(candidates) == 1:
        return 0, candidates[0]
    chooser = rng if rng is not None else random
    allowed = [idx for idx in range(len(candidates)) if idx != last_index]
    chosen_idx = chooser.choice(allowed)
    return chosen_idx, candidates[chosen_idx]


def banner_photo_exists() -> bool:
    """Return True if the local fallback /start banner image is present."""
    return BANNER_PHOTO_PATH.is_file() and BANNER_PHOTO_PATH.stat().st_size > 0


def resolve_developer_photo_path() -> Path | None:
    """Return the first existing developer photo path (developer.jpg or developer_profile.jpg)."""
    for candidate in (DEVELOPER_ALT_PHOTO_PATH, DEVELOPER_PHOTO_PATH):
        if candidate.is_file() and candidate.stat().st_size > 0:
            return candidate
    return None


def resolve_welcome_intro_path() -> Path | None:
    """Return the first existing non-empty local welcome intro asset (gif -> png -> banner.jpg)."""
    for candidate in WELCOME_FALLBACK_PATHS:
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
