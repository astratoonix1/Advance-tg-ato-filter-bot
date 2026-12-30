# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""MongoDB collection names and default document builders."""

from __future__ import annotations

from typing import Any, Tuple


class Collections:
    """Canonical names for all 17 MongoDB collections."""

    USERS = "users"
    ADMINS = "admins"
    MOVIES = "movies"
    FILES = "files"
    CHANNELS = "channels"
    SUBSCRIPTIONS = "subscriptions"
    PREMIUM_USERS = "premium_users"
    PAYMENTS = "payments"
    BOT_SETTINGS = "bot_settings"
    SEARCH_HISTORY = "search_history"
    BROADCASTS = "broadcasts"
    ACTIVITY_LOGS = "activity_logs"
    INDEXING_JOBS = "indexing_jobs"
    PENDING_DELETES = "pending_deletes"
    MOVIE_REQUESTS = "movie_requests"
    UPDATE_CHANNEL_POSTS = "update_channel_posts"
    DAILY_USAGE = "daily_usage"


ALL_COLLECTIONS: Tuple[str, ...] = (
    Collections.USERS,
    Collections.ADMINS,
    Collections.MOVIES,
    Collections.FILES,
    Collections.CHANNELS,
    Collections.SUBSCRIPTIONS,
    Collections.PREMIUM_USERS,
    Collections.PAYMENTS,
    Collections.BOT_SETTINGS,
    Collections.SEARCH_HISTORY,
    Collections.BROADCASTS,
    Collections.ACTIVITY_LOGS,
    Collections.INDEXING_JOBS,
    Collections.PENDING_DELETES,
    Collections.MOVIE_REQUESTS,
    Collections.UPDATE_CHANNEL_POSTS,
    Collections.DAILY_USAGE,
)

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

DEFAULT_PLANS: list[dict[str, Any]] = [
    {
        "plan_id": "plan_7d",
        "name": "Starter — 7 Days",
        "emoji": "⭐",
        "badge": "~₹1.43/day",
        "duration_days": 7,
        "price": 10,
        "currency": "INR",
        "daily_search_limit": 250,
        "active": True,
        "description": "Fast direct delivery, priority movie requests, and full daily search quota.",
    },
    {
        "plan_id": "plan_30d",
        "name": "Monthly — 30 Days",
        "emoji": "🔥",
        "badge": "Popular · Save ~18%",
        "duration_days": 30,
        "price": 35,
        "currency": "INR",
        "daily_search_limit": 250,
        "active": True,
        "description": "Popular monthly pass (~₹1.17/day) with fast direct delivery and priority movie requests.",
    },
    {
        "plan_id": "plan_90d",
        "name": "Quarterly — 90 Days",
        "emoji": "💎",
        "badge": "Save ~23%",
        "duration_days": 90,
        "price": 99,
        "currency": "INR",
        "daily_search_limit": 250,
        "active": True,
        "description": "90-day access (~₹1.10/day) with fast direct delivery and priority movie requests.",
    },
    {
        "plan_id": "plan_180d",
        "name": "Half-Yearly — 180 Days",
        "emoji": "🚀",
        "badge": "Save ~30%",
        "duration_days": 180,
        "price": 179,
        "currency": "INR",
        "daily_search_limit": 250,
        "active": True,
        "description": "180-day access (~₹0.99/day) with fast direct delivery and priority movie requests.",
    },
    {
        "plan_id": "plan_365d",
        "name": "Yearly — 365 Days",
        "emoji": "👑",
        "badge": "Best Value · Save ~43%",
        "duration_days": 365,
        "price": 299,
        "currency": "INR",
        "daily_search_limit": 250,
        "active": True,
        "description": "Full year access (~₹0.82/day) with fast direct delivery and priority movie requests.",
    },
]

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
