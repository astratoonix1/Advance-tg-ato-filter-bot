# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Lightweight aiohttp health check server for Koyeb, Render, and Docker."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Awaitable, Callable

from aiohttp import web

from utils.time_utils import format_uptime, utc_now

logger = logging.getLogger(__name__)

HealthProbe = Callable[[], Awaitable[dict[str, object]]]


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class HealthServer:
    """Exposes /healthz and /readyz HTTP endpoints without leaking secrets."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        bot_name: str,
        bot_version: str,
        started_at: datetime,
        readiness_probe: HealthProbe,
    ) -> None:
        self._host = host
        self._port = port
        self._bot_name = bot_name
        self._bot_version = bot_version
        self._started_at = started_at
        self._readiness_probe = readiness_probe
        self._runner: web.AppRunner | None = None
        self._site: web.TCPSite | None = None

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

    async def start(self) -> None:
        app = web.Application()
        app.router.add_get("/", self._handle_liveness)
        app.router.add_get("/healthz", self._handle_liveness)
        app.router.add_get("/readyz", self._handle_readiness)

        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        self._site = web.TCPSite(self._runner, host=self._host, port=self._port)
        await self._site.start()
        logger.info("Health server listening on http://%s:%d", self._host, self._port)

    async def stop(self) -> None:
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None
            self._site = None
            logger.info("Health server stopped.")

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
