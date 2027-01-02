# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Redis async cache service with safe in-memory TTL fallback."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

logger = logging.getLogger(__name__)

try:
    import redis.asyncio as aioredis
except ImportError:  # pragma: no cover
    aioredis = None


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class CacheService:
    """Provides namespaced JSON caching, rate-limit counters, and fallback storage."""

    def __init__(self, redis_url: str = "", prefix: str = "rajmovie:") -> None:
        self._redis_url = redis_url
        self._prefix = prefix
        self._client: Any = None
        self._memory: dict[str, tuple[float, str]] = {}
        self._memory_counters: dict[str, tuple[float, int]] = {}
        self._using_redis = False

    @property
    def backend_name(self) -> str:
        return "redis" if self._using_redis else "memory"

    def _key(self, raw_key: str) -> str:
        return f"{self._prefix}{raw_key}"

    async def connect(self) -> None:
        if not self._redis_url or aioredis is None:
            logger.info("Redis URL not configured; using bounded in-memory TTL cache.")
            self._using_redis = False
            return
        try:
            client = aioredis.from_url(
                self._redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
            await client.ping()
            self._client = client
            self._using_redis = True
            logger.info("Connected to Redis cache successfully.")
        except Exception as exc:
            logger.warning("Redis unavailable (%s); falling back to in-memory cache.", type(exc).__name__)
            self._client = None
            self._using_redis = False

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
            self._using_redis = False

    async def health_check(self) -> dict[str, Any]:
        if not self._using_redis or self._client is None:
            return {"ok": True, "backend": "memory", "entries": len(self._memory)}
        try:
            await self._client.ping()
            return {"ok": True, "backend": "redis"}
        except Exception as exc:
            return {"ok": False, "backend": "redis", "error": type(exc).__name__}

    async def get_json(self, key: str) -> Any:
        full_key = self._key(key)
        if self._using_redis and self._client is not None:
            try:
                raw = await self._client.get(full_key)
                return json.loads(raw) if raw is not None else None
            except Exception:
                pass
        entry = self._memory.get(full_key)
        if not entry:
            return None
        expires_at, raw = entry
        if expires_at <= time.monotonic():
            self._memory.pop(full_key, None)
            return None
        return json.loads(raw)

    async def set_json(self, key: str, value: Any, *, ttl: int = 180) -> None:
        full_key = self._key(key)
        encoded = json.dumps(value, default=str)
        if self._using_redis and self._client is not None:
            try:
                await self._client.set(full_key, encoded, ex=max(1, ttl))
                return
            except Exception:
                pass
        # Keep memory bounded
        if len(self._memory) > 2000:
            self.purge_expired()
        self._memory[full_key] = (time.monotonic() + max(1, ttl), encoded)

    async def delete(self, key: str) -> None:
        full_key = self._key(key)
        self._memory.pop(full_key, None)
        if self._using_redis and self._client is not None:
            try:
                await self._client.delete(full_key)
            except Exception:
                pass

    async def invalidate_user_caches(self, user_id: int) -> None:
        """Clear all user-scoped profile, quota, and premium status cache entries."""
        uid = int(user_id)
        if uid <= 0:
            return
        keys = (
            f"user_cache:{uid}",
            f"quota_cache:{uid}",
            f"premium_status_cache:{uid}",
            f"user:{uid}",
            f"quota:{uid}",
            f"premium:{uid}",
            f"tier:{uid}",
            f"usrprot:{uid}",
            f"usrstream:{uid}",
            f"usrmute:{uid}",
        )
        for key in keys:
            await self.delete(key)


    async def increment_window(self, key: str, window_seconds: int) -> int:
        """Increment a fixed-window rate-limit counter atomically."""
        full_key = self._key(f"rl:{key}")
        if self._using_redis and self._client is not None:
            try:
                pipe = self._client.pipeline()
                pipe.incr(full_key)
                pipe.expire(full_key, window_seconds, nx=True)
                count, _ = await pipe.execute()
                return int(count)
            except Exception:
                pass
        now = time.monotonic()
        entry = self._memory_counters.get(full_key)
        if not entry or entry[0] <= now:
            self._memory_counters[full_key] = (now + window_seconds, 1)
            return 1
        expires_at, count = entry
        new_count = count + 1
        self._memory_counters[full_key] = (expires_at, new_count)
        return new_count

    def purge_expired(self) -> int:
        """Remove expired keys from in-memory fallback dictionaries."""
        now = time.monotonic()
        removed = 0
        for key, (exp, _) in list(self._memory.items()):
            if exp <= now:
                self._memory.pop(key, None)
                removed += 1
        for key, (exp, _) in list(self._memory_counters.items()):
            if exp <= now:
                self._memory_counters.pop(key, None)
                removed += 1
        return removed


async def invalidate_user_caches(cache: Any | None, user_id: int) -> None:
    """Safely invalidate user, quota, and premium caches on any CacheService or mock."""
    if cache is None:
        return
    uid = int(user_id)
    if uid <= 0:
        return
    method = getattr(cache, "invalidate_user_caches", None)
    if callable(method):
        try:
            await method(uid)
            return
        except Exception as exc:
            logger.debug("invalidate_user_caches failed for user_id=%s (%s).", uid, type(exc).__name__)
    delete_fn = getattr(cache, "delete", None)
    if callable(delete_fn):
        for key in (
            f"user_cache:{uid}",
            f"quota_cache:{uid}",
            f"premium_status_cache:{uid}",
            f"user:{uid}",
            f"quota:{uid}",
            f"premium:{uid}",
            f"tier:{uid}",
            f"usrprot:{uid}",
            f"usrstream:{uid}",
            f"usrmute:{uid}",
        ):
            try:
                await delete_fn(key)
            except Exception:
                pass

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
