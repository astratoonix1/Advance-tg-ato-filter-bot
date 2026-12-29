# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Statistics aggregation and CSV/JSON export service."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from typing import Any

from database.connection import DatabaseManager
from database.repositories import DatabaseRepositories
from services.cache import CacheService
from utils.time_utils import format_uptime, utc_now


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class StatsService:
    """Builds dashboard snapshots and exportable reports."""

    def __init__(
        self,
        *,
        repos: DatabaseRepositories,
        db_manager: DatabaseManager,
        cache: CacheService,
        started_at: datetime,
    ) -> None:
        self._repos = repos
        self._db = db_manager
        self._cache = cache
        self._started_at = started_at

    async def snapshot(self) -> dict[str, Any]:
        counts = await self._repos.collect_dashboard_counts()
        db_health = await self._db.health_check()
        cache_health = await self._cache.health_check()
        return {
            **counts,
            "database_ok": bool(db_health.get("ok")),
            "database_latency_ms": db_health.get("latency_ms"),
            "cache_backend": cache_health.get("backend"),
            "uptime": format_uptime(self._started_at),
            "generated_at": utc_now().isoformat(),
        }

    async def export_json_bytes(self) -> bytes:
        snap = await self.snapshot()
        return json.dumps(snap, indent=2).encode("utf-8")

    async def export_csv_bytes(self) -> bytes:
        snap = await self.snapshot()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["metric", "value"])
        for key, value in snap.items():
            writer.writerow([key, value])
        return buf.getvalue().encode("utf-8")

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
