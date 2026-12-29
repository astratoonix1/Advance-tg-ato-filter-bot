# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Async TMDB API v3 client with HTTPX, retry/rate-limit backoff, and caching."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from config import Settings
from services.cache import CacheService

logger = logging.getLogger(__name__)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class TMDBClient:
    """Async client for TMDB movie discovery, search, and metadata details."""

    def __init__(self, settings: Settings, cache: CacheService) -> None:
        self._settings = settings
        self._cache = cache
        self._client: httpx.AsyncClient | None = None

    @property
    def is_configured(self) -> bool:
        return bool(self._settings.tmdb_api_key)

    async def start(self) -> None:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self._settings.tmdb_base_url,
                timeout=httpx.Timeout(self._settings.tmdb_timeout_seconds),
                headers={"Accept": "application/json"},
            )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _get(self, path: str, params: dict[str, Any] | None = None, *, ttl: int | None = None) -> dict[str, Any]:
        if not self.is_configured:
            return {}
        if self._client is None:
            await self.start()

        merged = dict(params or {})
        cache_key = f"tmdb:{path}:{sorted(merged.items())}"
        cached = await self._cache.get_json(cache_key)
        if isinstance(cached, dict):
            return cached

        merged["api_key"] = self._settings.tmdb_api_key
        assert self._client is not None

        for attempt in range(1, 4):
            try:
                response = await self._client.get(path, params=merged)
                if response.status_code == 429:
                    retry_after = float(response.headers.get("Retry-After", "1.5"))
                    await asyncio.sleep(min(retry_after, 5.0))
                    continue
                response.raise_for_status()
                data = response.json()
                if isinstance(data, dict):
                    await self._cache.set_json(
                        cache_key,
                        data,
                        ttl=ttl or self._settings.tmdb_cache_ttl_seconds,
                    )
                    return data
                return {}
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 404:
                    return {}
                logger.warning("TMDB HTTP %d for %s (attempt %d/3)", exc.response.status_code, path, attempt)
            except httpx.RequestError as exc:
                logger.warning("TMDB network error for %s: %s (attempt %d/3)", path, type(exc).__name__, attempt)
            if attempt < 3:
                await asyncio.sleep(0.5 * attempt)
        return {}

    async def search_movie(self, query: str, *, year: int | None = None, page: int = 1) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"query": query, "include_adult": "false", "page": page}
        if year:
            params["year"] = year
        data = await self._get("/search/movie", params, ttl=1800)
        return list(data.get("results", []))

    async def find_best_match(self, title: str, *, year: int | None = None) -> dict[str, Any] | None:
        results = await self.search_movie(title, year=year)
        if not results and year:
            results = await self.search_movie(title)
        return results[0] if results else None

    async def get_movie_details(self, tmdb_id: int) -> dict[str, Any]:
        return await self._get(f"/movie/{tmdb_id}", {"append_to_response": "external_ids"})

    async def get_trending(self, *, time_window: str = "week", page: int = 1) -> list[dict[str, Any]]:
        window = "day" if time_window == "day" else "week"
        data = await self._get(f"/trending/movie/{window}", {"page": page}, ttl=1800)
        return list(data.get("results", []))

    async def get_popular(self, *, page: int = 1) -> list[dict[str, Any]]:
        data = await self._get("/movie/popular", {"page": page}, ttl=1800)
        return list(data.get("results", []))

    async def get_top_rated(self, *, page: int = 1) -> list[dict[str, Any]]:
        data = await self._get("/movie/top_rated", {"page": page}, ttl=3600)
        return list(data.get("results", []))

    async def get_upcoming(self, *, page: int = 1) -> list[dict[str, Any]]:
        data = await self._get("/movie/upcoming", {"page": page}, ttl=1800)
        return list(data.get("results", []))

    async def health_check(self) -> dict[str, Any]:
        if not self.is_configured:
            return {"configured": False, "ok": False}
        data = await self._get("/configuration", ttl=86400)
        return {"configured": True, "ok": bool(data)}

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
