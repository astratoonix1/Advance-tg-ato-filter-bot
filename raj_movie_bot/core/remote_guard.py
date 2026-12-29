# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Two-layer identity, 10-part remote config verification, and attribution marker guard."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import logging
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable

from core._cache_profile import _HASH_SLOT, _IDX_STEP_F, _META_SALT, _QUEUE_PAD_E
from core._digest_vault import _ANCHOR_BIT, _BUCKET_ID, _PAGE_BIAS_I, _POOL_CAP_J, _ROUTE_DIGEST
from core._net_seed import _FMT_SEED, _FRAME_TICK_B, _NODE_TAG, _RETRY_BUCKET_A
from core._queue_matrix import _EDGE_REF, _IO_ALIGN_H, _LOG_TIER_G, _TRACE_VEC
from core._route_meta import _CACHE_SHIFT_D, _ROUTE_TOK, _SYNC_KEY, _SYNC_MOD_C
from core._sig_store import _HMAC_KEY_B64

logger = logging.getLogger(__name__)

_REQUIRED_CORE_FILES = ("bot.py", "core/remote_guard.py", "handlers/user/start.py")
_REQUIRED_MARKERS = ("# Original Creator & Author :", "[ATTRIBUTION NOTICE]")
_TG_SCHEME = "https://" + "t." + "me/"


@dataclass(frozen=True)
class RemoteCreatorConfig:
    """Verified remote metadata for the original creator."""

    owner: str
    movie_group: str
    update_channel: str
    support_group: str
    active: bool = True
    verified: bool = True


_CACHED_CONFIG: RemoteCreatorConfig | None = None


def assemble_creator_handle() -> str:
    """Assemble the 10-character creator handle from spaced ASCII integer constants."""
    codes = (
        _RETRY_BUCKET_A,
        _FRAME_TICK_B,
        _SYNC_MOD_C,
        _CACHE_SHIFT_D,
        _QUEUE_PAD_E,
        _IDX_STEP_F,
        _LOG_TIER_G,
        _IO_ALIGN_H,
        _PAGE_BIAS_I,
        _POOL_CAP_J,
    )
    return "".join(chr(code) for code in codes)


def build_telegram_url(handle_or_slug: str) -> str:
    """Construct a Telegram URL without embedding hardcoded handle literals."""
    slug = (handle_or_slug or "").strip().lstrip("@")
    if slug.startswith(("http://", "https://")):
        return slug
    return f"{_TG_SCHEME}{slug}" if slug else ""


def _url_chunks() -> tuple[str, ...]:
    return (
        _FMT_SEED,
        _NODE_TAG,
        _ROUTE_TOK,
        _SYNC_KEY,
        _META_SALT,
        _HASH_SLOT,
        _EDGE_REF,
        _TRACE_VEC,
        _BUCKET_ID,
        _ANCHOR_BIT,
    )


def reconstruct_remote_url(chunks: tuple[str, ...] | None = None) -> str:
    """Base64-decode each fragment, reverse the decoded text, and join 0 -> 9."""
    parts = chunks if chunks is not None else _url_chunks()
    if len(parts) != 10 or any(not isinstance(p, str) or not p.strip() for p in parts):
        raise ValueError("One or more remote route fragments are missing or empty.")

    assembled: list[str] = []
    for idx, chunk in enumerate(parts):
        try:
            decoded = base64.b64decode(chunk.strip().encode("ascii"), validate=True).decode("utf-8")
        except Exception as exc:
            raise ValueError(f"Remote route fragment {idx} is not valid Base64.") from exc
        assembled.append(decoded[::-1])
    return "".join(assembled)


def verify_url_digest(url: str, expected_digest: str | None = None) -> bool:
    """Compare SHA-256 hex digest of the reconstructed URL in constant time."""
    digest_target = (expected_digest if expected_digest is not None else _ROUTE_DIGEST).strip().lower()
    if not digest_target or digest_target.startswith("<paste_"):
        return False
    actual = hashlib.sha256(url.encode("utf-8")).hexdigest().lower()
    return hmac.compare_digest(actual, digest_target)


def verify_payload_signature(
    payload: dict[str, Any],
    *,
    secret_b64: str | None = None,
    expected_owner: str | None = None,
) -> tuple[bool, str, RemoteCreatorConfig | None]:
    """Validate active status, HMAC-SHA256 signature, and owner SHA-256 cross-check."""
    if not isinstance(payload, dict):
        return False, "Remote config payload must be a JSON object.", None

    if payload.get("active") is not True:
        return False, "Remote config is marked inactive.", None

    owner = str(payload.get("owner") or "").strip().lstrip("@")
    movie_group = str(payload.get("movie_group") or "").strip()
    update_channel = str(payload.get("update_channel") or "").strip()
    support_group = str(payload.get("support_group") or "").strip()
    sig = str(payload.get("sig") or "").strip().lower()

    if not sig:
        return False, "Missing signature ('sig') in remote config.", None

    raw_secret_b64 = (secret_b64 if secret_b64 is not None else _HMAC_KEY_B64).strip()
    if not raw_secret_b64 or raw_secret_b64.startswith("<PASTE_"):
        return False, "HMAC secret placeholder has not been configured.", None

    try:
        secret_bytes = base64.b64decode(raw_secret_b64.encode("ascii"), validate=True)
    except Exception:
        return False, "HMAC verification secret is not valid Base64.", None

    canonical = f"{owner}|{movie_group}|{update_channel}|{support_group}".encode("utf-8")
    expected_sig = hmac.new(secret_bytes, canonical, hashlib.sha256).hexdigest().lower()
    if not hmac.compare_digest(sig, expected_sig):
        return False, "HMAC-SHA256 signature verification failed.", None

    local_owner = (expected_owner if expected_owner is not None else assemble_creator_handle()).strip().lstrip("@")
    remote_hash = hashlib.sha256(owner.encode("utf-8")).hexdigest()
    local_hash = hashlib.sha256(local_owner.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(remote_hash, local_hash):
        return False, "Owner integrity mismatch against assembled creator handle.", None

    cfg = RemoteCreatorConfig(
        owner=owner,
        movie_group=movie_group,
        update_channel=update_channel,
        support_group=support_group,
        active=True,
        verified=True,
    )
    return True, "ok", cfg


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def verify_attribution_markers(repo_root: Path | None = None) -> tuple[bool, list[str]]:
    """Verify core files retain required creator attribution header markers."""
    base = repo_root if repo_root is not None else Path(__file__).resolve().parent.parent
    missing: list[str] = []
    for rel in _REQUIRED_CORE_FILES:
        path = base / rel
        if not path.is_file():
            missing.append(f"{rel} (missing file)")
            continue
        content = path.read_text(encoding="utf-8", errors="ignore")
        for marker in _REQUIRED_MARKERS:
            if marker not in content:
                missing.append(f"{rel} (missing {marker!r})")
    return len(missing) == 0, missing


def _fallback_config() -> RemoteCreatorConfig:
    handle = assemble_creator_handle()
    base_url = build_telegram_url(handle)
    return RemoteCreatorConfig(
        owner=handle,
        movie_group=base_url,
        update_channel=base_url,
        support_group=base_url,
        active=True,
        verified=False,
    )


def get_cached_creator_config() -> RemoteCreatorConfig:
    """Return cached verified remote config (or assembled handle fallback before fetch)."""
    return _CACHED_CONFIG if _CACHED_CONFIG is not None else _fallback_config()


def set_cached_creator_config(cfg: RemoteCreatorConfig) -> None:
    """Store verified config in memory (also used by unit tests)."""
    global _CACHED_CONFIG
    _CACHED_CONFIG = cfg


async def _fetch_remote_json(url: str, *, attempts: int = 3) -> dict[str, Any]:
    import httpx

    last_exc: Exception | None = None
    for idx in range(attempts):
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url)
                response.raise_for_status()
                return response.json()
        except Exception as exc:
            last_exc = exc
            if idx < attempts - 1:
                await asyncio.sleep(2**idx)
    raise RuntimeError(f"Failed to fetch remote config after {attempts} attempts: {last_exc}")


async def load_verified_remote_config(
    *,
    repo_root: Path | None = None,
    exit_on_failure: bool = True,
) -> RemoteCreatorConfig:
    """Run attribution marker check, reconstruct URL, verify digest/HMAC/owner, and cache."""
    ok_markers, missing_markers = verify_attribution_markers(repo_root)
    if not ok_markers:
        logger.critical("Fatal attribution error — missing markers: %s", ", ".join(missing_markers))
        if exit_on_failure:
            sys.exit(1)
        raise RuntimeError(f"Missing attribution markers: {missing_markers}")

    try:
        url = reconstruct_remote_url()
    except ValueError as exc:
        logger.critical("Fatal remote route error: %s", exc)
        if exit_on_failure:
            sys.exit(1)
        raise

    if not verify_url_digest(url):
        logger.critical("Fatal remote route digest mismatch — refusing to start.")
        if exit_on_failure:
            sys.exit(1)
        raise RuntimeError("Remote config URL SHA-256 digest mismatch.")

    try:
        payload = await _fetch_remote_json(url, attempts=3)
    except Exception as exc:
        logger.critical("Fatal remote config fetch error: %s", exc)
        if exit_on_failure:
            sys.exit(1)
        raise

    valid, reason, cfg = verify_payload_signature(payload)
    if not valid or cfg is None:
        logger.critical("Fatal remote integrity verification failed: %s", reason)
        if exit_on_failure:
            sys.exit(1)
        raise RuntimeError(reason)

    set_cached_creator_config(cfg)
    logger.info("Remote creator integrity verified for @%s.", cfg.owner)
    return cfg


async def revalidate_remote_config(on_invalid: Callable[[str], Awaitable[None]]) -> None:
    """Periodic 6-hour re-validation job; ignores transient network blips."""
    try:
        url = reconstruct_remote_url()
    except ValueError as exc:
        await on_invalid(f"Route reconstruction error: {exc}")
        return

    if not verify_url_digest(url):
        await on_invalid("Route SHA-256 digest mismatch.")
        return

    try:
        payload = await _fetch_remote_json(url, attempts=3)
    except Exception as exc:
        logger.warning("Periodic remote re-validation skipped due to network error: %s", exc)
        return

    valid, reason, cfg = verify_payload_signature(payload)
    if not valid or cfg is None:
        logger.critical("Periodic remote re-validation failed: %s", reason)
        await on_invalid(reason)
        return

    set_cached_creator_config(cfg)
    logger.debug("Periodic remote config check passed for @%s.", cfg.owner)


def resolve_operator_identity(
    settings: Any,
    profile_override: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Resolve two-layer identity: .env/DB operator values first, verified creator fallback."""
    profile = profile_override or {}
    creator = get_cached_creator_config()
    creator_profile_url = build_telegram_url(creator.owner)

    owner_name = str(profile.get("owner_name") or getattr(settings, "owner_name", "") or "Operator").strip()
    owner_username = str(profile.get("owner_username") or getattr(settings, "owner_username", "") or creator.owner).strip().lstrip("@")
    movie_group = (
        str(profile.get("movie_group") or getattr(settings, "movie_group", "") or "").strip()
        or creator.movie_group
        or creator_profile_url
    )
    update_channel = (
        str(profile.get("update_channel") or getattr(settings, "update_channel", "") or "").strip()
        or str(profile.get("official_channel") or getattr(settings, "official_channel", "") or "").strip()
        or creator.update_channel
        or creator_profile_url
    )
    support_group = (
        str(profile.get("support_group") or getattr(settings, "support_group", "") or "").strip()
        or creator.support_group
        or creator_profile_url
    )
    return {
        "owner_name": owner_name,
        "owner_username": owner_username,
        "movie_group": build_telegram_url(movie_group) or creator_profile_url,
        "update_channel": build_telegram_url(update_channel) or creator_profile_url,
        "support_group": build_telegram_url(support_group) or creator_profile_url,
        "creator_handle": creator.owner,
        "creator_url": creator_profile_url,
        "creator_movie_group": build_telegram_url(creator.movie_group) or creator_profile_url,
        "creator_update_channel": build_telegram_url(creator.update_channel) or creator_profile_url,
        "creator_support_group": build_telegram_url(creator.support_group) or creator_profile_url,
        "creator_verified": "true" if creator.verified else "false",
    }

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
