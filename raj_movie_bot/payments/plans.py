# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Editable subscription plan helpers."""

from __future__ import annotations

from typing import Any

from utils.security import escape_html


def format_plan_line(plan: dict[str, Any]) -> str:
    """Format a plan cleanly for inline listings."""
    name = escape_html(plan.get("name", "Plan"))
    days = int(plan.get("duration_days", 30))
    price = int(plan.get("price", 0))
    currency = escape_html(plan.get("currency", "INR"))
    limit = int(plan.get("daily_search_limit", 250))
    return (
        f"• <b>{name}</b> — {days} days\n"
        f"  Price: <b>{currency} {price}</b> | Daily Limit: <b>{limit}</b> searches"
    )


def get_plan_summary(plan: dict[str, Any]) -> str:
    return (
        f"{plan.get('name', 'Plan')} ({plan.get('duration_days', 0)}d) — "
        f"{plan.get('currency', 'INR')} {plan.get('price', 0)}"
    )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
