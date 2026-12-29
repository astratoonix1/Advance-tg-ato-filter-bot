# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Editable INR (₹) subscription plan formatting helpers."""

from __future__ import annotations

from typing import Any

from utils.security import escape_html

_PLAN_EMOJI_BY_DAYS = {
    7: "⭐",
    30: "🔥",
    90: "💎",
    180: "🚀",
    365: "👑",
}


def currency_symbol(currency: str | None) -> str:
    code = str(currency or "INR").strip().upper()
    if code == "INR":
        return "₹"
    return f"{code} "


def format_amount(price: int | float, currency: str | None = "INR") -> str:
    sym = currency_symbol(currency)
    val = int(price)
    return f"{sym}{val}"


def plan_per_day_text(price: int | float, duration_days: int, currency: str | None = "INR") -> str:
    days = max(1, int(duration_days or 1))
    sym = currency_symbol(currency)
    per_day = float(price) / days
    return f"~{sym}{per_day:.2f}/day"


def plan_button_label(plan: dict[str, Any]) -> str:
    """Return crisp emoji button label such as '⭐ 7 Days — ₹10'."""
    days = int(plan.get("duration_days", 30))
    price = int(plan.get("price", 0))
    currency = str(plan.get("currency", "INR"))
    emoji = str(plan.get("emoji") or _PLAN_EMOJI_BY_DAYS.get(days, "💎"))
    return f"{emoji} {days} Days — {format_amount(price, currency)}"


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def format_plan_line(plan: dict[str, Any]) -> str:
    """Format an INR plan cleanly for inline listings."""
    name = escape_html(plan.get("name", "Plan"))
    days = int(plan.get("duration_days", 30))
    price = int(plan.get("price", 0))
    currency = str(plan.get("currency", "INR"))
    emoji = escape_html(str(plan.get("emoji") or _PLAN_EMOJI_BY_DAYS.get(days, "💎")))
    limit = int(plan.get("daily_search_limit", 250))
    amount_text = escape_html(format_amount(price, currency))
    per_day = escape_html(plan_per_day_text(price, days, currency))
    badge = str(plan.get("badge") or "").strip()
    badge_suffix = f" · <i>{escape_html(badge)}</i>" if badge else ""
    return (
        f"{emoji} <b>{name}</b> — <b>{amount_text}</b> ({per_day}){badge_suffix}\n"
        f"  Daily Quota: <b>{limit}</b> searches · Fast Direct Delivery · Priority Requests"
    )


def get_plan_summary(plan: dict[str, Any]) -> str:
    days = int(plan.get("duration_days", 0))
    price = int(plan.get("price", 0))
    currency = str(plan.get("currency", "INR"))
    return f"{plan.get('name', 'Plan')} ({days}d) — {format_amount(price, currency)}"

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
