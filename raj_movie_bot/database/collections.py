# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""MongoDB collection names and default document builders."""

from __future__ import annotations

from typing import Any, Tuple


class Collections:
    """Canonical names for all 13 MongoDB collections."""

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
)

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

DEFAULT_PLANS: list[dict[str, Any]] = [
    {
        "plan_id": "plan_7d",
        "name": "Weekly Starter",
        "duration_days": 7,
        "price": 49,
        "currency": "INR",
        "daily_search_limit": 120,
        "active": True,
        "description": "7 days priority search, extended history, and quality filters.",
    },
    {
        "plan_id": "plan_30d",
        "name": "Monthly Pro",
        "duration_days": 30,
        "price": 149,
        "currency": "INR",
        "daily_search_limit": 250,
        "active": True,
        "description": "30 days high-limit priority search, full history, and badge.",
    },
    {
        "plan_id": "plan_90d",
        "name": "Quarterly Plus",
        "duration_days": 90,
        "price": 399,
        "currency": "INR",
        "daily_search_limit": 400,
        "active": True,
        "description": "90 days priority access with best monthly value.",
    },
    {
        "plan_id": "plan_180d",
        "name": "Half-Yearly Max",
        "duration_days": 180,
        "price": 699,
        "currency": "INR",
        "daily_search_limit": 600,
        "active": True,
        "description": "180 days Ultimate Pro Max experience and priority support.",
    },
]

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
