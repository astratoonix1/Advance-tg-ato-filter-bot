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


async def resolve_user_protect_content(
    repos: Any,
    user_id: int,
    cache: Any = None,
    *,
    ttl: int = 300,
) -> bool:
    """Return effective protect_content flag: ``global_protect_content or user_protect_content``.

    Defaults strictly to ``False`` for all existing/new users when neither global
    nor per-user protection is enabled.
    """
    global_on = get_protect_content_enabled()
    if global_on:
        return True
    uid = int(user_id or 0)
    if uid <= 0:
        return False

    cache_key = f"usrprot:{uid}"
    if cache is not None:
        get_json = getattr(cache, "get_json", None)
        if callable(get_json):
            try:
                cached = await get_json(cache_key)
                if isinstance(cached, dict) and isinstance(cached.get("enabled"), bool):
                    return bool(cached["enabled"])
                if isinstance(cached, bool):
                    return cached
            except Exception:
                pass

    user_on = False
    resolved = False
    if repos is not None:
        get_user_fn = getattr(repos, "get_user", None)
        if callable(get_user_fn):
            try:
                doc = await get_user_fn(uid)
                if isinstance(doc, dict):
                    user_on = bool(doc.get("protect_content", False))
                    resolved = True
            except Exception:
                pass
        if not resolved:
            getter = getattr(repos, "get_user_protect_content", None)
            if callable(getter):
                try:
                    val = await getter(uid)
                    if isinstance(val, bool):
                        user_on = val
                        resolved = True
                except Exception:
                    pass

    if resolved and cache is not None:
        set_json = getattr(cache, "set_json", None)
        if callable(set_json):
            try:
                await set_json(cache_key, {"enabled": user_on}, ttl=ttl)
            except TypeError:
                try:
                    await set_json(cache_key, {"enabled": user_on})
                except Exception:
                    pass
            except Exception:
                pass

    return bool(global_on or user_on)


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
