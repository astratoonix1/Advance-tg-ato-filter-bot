# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Runtime Protect Content policy synced with MongoDB runtime_flags.protect_content."""

from __future__ import annotations

from typing import Any

_CURRENT_PROTECT_CONTENT: bool = False


def get_protect_content_enabled() -> bool:
    """Return active in-process Protect Content flag."""
    return _CURRENT_PROTECT_CONTENT


def set_protect_content_enabled(enabled: Any) -> bool:
    """Update active in-process Protect Content flag and return normalized bool."""
    global _CURRENT_PROTECT_CONTENT
    _CURRENT_PROTECT_CONTENT = bool(enabled)
    return _CURRENT_PROTECT_CONTENT


async def sync_protect_content_enabled(repos: Any, cache: Any = None, *, ttl: int = 60) -> bool:
    """Sync protect_content flag from cache-backed runtime_flags (fails soft to current state)."""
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
        return set_protect_content_enabled(flags.get("protect_content", False))
    except Exception:
        return get_protect_content_enabled()


def _supports_protect_content(method: Any) -> bool:
    """Return True if an outgoing Aiogram Bot API method supports protect_content."""
    model_fields = getattr(type(method), "model_fields", None)
    if isinstance(model_fields, dict):
        return "protect_content" in model_fields
    return hasattr(method, "protect_content")


def apply_protect_content(method: Any, enabled: bool | None = None) -> Any:
    """Apply protect_content=True to outgoing Telegram methods when enabled."""
    effective = get_protect_content_enabled() if enabled is None else bool(enabled)
    if not effective or method is None or not _supports_protect_content(method):
        return method
    if getattr(method, "protect_content", None) is True:
        return method
    if hasattr(method, "model_copy"):
        return method.model_copy(update={"protect_content": True})
    try:
        setattr(method, "protect_content", True)
    except Exception:
        pass
    return method


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
