# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Async MongoDB connection manager using Motor with health monitoring."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from config import Settings

logger = logging.getLogger(__name__)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class DatabaseManager:
    """Manages the Motor client lifecycle, retries, and latency health checks."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: AsyncIOMotorClient | None = None
        self._db: AsyncIOMotorDatabase | None = None
        self._connected = False

    @property
    def db(self) -> AsyncIOMotorDatabase:
        if self._db is None:
            raise RuntimeError("Database is not initialized. Call connect() first.")
        return self._db

    @property
    def client(self) -> AsyncIOMotorClient:
        if self._client is None:
            raise RuntimeError("Mongo client is not initialized. Call connect() first.")
        return self._client

    @property
    def is_connected(self) -> bool:
        return self._connected

    async def connect(self, *, max_attempts: int = 4) -> AsyncIOMotorDatabase:
        """Connect to MongoDB with bounded exponential backoff."""
        last_error: Exception | None = None
        for attempt in range(1, max_attempts + 1):
            try:
                client = AsyncIOMotorClient(
                    self._settings.mongo_uri,
                    maxPoolSize=self._settings.mongo_max_pool_size,
                    minPoolSize=self._settings.mongo_min_pool_size,
                    serverSelectionTimeoutMS=self._settings.mongo_timeout_ms,
                    connectTimeoutMS=self._settings.mongo_timeout_ms,
                    socketTimeoutMS=20000,
                    tz_aware=True,
                )
                await client.admin.command("ping")
                self._client = client
                self._db = client[self._settings.mongo_db_name]
                self._connected = True
                logger.info("Connected to MongoDB database '%s'.", self._settings.mongo_db_name)
                return self._db
            except Exception as exc:
                last_error = exc
                self._connected = False
                delay = min(2**attempt, 10)
                logger.warning(
                    "MongoDB connection attempt %d/%d failed: %s (retrying in %ds)",
                    attempt,
                    max_attempts,
                    exc,
                    delay,
                )
                if attempt < max_attempts:
                    await asyncio.sleep(delay)
        raise RuntimeError(f"Failed to connect to MongoDB after {max_attempts} attempts: {last_error}")

    async def health_check(self) -> dict[str, Any]:
        """Run a lightweight ping and report latency without leaking credentials."""
        if self._client is None or self._db is None:
            return {"ok": False, "latency_ms": None, "error": "not_connected"}
        started = time.perf_counter()
        try:
            await self._client.admin.command("ping")
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            self._connected = True
            return {
                "ok": True,
                "database": self._settings.mongo_db_name,
                "latency_ms": latency_ms,
            }
        except Exception as exc:
            self._connected = False
            logger.error("MongoDB health ping failed: %s", exc)
            return {"ok": False, "latency_ms": None, "error": type(exc).__name__}

    async def close(self) -> None:
        """Close the Motor client gracefully."""
        if self._client is not None:
            self._client.close()
            self._client = None
            self._db = None
            self._connected = False
            logger.info("MongoDB connection closed.")

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
