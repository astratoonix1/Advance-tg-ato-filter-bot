# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Premium membership limits, quota checking, and lifecycle management."""

from __future__ import annotations

from typing import Any

from config import Settings
from database.repositories import DatabaseRepositories
from utils.time_utils import today_key


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class PremiumService:
    """Enforces separate Free vs Premium experiences and daily search quotas."""

    def __init__(self, repos: DatabaseRepositories, settings: Settings) -> None:
        self._repos = repos
        self._settings = settings

    async def get_user_tier_info(self, user_id: int, is_admin: bool = False) -> dict[str, Any]:
        """Return effective tier, daily limit, remaining searches, and expiry."""
        flags = await self._repos.get_setting("runtime_flags", {}) or {}
        free_limit = int(flags.get("free_daily_search_limit", self._settings.free_daily_search_limit))
        default_premium_limit = int(
            flags.get("premium_daily_search_limit", self._settings.premium_daily_search_limit)
        )

        user = await self._repos.get_user(user_id) or {}
        today = today_key()
        used = int(user.get("daily_searches", 0)) if user.get("daily_search_date") == today else 0

        if is_admin:
            return {
                "tier": "admin",
                "is_premium": True,
                "badge": "ADMIN",
                "daily_limit": 999999,
                "used_today": used,
                "remaining": 999999,
                "expires_at": None,
                "plan_id": "admin",
                "history_limit": self._settings.history_limit_premium,
            }

        prem = await self._repos.get_premium(user_id)
        if prem:
            limit = int(prem.get("daily_search_limit", default_premium_limit))
            return {
                "tier": "premium",
                "is_premium": True,
                "badge": "PREMIUM",
                "daily_limit": limit,
                "used_today": used,
                "remaining": max(0, limit - used),
                "expires_at": prem.get("expires_at"),
                "plan_id": prem.get("plan_id", "premium"),
                "history_limit": self._settings.history_limit_premium,
            }

        return {
            "tier": "free",
            "is_premium": False,
            "badge": "FREE",
            "daily_limit": free_limit,
            "used_today": used,
            "remaining": max(0, free_limit - used),
            "expires_at": None,
            "plan_id": "free",
            "history_limit": self._settings.history_limit_free,
        }

    async def check_search_allowed(self, user_id: int, is_admin: bool = False) -> tuple[bool, dict[str, Any]]:
        info = await self.get_user_tier_info(user_id, is_admin=is_admin)
        return info["remaining"] > 0, info

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
