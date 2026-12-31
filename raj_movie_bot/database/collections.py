# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""MongoDB collection names and default document builders."""

from __future__ import annotations

from typing import Any, Tuple


class Collections:
    """Canonical names for all 19 MongoDB collections."""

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
    PROMO_CODES = "promo_codes"
    GROUPS = "groups"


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
    Collections.PROMO_CODES,
    Collections.GROUPS,
)

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

DEFAULT_PLANS: list[dict[str, Any]] = [
    {
        "plan_id": "plan_7d",
        "name": "Starter — 7 Days",
        "emoji": "⭐",
        "badge": "",
        "duration_days": 7,
        "price": 35,
        "currency": "INR",
        "daily_search_limit": 15,
        "active": True,
        "benefits": [
            "Fast Direct Delivery",
            "Priority Requests",
        ],
        "description": "15 searches/day · Fast Direct Delivery · Priority Requests",
    },
    {
        "plan_id": "plan_30d",
        "name": "Monthly — 30 Days",
        "emoji": "🔥",
        "badge": "Popular · Save ~21%",
        "duration_days": 30,
        "price": 119,
        "currency": "INR",
        "daily_search_limit": 20,
        "active": True,
        "benefits": [
            "Fast Delivery",
            "Priority Requests",
            "Admin Support",
        ],
        "description": "20 searches/day · Fast Delivery · Priority Requests · Admin Support",
    },
    {
        "plan_id": "plan_90d",
        "name": "Quarterly — 90 Days",
        "emoji": "💎",
        "badge": "Save ~34%",
        "duration_days": 90,
        "price": 299,
        "currency": "INR",
        "daily_search_limit": 35,
        "active": True,
        "benefits": [
            "Priority Support",
            "Faster Uploads",
            "No Wait Queue",
        ],
        "description": "35 searches/day · Priority Support · Faster Uploads · No Wait Queue",
    },
    {
        "plan_id": "plan_180d",
        "name": "Half-Yearly — 180 Days",
        "emoji": "🚀",
        "badge": "Save ~41%",
        "duration_days": 180,
        "price": 529,
        "currency": "INR",
        "daily_search_limit": 50,
        "active": True,
        "benefits": [
            "Full Admin Support",
            "Website Support",
            "Early Access",
        ],
        "description": "50 searches/day · Full Admin Support · Website Support · Early Access",
    },
    {
        "plan_id": "plan_365d",
        "name": "Yearly — 365 Days",
        "emoji": "👑",
        "badge": "Best Value · Save ~51%",
        "duration_days": 365,
        "price": 899,
        "currency": "INR",
        "daily_search_limit": 100,
        "active": True,
        "benefits": [
            "Full Admin Care",
            "Website Support",
            "Premium User List",
            "Custom Requests",
        ],
        "description": "100 searches/day · Full Admin Care · Website Support · Premium User List · Custom Requests",
    },
]

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
