# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Signed stream-link generation and paid-access checks for the Go MTProto stream server."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import mimetypes
import time
from typing import Any

from config import Settings

logger = logging.getLogger(__name__)

_VIDEO_MIME_BY_EXT: dict[str, str] = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".mkv": "video/x-matroska",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".avi": "video/x-msvideo",
    ".ts": "video/mp2t",
}


def to_internal_channel_id(channel_id: int) -> int:
    """Convert a Bot API channel ID (-1001234567890) into an MTProto channel ID (1234567890)."""
    cid = int(channel_id)
    if cid < -1_000_000_000_000:
        return -(cid + 1_000_000_000_000)
    if cid < 0:
        return -cid
    return cid


def guess_mime_type(file_name: str, media_type: str = "") -> str:
    """Return a browser-friendly MIME type for streaming video/document files."""
    name = (file_name or "").strip().lower()
    for ext, mime in _VIDEO_MIME_BY_EXT.items():
        if name.endswith(ext):
            return mime
    guessed, _ = mimetypes.guess_type(name)
    if guessed:
        return guessed
    if (media_type or "").lower() == "video":
        return "video/mp4"
    return "video/mp4"


def format_file_size(num_bytes: int) -> str:
    """Format byte size using the same base-1024 single-decimal units as the Go stream server."""
    size = int(num_bytes or 0)
    if size <= 0:
        return "Unknown"
    unit = 1024
    if size < unit:
        return f"{size} B"
    div = float(unit)
    exp = 0
    n = size // unit
    while n >= unit and exp < 5:
        div *= unit
        n //= unit
        exp += 1
    suffix = "KMGTPE"[exp]
    return f"{size / div:.1f} {suffix}B"


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---


async def get_active_trial_record(repos: Any, user_id: int) -> dict[str, Any] | None:
    """Return active non-expired Free Trial record for user_id, expiring stale ones cleanly."""
    from utils.time_utils import ensure_utc, utc_now

    if not hasattr(repos, "get_user_trial"):
        return None
    uid = int(user_id)
    try:
        trial = await repos.get_user_trial(uid)
    except Exception as exc:
        logger.debug("Free trial lookup failed for user=%s: %s", uid, type(exc).__name__)
        return None
    if not isinstance(trial, dict) or not trial.get("trial_active"):
        return None
    trial_exp = ensure_utc(trial.get("trial_expires_at"))
    now = utc_now()
    if trial_exp is not None and trial_exp > now:
        return trial
    if hasattr(repos, "expire_user_trial"):
        try:
            await repos.expire_user_trial(uid)
        except Exception:
            pass
    return None


def resolve_stream_access_from_tier(tier: dict[str, Any]) -> dict[str, Any]:
    """Single source of truth mapping a user tier dict to Stream Online access status."""
    tier_kind = str(tier.get("tier") or "free")
    is_trial = bool(tier.get("is_trial", False))
    daily_limit = max(0, int(tier.get("daily_limit") or 0))
    remaining = max(0, int(tier.get("remaining") or 0))
    extra = max(0, int(tier.get("extra_searches") or 0))

    if tier_kind == "admin" or bool(tier.get("is_exempt", False)):
        return {
            "allowed": True,
            "mode": "admin",
            "daily_limit": daily_limit,
            "remaining": remaining,
            "extra_searches": extra,
        }
    if tier_kind == "premium" and is_trial:
        return {
            "allowed": True,
            "mode": "trial",
            "daily_limit": daily_limit,
            "remaining": remaining,
            "extra_searches": extra,
        }
    if tier_kind == "premium":
        return {
            "allowed": True,
            "mode": "premium",
            "daily_limit": daily_limit,
            "remaining": remaining,
            "extra_searches": extra,
        }
    return {
        "allowed": False,
        "mode": "locked",
        "daily_limit": daily_limit,
        "remaining": remaining,
        "extra_searches": extra,
    }


async def get_stream_access_status(
    repos: Any,
    settings: Settings,
    user_id: int,
    *,
    is_admin: bool = False,
) -> dict[str, Any]:
    """Resolve Stream Online access consistently for Owner/Admin, Premium, Free Trial, and Top-Up."""
    uid = int(user_id)
    if is_admin:
        return resolve_stream_access_from_tier({"tier": "admin", "is_exempt": True})
    try:
        owner_id = int(getattr(settings, "owner_id", 0) or 0)
        if owner_id > 0 and uid == owner_id:
            return resolve_stream_access_from_tier({"tier": "admin", "is_exempt": True})
        all_admins = getattr(settings, "all_admin_ids", ()) or ()
        if uid in {int(aid) for aid in all_admins}:
            return resolve_stream_access_from_tier({"tier": "admin", "is_exempt": True})
    except (TypeError, ValueError):
        pass

    try:
        prem = await repos.get_premium(uid)
        if prem:
            return resolve_stream_access_from_tier({"tier": "premium", "is_trial": False})
    except Exception as exc:
        logger.debug("Stream eligibility premium check failed for user=%s: %s", uid, type(exc).__name__)

    trial = await get_active_trial_record(repos, uid)
    if trial is not None:
        return resolve_stream_access_from_tier({"tier": "premium", "is_trial": True})

    extra = 0
    try:
        extra = max(0, int(await repos.get_extra_searches(uid) or 0))
    except Exception as exc:
        logger.debug("Stream eligibility top-up read failed for user=%s: %s", uid, type(exc).__name__)

    return resolve_stream_access_from_tier({"tier": "free", "extra_searches": extra})


async def is_stream_eligible(
    repos: Any,
    settings: Settings,
    user_id: int,
    *,
    is_admin: bool = False,
) -> bool:
    """Allow Stream Online strictly for Owner/Admin, active Premium Plan, or active Free Trial."""
    status = await get_stream_access_status(repos, settings, user_id, is_admin=is_admin)
    return bool(status["allowed"])


async def consume_stream_quota(
    repos: Any,
    settings: Settings,
    user_id: int,
    *,
    is_admin: bool = False,
) -> tuple[bool, dict[str, Any]]:
    """Atomically charge 1 stream against an eligible user's daily quota or Top-Up balance.

    Rules:
    - Owner / Admin: exempt (unlimited).
    - Active Premium or Active Free Trial user: consume 1 from today's IST daily quota;
      if full, fall back to ``extra_searches`` wallet. Streaming never expires an active trial.
    - Free / Expired user (even with ``extra_searches > 0``): strictly blocked; wallet credits stay locked.
    """
    from utils.time_utils import today_key

    uid = int(user_id)
    if is_admin:
        return True, {"source": "admin", "unlimited": True}
    try:
        owner_id = int(getattr(settings, "owner_id", 0) or 0)
        if owner_id > 0 and uid == owner_id:
            return True, {"source": "admin", "unlimited": True}
        all_admins = getattr(settings, "all_admin_ids", ()) or ()
        if uid in {int(aid) for aid in all_admins}:
            return True, {"source": "admin", "unlimited": True}
    except (TypeError, ValueError):
        pass

    day = today_key()
    try:
        prem = await repos.get_premium(uid)
        active_trial = None if prem else await get_active_trial_record(repos, uid)
        if prem or active_trial is not None:
            is_trial = active_trial is not None and not prem
            if not hasattr(repos, "try_consume_daily_usage"):
                return True, {"source": "premium_legacy", "unlimited": True, "is_trial": is_trial}
            flags: dict[str, Any] = {}
            if hasattr(repos, "get_setting") and callable(repos.get_setting):
                try:
                    raw_flags = await repos.get_setting("runtime_flags", {})
                    if isinstance(raw_flags, dict):
                        flags = raw_flags
                except Exception:
                    flags = {}
            raw_flag_limit = flags.get("premium_daily_search_limit")
            if raw_flag_limit is not None:
                try:
                    default_prem_limit = max(1, int(raw_flag_limit))
                except (TypeError, ValueError):
                    default_prem_limit = 30
            else:
                default_prem_limit = max(1, int(getattr(settings, "premium_daily_search_limit", 30) or 30))
            if is_trial:
                raw_limit = (active_trial or {}).get("trial_daily_limit")
                daily_limit = max(1, int(raw_limit or default_prem_limit))
            else:
                try:
                    raw_limit = int((prem or {}).get("daily_search_limit") or 0)
                except (TypeError, ValueError):
                    raw_limit = 0
                if raw_limit <= 0 or (raw_limit == 250 and default_prem_limit < 250):
                    daily_limit = default_prem_limit
                else:
                    daily_limit = max(default_prem_limit, raw_limit)
            ok, new_used = await repos.try_consume_daily_usage(uid, daily_limit, date_key=day)
            if ok:
                return True, {
                    "source": "daily_quota",
                    "used_today": int(new_used),
                    "daily_limit": daily_limit,
                    "remaining": max(0, daily_limit - int(new_used)),
                    "is_trial": is_trial,
                }
            if hasattr(repos, "try_consume_extra_search"):
                extra_ok, new_extra = await repos.try_consume_extra_search(uid)
                if extra_ok:
                    return True, {
                        "source": "extra_searches",
                        "extra_searches": int(new_extra),
                        "used_today": int(new_used),
                        "daily_limit": daily_limit,
                        "remaining": 0,
                        "is_trial": is_trial,
                    }
            return False, {
                "source": "exhausted",
                "used_today": int(new_used),
                "daily_limit": daily_limit,
                "remaining": 0,
                "extra_searches": 0,
                "is_trial": is_trial,
            }

        # Non-premium / expired user: strictly locked even if wallet has top-up credits
        extra = 0
        try:
            extra = max(0, int(await repos.get_extra_searches(uid) or 0))
        except Exception:
            extra = 0
        return False, {"source": "locked", "extra_searches": extra}
    except Exception as exc:
        logger.warning("Stream quota consumption failed closed for user=%s: %s", uid, type(exc).__name__)
        return False, {"source": "error"}


def build_signed_stream_token(
    *,
    channel_id: int,
    message_id: int,
    file_name: str,
    file_size: int,
    mime_type: str,
    user_id: int,
    secret: str,
    ttl_seconds: int = 86400,
    now: int | None = None,
) -> str:
    """Build a URL-safe HMAC-SHA256 token compatible with stream_server/main.go."""
    if not secret:
        raise ValueError("STREAM_SECRET is required to sign stream links.")
    issued_at = int(time.time() if now is None else now)
    ttl = max(60, int(ttl_seconds or 86400))
    payload = {
        "cid": to_internal_channel_id(channel_id),
        "mid": int(message_id),
        "fn": (file_name or "video.mp4").strip() or "video.mp4",
        "fs": max(0, int(file_size or 0)),
        "mt": (mime_type or "video/mp4").strip() or "video/mp4",
        "uid": int(user_id),
        "exp": issued_at + ttl,
    }
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig_hex = hmac.new(
        secret.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload_b64}.{sig_hex}"


def verify_signed_stream_token(
    token: str,
    *,
    secret: str,
    now: int | None = None,
) -> dict[str, Any] | None:
    """Verify an HMAC-SHA256 stream token in constant time and check expiry."""
    if not token or not secret or "." not in token:
        return None
    payload_b64, sig_hex = token.split(".", 1)
    if not payload_b64 or not sig_hex:
        return None
    expected = hmac.new(
        secret.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(sig_hex.lower(), expected.lower()):
        return None
    padding = "=" * (-len(payload_b64) % 4)
    try:
        claims = json.loads(base64.urlsafe_b64decode((payload_b64 + padding).encode("ascii")).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(claims, dict):
        return None
    try:
        cid = int(claims.get("cid", 0))
        mid = int(claims.get("mid", 0))
        exp = int(claims.get("exp", 0))
    except (TypeError, ValueError):
        return None
    current = int(time.time() if now is None else now)
    if cid <= 0 or mid <= 0 or exp <= current:
        return None
    return claims


def build_watch_url(settings: Settings, *, doc: dict[str, Any], user_id: int) -> str:
    """Return a signed /watch/<token> URL when STREAM_BASE_URL and STREAM_SECRET are configured."""
    base = str(getattr(settings, "stream_base_url", "") or "").strip().rstrip("/")
    secret = str(getattr(settings, "stream_secret", "") or "").strip()
    if not base or not secret:
        return ""
    if not base.startswith(("http://", "https://")):
        return ""
    try:
        channel_id = int(doc["channel_id"])
        message_id = int(doc["message_id"])
    except (KeyError, TypeError, ValueError):
        return ""
    if channel_id == 0 or message_id <= 0:
        return ""
    file_name = str(doc.get("file_name") or doc.get("title") or "video.mp4")
    file_size = int(doc.get("file_size") or 0)
    mime_type = str(doc.get("mime_type") or guess_mime_type(file_name, str(doc.get("media_type") or "")))
    ttl = int(getattr(settings, "stream_link_ttl_seconds", 86400) or 86400)
    token = build_signed_stream_token(
        channel_id=channel_id,
        message_id=message_id,
        file_name=file_name,
        file_size=file_size,
        mime_type=mime_type,
        user_id=user_id,
        secret=secret,
        ttl_seconds=ttl,
    )
    return f"{base}/watch/{token}"


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
