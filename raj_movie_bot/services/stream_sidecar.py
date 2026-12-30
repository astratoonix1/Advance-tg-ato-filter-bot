# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Managed local Go MTProto stream sidecar for single-container deployments."""

from __future__ import annotations

import asyncio
import logging
import os
import secrets
from pathlib import Path

from config import Settings

logger = logging.getLogger(__name__)


def find_stream_server_binary() -> Path | None:
    """Locate the compiled Go stream server binary inside the container or repo."""
    candidates = (
        Path("/app/stream_server/raj"),
        Path(__file__).resolve().parent.parent / "stream_server" / "raj",
    )
    for path in candidates:
        if path.is_file() and os.access(path, os.X_OK):
            return path
    return None


def resolve_public_stream_url(settings: Settings) -> str:
    """Resolve explicit STREAM_BASE_URL or auto-detect public PaaS domain."""
    raw = str(getattr(settings, "stream_base_url", "") or "").strip().rstrip("/")
    if raw:
        return raw

    for env_key in ("RENDER_EXTERNAL_URL", "APP_URL"):
        val = os.getenv(env_key, "").strip().rstrip("/")
        if val.startswith(("http://", "https://")):
            return val

    for domain_key in ("KOYEB_PUBLIC_DOMAIN", "RAILWAY_PUBLIC_DOMAIN"):
        domain = os.getenv(domain_key, "").strip().rstrip("/")
        if domain:
            if domain.startswith(("http://", "https://")):
                return domain
            return f"https://{domain}"
    return ""


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---


class StreamSidecar:
    """Starts the compiled Go MTProto stream engine on loopback when no external URL is set."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._proc: asyncio.subprocess.Process | None = None
        self._active_url: str = ""
        self._active_secret: str = ""
        self._proxy_target: str = ""

    @property
    def active_stream_base_url(self) -> str:
        return self._active_url

    @property
    def active_stream_secret(self) -> str:
        return self._active_secret

    @property
    def proxy_target_url(self) -> str:
        """Internal loopback URL for HealthServer reverse proxy (empty if external/off)."""
        return self._proxy_target

    @property
    def is_running(self) -> bool:
        return self._proc is not None and self._proc.returncode is None

    async def start(self) -> tuple[str, str, str]:
        """Boot sidecar if applicable.

        Returns ``(public_stream_base_url, stream_secret, loopback_proxy_target)``.
        Never logs BOT_TOKEN, API_HASH, or STREAM_SECRET.
        """
        explicit_url = str(getattr(self._settings, "stream_base_url", "") or "").strip().rstrip("/")
        explicit_secret = str(getattr(self._settings, "stream_secret", "") or "").strip()

        # Mode 1: External standalone Go stream server configured by operator
        if explicit_url and getattr(self._settings, "stream_base_url_explicit", False):
            if len(explicit_secret) >= 16:
                self._active_url = explicit_url
                self._active_secret = explicit_secret
                self._proxy_target = ""
                logger.info("Using external Go stream server: %s", explicit_url)
                return self._active_url, self._active_secret, ""
            logger.warning(
                "STREAM_BASE_URL is set, but STREAM_SECRET is missing or shorter than 16 chars."
            )
            return "", "", ""

        # Mode 2: Single-container embedded Go sidecar behind HealthServer proxy
        api_id = int(getattr(self._settings, "api_id", 0) or 0)
        api_hash = str(getattr(self._settings, "api_hash", "") or "").strip()
        public_url = resolve_public_stream_url(self._settings)
        binary = find_stream_server_binary()

        if not public_url or api_id <= 0 or not api_hash or binary is None:
            missing: list[str] = []
            if not public_url:
                missing.append("STREAM_BASE_URL")
            if api_id <= 0:
                missing.append("API_ID")
            if not api_hash:
                missing.append("API_HASH")
            if binary is None:
                missing.append("stream_server/raj binary")
            logger.info(
                "Embedded Go stream sidecar inactive (missing: %s).",
                ", ".join(missing),
            )
            return "", "", ""

        if explicit_secret and len(explicit_secret) < 16:
            logger.warning("STREAM_SECRET must be at least 16 characters; stream server disabled.")
            return "", "", ""

        stream_secret = explicit_secret or secrets.token_hex(32)
        internal_port = int(getattr(self._settings, "stream_internal_port", 8080) or 8080)
        if internal_port == int(getattr(self._settings, "port", 8000) or 8000):
            internal_port = 8081

        child_env = os.environ.copy()
        child_env.update(
            {
                "BOT_TOKEN": self._settings.bot_token,
                "API_ID": str(api_id),
                "API_HASH": api_hash,
                "STREAM_SECRET": stream_secret,
                "FQDN": public_url,
                "STREAM_BIND_HOST": "127.0.0.1",
                "PORT": str(internal_port),
            }
        )

        try:
            self._proc = await asyncio.create_subprocess_exec(
                str(binary),
                cwd=str(binary.parent),
                env=child_env,
            )
        except Exception as exc:
            logger.warning("Failed to start embedded Go stream sidecar: %s", type(exc).__name__)
            self._proc = None
            return "", "", ""

        await asyncio.sleep(0.35)
        if self._proc.returncode is not None:
            logger.warning(
                "Embedded Go stream sidecar exited immediately (code=%s).",
                self._proc.returncode,
            )
            self._proc = None
            return "", "", ""

        self._active_url = public_url
        self._active_secret = stream_secret
        self._proxy_target = f"http://127.0.0.1:{internal_port}"
        logger.info(
            "Embedded Go stream sidecar started (public=%s, loopback=%s, auto_secret=%s).",
            public_url,
            self._proxy_target,
            not bool(explicit_secret),
        )
        return self._active_url, self._active_secret, self._proxy_target

    async def stop(self) -> None:
        if self._proc is None:
            return
        if self._proc.returncode is None:
            try:
                self._proc.terminate()
                await asyncio.wait_for(self._proc.wait(), timeout=5.0)
            except (asyncio.TimeoutError, ProcessLookupError):
                try:
                    self._proc.kill()
                except ProcessLookupError:
                    pass
        self._proc = None
        self._proxy_target = ""
        logger.info("Embedded Go stream sidecar stopped.")


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
