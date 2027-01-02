# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Editable INR (₹) subscription plan formatting helpers."""

from __future__ import annotations

from typing import Any

from database.collections import DEFAULT_PLANS
from utils.security import escape_html

_PLAN_EMOJI_BY_DAYS = {
    7: "⭐",
    30: "🔥",
    90: "💎",
    180: "🚀",
    365: "👑",
}
_DEFAULT_PLANS_BY_ID: dict[str, dict[str, Any]] = {
    str(p["plan_id"]): p for p in DEFAULT_PLANS
}
_DEFAULT_PLANS_BY_DAYS: dict[int, dict[str, Any]] = {
    int(p["duration_days"]): p for p in DEFAULT_PLANS
}

TOPUP_PACKS: list[dict[str, Any]] = [
    {
        "pack_id": "topup_5",
        "base_searches": 5,
        "bonus_searches": 0,
        "total_searches": 5,
        "price": 5,
        "original_price": 6,
        "lucky_offer_eligible": False,
        "currency": "INR",
        "label": "5 Searches — ₹5",
    },
    {
        "pack_id": "topup_10",
        "base_searches": 10,
        "bonus_searches": 1,
        "total_searches": 11,
        "price": 10,
        "original_price": 12,
        "min_final_price": 10,
        "currency": "INR",
        "label": "10 Searches — ₹10 (+1 Free)",
    },
    {
        "pack_id": "topup_20",
        "base_searches": 20,
        "bonus_searches": 2,
        "total_searches": 22,
        "price": 20,
        "currency": "INR",
        "label": "20 Searches — ₹20 (+2 Free)",
    },
    {
        "pack_id": "topup_30",
        "base_searches": 30,
        "bonus_searches": 3,
        "total_searches": 33,
        "price": 29,
        "currency": "INR",
        "label": "30 Searches — ₹29 (+3 Free)",
    },
    {
        "pack_id": "topup_50",
        "base_searches": 50,
        "bonus_searches": 5,
        "total_searches": 55,
        "price": 49,
        "currency": "INR",
        "label": "50 Searches — ₹49 (+5 Free)",
    },
    {
        "pack_id": "topup_80",
        "base_searches": 80,
        "bonus_searches": 8,
        "total_searches": 88,
        "price": 79,
        "currency": "INR",
        "label": "80 Searches — ₹79 (+8 Free)",
    },
    {
        "pack_id": "topup_100",
        "base_searches": 100,
        "bonus_searches": 10,
        "total_searches": 110,
        "price": 99,
        "currency": "INR",
        "label": "100 Searches — ₹99 (+10 Free)",
    },
]
_TOPUP_PACKS_BY_ID: dict[str, dict[str, Any]] = {
    str(p["pack_id"]): p for p in TOPUP_PACKS
}


def get_topup_pack(pack_id: str | None) -> dict[str, Any] | None:
    """Lookup an authoritative Search Top-Up pack by pack_id."""
    if not pack_id:
        return None
    return _TOPUP_PACKS_BY_ID.get(str(pack_id).strip())


def topup_button_label(pack: dict[str, Any]) -> str:
    """Return exact button label for a Search Top-Up pack."""
    if pack.get("label"):
        return str(pack["label"])
    base = int(pack.get("base_searches", 0))
    bonus = int(pack.get("bonus_searches", 0))
    price = int(pack.get("price", 0))
    currency = str(pack.get("currency", "INR"))
    suffix = f" (+{bonus} Free)" if bonus > 0 else ""
    return f"{base} Searches — {format_amount(price, currency)}{suffix}"


def format_topup_line(pack: dict[str, Any]) -> str:
    """Format a Search Top-Up pack line for inline listing."""
    base = int(pack.get("base_searches", 0))
    bonus = int(pack.get("bonus_searches", 0))
    total = int(pack.get("total_searches", base + bonus))
    amount_text = escape_html(format_amount(int(pack.get("price", 0)), str(pack.get("currency", "INR"))))
    bonus_note = f" (+{bonus} Free)" if bonus > 0 else ""
    return (
        f"⚡ <b>{base} Searches</b> — <b>{amount_text}</b>{escape_html(bonus_note)}"
        f" · <i>{total} total</i>"
    )


def get_default_plan(plan_id: str = "", duration_days: int | None = None) -> dict[str, Any] | None:
    """Lookup canonical plan defaults by plan_id or duration_days."""
    if plan_id and str(plan_id) in _DEFAULT_PLANS_BY_ID:
        return _DEFAULT_PLANS_BY_ID[str(plan_id)]
    if duration_days is not None and int(duration_days) in _DEFAULT_PLANS_BY_DAYS:
        return _DEFAULT_PLANS_BY_DAYS[int(duration_days)]
    return None


def _tier_limit_for_days(duration_days: int | None) -> int | None:
    if duration_days is None:
        return None
    try:
        days = int(duration_days)
    except (TypeError, ValueError):
        return None
    if days <= 0:
        return None
    if days >= 365:
        return 100
    if days >= 180:
        return 50
    if days >= 90:
        return 35
    if days >= 28:
        return 20
    return 15


def _extract_days_from_plan_id(plan_id: str) -> int | None:
    pid = str(plan_id or "").strip().lower()
    if pid.endswith("d"):
        for part in pid.split("_"):
            if part.endswith("d") and part[:-1].isdigit():
                return int(part[:-1])
    return None


def resolve_plan_daily_limit(
    plan: dict[str, Any] | None,
    *,
    plan_id: str = "",
    duration_days: int | None = None,
    fallback: int = 15,
) -> int:
    """Return authoritative per-plan daily search quota (15/20/35/50/100)."""
    resolved_pid = plan_id or str((plan or {}).get("plan_id") or "")
    resolved_days = (
        duration_days
        if duration_days is not None
        else (plan or {}).get("duration_days")
    )
    if resolved_days is None and resolved_pid:
        resolved_days = _extract_days_from_plan_id(resolved_pid)
    if isinstance(plan, dict) and plan.get("daily_search_limit") is not None:
        try:
            val = int(plan["daily_search_limit"])
            if val > 0:
                return val
        except (TypeError, ValueError):
            pass
    default = get_default_plan(resolved_pid, resolved_days)
    if default and default.get("daily_search_limit"):
        return int(default["daily_search_limit"])
    bucket_limit = _tier_limit_for_days(resolved_days)
    if bucket_limit is not None:
        return bucket_limit
    return max(1, int(fallback))


def resolve_effective_premium_limit(
    prem_doc: dict[str, Any] | None,
    *,
    fallback: int = 15,
) -> int:
    """Resolve effective daily limit for a premium_users record, clamping legacy 250 to plan tier."""
    doc = prem_doc or {}
    plan_id = str(doc.get("plan_id") or "premium")
    raw_days = doc.get("duration_days")
    try:
        duration_days = int(raw_days) if raw_days is not None else None
    except (TypeError, ValueError):
        duration_days = None
    canonical = resolve_plan_daily_limit(
        None,
        plan_id=plan_id,
        duration_days=duration_days,
        fallback=fallback,
    )
    try:
        raw_limit = int(doc.get("daily_search_limit") or 0)
    except (TypeError, ValueError):
        raw_limit = 0
    if raw_limit <= 0 or (raw_limit == 250 and canonical != 250):
        return canonical
    return raw_limit


def resolve_plan_benefits(plan: dict[str, Any] | None) -> list[str]:
    """Return clean list of benefits for a plan, falling back to canonical defaults."""
    if isinstance(plan, dict):
        raw = plan.get("benefits")
        if isinstance(raw, list) and raw:
            return [str(item).strip() for item in raw if str(item).strip()]
        if isinstance(raw, str) and raw.strip():
            return [part.strip() for part in raw.split("·") if part.strip()]
        default = get_default_plan(str(plan.get("plan_id") or ""), plan.get("duration_days"))
        if default and isinstance(default.get("benefits"), list):
            return [str(item).strip() for item in default["benefits"] if str(item).strip()]
    return ["Fast Direct Delivery", "Priority Requests"]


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
    price_f = float(price)
    per_day = price_f / days
    is_exact = abs(round(price_f * 100) % days) == 0 and round(price_f * 100) == round(price_f, 2) * 100
    prefix = "" if is_exact else "~"
    return f"{prefix}{sym}{per_day:.2f}/day"


def plan_button_label(plan: dict[str, Any]) -> str:
    """Return crisp emoji button label such as '⭐ 7 Days — ₹35'."""
    days = int(plan.get("duration_days", 30))
    price = int(plan.get("price", 0))
    currency = str(plan.get("currency", "INR"))
    emoji = str(plan.get("emoji") or _PLAN_EMOJI_BY_DAYS.get(days, "💎"))
    return f"{emoji} {days} Days — {format_amount(price, currency)}"


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def format_plan_line(plan: dict[str, Any]) -> str:
    """Format an INR plan cleanly for inline listings without duplicate per-day badges."""
    name = escape_html(plan.get("name", "Plan"))
    days = int(plan.get("duration_days", 30))
    price = int(plan.get("price", 0))
    currency = str(plan.get("currency", "INR"))
    emoji = escape_html(str(plan.get("emoji") or _PLAN_EMOJI_BY_DAYS.get(days, "💎")))
    limit = resolve_plan_daily_limit(plan)
    benefits = " · ".join(escape_html(b) for b in resolve_plan_benefits(plan))
    amount_text = escape_html(format_amount(price, currency))
    per_day_raw = plan_per_day_text(price, days, currency)
    per_day = escape_html(per_day_raw)
    badge = str(plan.get("badge") or "").strip()
    if badge and badge.lstrip("~").lower() == per_day_raw.lstrip("~").lower():
        badge = ""
    badge_suffix = f" · <i>{escape_html(badge)}</i>" if badge else ""
    return (
        f"{emoji} <b>{name}</b> — <b>{amount_text}</b> ({per_day}){badge_suffix}\n"
        f"  Daily Quota: <b>{limit}</b> searches/day · {benefits}\n"
        f"  📺 Stream Online: <b>Up to {limit}/day</b> (uses your daily quota)"
    )


def format_topup_showcase_line(pack: dict[str, Any]) -> str:
    """Format a Search Top-Up pack line matching the upgraded wallet showcase UI."""
    base = int(pack.get("base_searches", 0))
    bonus = int(pack.get("bonus_searches", 0))
    total = int(pack.get("total_searches", base + bonus))
    price = int(pack.get("price", 0))
    orig_price = int(pack.get("original_price", 0) or 0)
    currency = str(pack.get("currency", "INR"))
    amount_text = escape_html(format_amount(price, currency))
    if orig_price > price:
        orig_text = escape_html(format_amount(orig_price, currency))
        price_display = f"<s>{orig_text}</s> <b>{amount_text}</b>"
    else:
        price_display = f"<code>{amount_text}</code>"
    if bonus > 0:
        return (
            f"▸ ⚡ <b>{base} Searches</b> — {price_display}"
            f" 🎁 <i>(+{bonus} Free)</i> · <b>{total} total</b>"
        )
    return f"▸ ⚡ <b>{base} Searches</b> — {price_display} · <i>{total} total</i>"


_BENEFIT_EMOJI_MAP: dict[str, tuple[str, str]] = {
    "fast direct delivery": ("⚡", "Fast Delivery"),
    "fast delivery": ("⚡", "Fast Delivery"),
    "priority requests": ("🎯", "Priority Requests"),
    "admin support": ("🛡", "Admin Support"),
    "priority support": ("🛡", "Priority Support"),
    "faster uploads": ("🚀", "Faster Uploads"),
    "no wait queue": ("⏩", "No Wait Queue"),
    "full admin support": ("🛡", "Full Admin Support"),
    "website support": ("🌐", "Website Support"),
    "early access": ("⚡", "Early Access"),
    "full admin care": ("🛡", "Full Admin Care"),
    "premium user list": ("🏆", "VIP List"),
    "vip list": ("🏆", "VIP List"),
    "custom requests": ("🎯", "Custom Requests"),
}


def _decorate_benefit(raw_benefit: str) -> str:
    cleaned = str(raw_benefit or "").strip()
    mapped = _BENEFIT_EMOJI_MAP.get(cleaned.lower())
    if mapped:
        icon, label = mapped
        return f"{icon} {escape_html(label)}"
    return escape_html(cleaned)


def format_plan_showcase_line(plan: dict[str, Any]) -> str:
    """Format a plan entry matching the upgraded Premium Subscription Plans showcase UI."""
    raw_name = str(plan.get("name", "Plan")).strip()
    # Avoid duplicating duration when plan name is formatted like "Starter — 7 Days"
    short_name = raw_name.split("—", 1)[0].strip() if "—" in raw_name else raw_name
    days = int(plan.get("duration_days", 30))
    price = int(plan.get("price", 0))
    currency = str(plan.get("currency", "INR"))
    emoji = escape_html(str(plan.get("emoji") or _PLAN_EMOJI_BY_DAYS.get(days, "💎")))
    limit = resolve_plan_daily_limit(plan)
    benefits = " · ".join(_decorate_benefit(b) for b in resolve_plan_benefits(plan))
    amount_text = escape_html(format_amount(price, currency))
    per_day_raw = plan_per_day_text(price, days, currency)
    per_day = escape_html(per_day_raw)
    badge = str(plan.get("badge") or "").strip()
    if badge and badge.lstrip("~").lower() == per_day_raw.lstrip("~").lower():
        badge = ""
    badge_suffix = f" · <i>{escape_html(badge)}</i>" if badge else ""
    return (
        f"{emoji} <b>{escape_html(short_name)}</b> · <code>{days} Days</code> — "
        f"<b>{amount_text}</b> (<code>{per_day}</code>){badge_suffix}\n"
        f"  ▸ 🔍 {limit} searches/day · 📺 Up to {limit} streams/day\n"
        f"  ▸ {benefits}"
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
