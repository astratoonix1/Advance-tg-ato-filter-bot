# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Lightweight aiohttp health check server for Koyeb, Render, and Docker."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Awaitable, Callable

from aiohttp import ClientConnectionError, ClientSession, ClientTimeout, web

from utils.time_utils import format_uptime, utc_now

logger = logging.getLogger(__name__)

HealthProbe = Callable[[], Awaitable[dict[str, object]]]
_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_PROXY_REQ_HEADERS = ("Range", "If-Range", "Cookie", "User-Agent")
_PROXY_RESP_HEADERS = (
    "Content-Type",
    "Content-Length",
    "Content-Range",
    "Accept-Ranges",
    "Content-Disposition",
    "Cache-Control",
    "Referrer-Policy",
    "Access-Control-Allow-Methods",
    "Access-Control-Allow-Headers",
)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class HealthServer:
    """Exposes /healthz, /readyz, and optional loopback Go stream proxy routes."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        bot_name: str,
        bot_version: str,
        started_at: datetime,
        readiness_probe: HealthProbe,
        stream_proxy_url: str = "",
        stream_status_reason: str = "",
    ) -> None:
        self._host = host
        self._port = port
        self._bot_name = bot_name
        self._bot_version = bot_version
        self._started_at = started_at
        self._readiness_probe = readiness_probe
        self._stream_proxy_url = stream_proxy_url.strip().rstrip("/")
        self._stream_status_reason = stream_status_reason.strip()
        self._runner: web.AppRunner | None = None
        self._site: web.TCPSite | None = None
        self._proxy_session: ClientSession | None = None

    async def _handle_liveness(self, _request: web.Request) -> web.Response:
        return web.json_response(
            {
                "status": "ok",
                "service": self._bot_name,
                "version": self._bot_version,
                "uptime": format_uptime(self._started_at),
                "timestamp": utc_now().isoformat(),
            }
        )

    async def _handle_readiness(self, _request: web.Request) -> web.Response:
        try:
            probe = await self._readiness_probe()
            is_healthy = bool(probe.get("database_ok", False))
            status_code = 200 if is_healthy else 503
            return web.json_response(
                {
                    "status": "ready" if is_healthy else "degraded",
                    "checks": probe,
                    "uptime": format_uptime(self._started_at),
                },
                status=status_code,
            )
        except Exception as exc:
            logger.error("Readiness probe failed: %s", exc)
            return web.json_response({"status": "error"}, status=503)

    async def _handle_stream_proxy(self, request: web.Request) -> web.StreamResponse:
        if not self._stream_proxy_url or self._proxy_session is None:
            detail = f" ({self._stream_status_reason})" if self._stream_status_reason else ""
            return web.Response(
                status=503,
                text=(
                    "Stream player is currently unavailable on this server"
                    f"{detail}. Check server configuration/logs and redeploy."
                ),
            )

        token = request.match_info.get("token", "").strip("/")
        if not token or not _SAFE_TOKEN_RE.match(token):
            return web.Response(status=400, text="Invalid stream token.")

        prefix = request.path.split("/", 2)[1]
        if prefix not in ("watch", "stream", "dl", "heartbeat", "livecount"):
            return web.Response(status=404, text="Not found.")

        target = f"{self._stream_proxy_url}/{prefix}/{token}"
        headers: dict[str, str] = {}
        for name in _PROXY_REQ_HEADERS:
            val = request.headers.get(name)
            if val:
                headers[name] = val
        fwd_proto = request.headers.get("X-Forwarded-Proto") or request.scheme
        if fwd_proto in ("http", "https"):
            headers["X-Forwarded-Proto"] = fwd_proto

        try:
            async with self._proxy_session.request(
                request.method,
                target,
                headers=headers,
                allow_redirects=False,
            ) as upstream:
                resp = web.StreamResponse(status=upstream.status)
                for name in _PROXY_RESP_HEADERS:
                    val = upstream.headers.get(name)
                    if val:
                        resp.headers[name] = val
                for cookie_val in upstream.headers.getall("Set-Cookie", []):
                    resp.headers.add("Set-Cookie", cookie_val)

                await resp.prepare(request)
                if request.method != "HEAD":
                    async for chunk in upstream.content.iter_chunked(262144):
                        await resp.write(chunk)
                await resp.write_eof()
                return resp
        except (ClientConnectionError, ConnectionResetError):
            return web.Response(status=502, text="Stream engine temporarily unavailable.")

    async def start(self) -> None:
        app = web.Application()
        app.router.add_get("/", self._handle_liveness)
        app.router.add_get("/healthz", self._handle_liveness)
        app.router.add_get("/readyz", self._handle_readiness)

        if self._stream_proxy_url:
            self._proxy_session = ClientSession(
                timeout=ClientTimeout(total=None, connect=10, sock_read=120),
                auto_decompress=False,
            )
        for route in (
            "/watch/{token}",
            "/watch/{token}/",
            "/stream/{token}",
            "/stream/{token}/",
            "/dl/{token}",
            "/dl/{token}/",
            "/heartbeat/{token}",
            "/heartbeat/{token}/",
            "/livecount/{token}",
            "/livecount/{token}/",
        ):
            app.router.add_route("GET", route, self._handle_stream_proxy)
            app.router.add_route("HEAD", route, self._handle_stream_proxy)
            app.router.add_route("OPTIONS", route, self._handle_stream_proxy)

        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        self._site = web.TCPSite(self._runner, host=self._host, port=self._port)
        await self._site.start()
        logger.info("Health server listening on http://%s:%d", self._host, self._port)

    async def stop(self) -> None:
        if self._proxy_session is not None:
            await self._proxy_session.close()
            self._proxy_session = None
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None
            self._site = None
            logger.info("Health server stopped.")

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
