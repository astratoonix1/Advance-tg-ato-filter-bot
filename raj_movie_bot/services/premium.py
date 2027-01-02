# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Premium membership limits, atomic IST daily quota tracking, and fail-closed diagnostics."""

from __future__ import annotations

import logging
from typing import Any

from config import Settings
from database.repositories import DatabaseRepositories
from localization.manager import tr
from utils.time_utils import ensure_utc, today_key, utc_now

logger = logging.getLogger(__name__)
QUOTA_RESET_NOTE = "12:00 AM IST"
QUOTA_ERROR_TEXT = "⚠️ Unable to verify your daily quota right now. Please try again shortly."

PLAN_DISPLAY_NAMES: dict[str, str] = {
    "plan_7d": "Weekly Premium",
    "plan_30d": "Monthly Premium",
    "plan_90d": "Quarterly Premium",
    "plan_180d": "Half-Yearly Premium",
    "plan_365d": "Yearly Premium",
}


def is_tier_premium_active(tier_info: dict[str, Any] | None) -> bool:
    """Return True when tier_info represents an active Premium, Trial, or Admin user."""
    if not isinstance(tier_info, dict):
        return False
    if "is_premium_active" in tier_info:
        return bool(tier_info.get("is_premium_active"))
    if bool(tier_info.get("is_premium")) or bool(tier_info.get("is_exempt")):
        return True
    return str(tier_info.get("tier") or "") in ("premium", "admin")


def format_quota_exceeded_text(
    limit: int,
    *,
    is_premium_active: bool = False,
    t: Any | None = None,
) -> str:
    """Return smart quota-exceeded copy: Premium upsell for Free/Expired, Top-Up upsell for Active Premium."""
    safe_limit = max(1, int(limit))
    if is_premium_active:
        return tr(
            t,
            "quota_exceeded_premium_text",
            "<b>⛔ 𝗗𝗔𝗜𝗟𝗬 𝗤𝗨𝗢𝗧𝗔 𝗥𝗘𝗔𝗖𝗛𝗘𝗗</b>\n━━━━━━━━━━━━━━━━\n"
            "You have used all <b>{limit}/{limit}</b> daily searches for today "
            "(resets at {reset_note}).\n"
            "⚡ Grab <b>Top-Up Credits</b> — never resets at midnight, works after daily quota &amp; for Watch Online!",
            limit=safe_limit,
            reset_note=QUOTA_RESET_NOTE,
        )
    return tr(
        t,
        "quota_exceeded_text",
        "<b>⛔ 𝗤𝗨𝗢𝗧𝗔 𝗘𝗫𝗖𝗘𝗘𝗗𝗘𝗗</b>\n━━━━━━━━━━━━━━━━\n⛔ <b>Your free quota has expired.</b>\n"
        "You have used all <b>{limit}/{limit}</b> free requests for today. "
        "Please try again tomorrow (resets at {reset_note}), "
        "or upgrade to a <b>Premium Plan</b> for <b>220 min file save</b>, <b>Watch Online streaming</b>, "
        "&amp; a higher daily search limit!",
        limit=safe_limit,
        reset_note=QUOTA_RESET_NOTE,
    )


def _log_quota_decision(
    *,
    user_id: int,
    is_owner_or_admin: bool,
    bot_premium: bool,
    used: int,
    limit: int,
    date_key: str,
    handler: str,
    allowed: bool,
    bonus_credits: int = 0,
    top_up_credits: int = 0,
) -> None:
    """Emit structured server-side quota diagnostic line for hosting logs."""
    decision = "ALLOW" if allowed else "BLOCK"
    logger.info(
        "[QUOTA] user_id=%s is_owner_or_admin=%s bot_premium=%s used=%s/%s date=%s handler=%s decision=%s bonus=%s topup=%s",
        int(user_id),
        bool(is_owner_or_admin),
        bool(bot_premium),
        int(used),
        int(limit),
        date_key,
        handler or "unknown",
        decision,
        max(0, int(bonus_credits)),
        max(0, int(top_up_credits)),
    )


def _fail_closed_info(limit: int = 3) -> dict[str, Any]:
    safe_limit = max(1, int(limit))
    return {
        "tier": "free",
        "is_premium": False,
        "is_premium_active": False,
        "is_exempt": False,
        "badge": "FREE",
        "daily_limit": safe_limit,
        "used_today": safe_limit,
        "remaining": 0,
        "expires_at": None,
        "plan_id": "free",
        "plan_name": "Free Plan",
        "is_trial": False,
        "time_left_seconds": None,
        "reset_note": QUOTA_RESET_NOTE,
        "history_limit": 0,
        "extra_searches": 0,
        "bonus_credits": 0,
        "top_up_credits": 0,
        "error": True,
    }


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class PremiumService:
    """Enforces Free (default 3/day IST) vs bot-DB Premium/Admin quotas fail-closed.

    NOTE: Telegram's built-in ``from_user.is_premium`` is NEVER consulted. Only
    ``OWNER_ID``/``ADMIN_IDS`` and active MongoDB ``premium_users`` records with
    ``active=True`` and ``expires_at > utc_now()`` are exempt.
    """

    def __init__(self, repos: DatabaseRepositories, settings: Settings, cache: Any | None = None) -> None:
        self._repos = repos
        self._settings = settings
        self._cache = cache

    async def _get_bonus_credits(self, user_id: int) -> int:
        fn = getattr(self._repos, "get_bonus_credits", None)
        if not callable(fn):
            return 0
        try:
            return max(0, int((await fn(int(user_id))) or 0))
        except (TypeError, ValueError):
            return 0

    async def _try_consume_bonus_credit(self, user_id: int) -> tuple[bool, int]:
        fn = getattr(self._repos, "try_consume_bonus_credit", None)
        if not callable(fn):
            return False, 0
        ok, new_bal = await fn(int(user_id))
        return bool(ok), max(0, int(new_bal or 0))

    async def _try_consume_overflow_credit(
        self,
        user_id: int,
        info: dict[str, Any],
        *,
        allow_topup: bool = True,
    ) -> tuple[bool, int, int, str]:
        """Consume 1 credit from bonus_credits first, then extra_searches (top-up) only if allow_topup is True."""
        bonus_left = max(0, int(info.get("bonus_credits") or 0))
        extra_left = max(0, int(info.get("extra_searches") or 0))
        bonus_ok, new_bonus = await self._try_consume_bonus_credit(user_id)
        if bonus_ok:
            return True, new_bonus, extra_left, "bonus"
        bonus_left = new_bonus
        if not allow_topup:
            return False, bonus_left, extra_left, ""
        extra_ok, new_extra = await self._repos.try_consume_extra_search(int(user_id))
        return bool(extra_ok), bonus_left, max(0, int(new_extra or 0)), ("extra" if extra_ok else "")

    async def invalidate_user_cache(self, user_id: int) -> None:
        """Invalidate user, quota, and premium caches for a user."""
        from services.cache import invalidate_user_caches

        await invalidate_user_caches(self._cache, int(user_id))

    def _is_privileged(self, user_id: int, is_admin: bool = False) -> bool:
        if is_admin:
            return True
        uid = int(user_id)
        if uid == int(self._settings.owner_id):
            return True
        return uid in {int(aid) for aid in self._settings.all_admin_ids}

    async def _get_limits(self) -> tuple[int, int]:
        flags = await self._repos.get_setting("runtime_flags", {}) or {}
        raw_free = flags.get("free_daily_search_limit")
        if raw_free is None:
            raw_free = self._settings.free_daily_search_limit or 3
        try:
            free_limit = max(1, int(raw_free))
        except (TypeError, ValueError):
            free_limit = 3

        raw_prem = flags.get("premium_daily_search_limit")
        if raw_prem is None:
            raw_prem = self._settings.premium_daily_search_limit or 30
        try:
            default_premium_limit = max(1, int(raw_prem))
        except (TypeError, ValueError):
            default_premium_limit = 30
        return free_limit, default_premium_limit

    async def _resolve_plan_name(self, plan_id: str) -> str:
        pid = str(plan_id or "premium").strip()
        if pid in PLAN_DISPLAY_NAMES:
            return PLAN_DISPLAY_NAMES[pid]
        if pid.startswith("promo_"):
            return f"Promo Premium ({pid[6:]})"
        if hasattr(self._repos, "get_plan"):
            try:
                plan_doc = await self._repos.get_plan(pid)
                if isinstance(plan_doc, dict) and plan_doc.get("name"):
                    return str(plan_doc["name"])
            except Exception:
                pass
        return "Premium Plan"

    async def maybe_activate_free_trial(self, user_id: int, is_admin: bool = False) -> dict[str, Any] | None:
        """Auto-grant one-time Free Trial to an eligible user if Admin enabled it.

        Never overwrites an active paid premium plan or re-grants to a user who
        already used their trial.
        """
        uid = int(user_id)
        if uid <= 0 or self._is_privileged(uid, is_admin=is_admin):
            return None
        if not hasattr(self._repos, "get_free_trial_config") or not hasattr(self._repos, "grant_free_trial"):
            return None
        try:
            cfg = await self._repos.get_free_trial_config()
            if not cfg.get("enabled") or int(cfg.get("duration_seconds") or 0) <= 0:
                return None
            prem = await self._repos.get_premium(uid)
            if prem:
                return None
            if hasattr(self._repos, "get_user_trial"):
                existing = await self._repos.get_user_trial(uid)
                if existing and existing.get("trial_used"):
                    return None
            _, default_premium_limit = await self._get_limits()
            cfg_limit = int(cfg.get("daily_search_limit") or cfg.get("daily_limit") or 0)
            trial_limit = cfg_limit if cfg_limit > 0 else default_premium_limit
            granted = await self._repos.grant_free_trial(
                uid,
                duration_seconds=int(cfg["duration_seconds"]),
                daily_limit=trial_limit,
            )
            return granted or None
        except Exception:
            logger.exception("Free trial auto-activation failed for user_id=%s", uid)
            return None

    async def get_user_tier_info(self, user_id: int, is_admin: bool = False) -> dict[str, Any]:
        """Return effective tier, real-time IST daily usage, remaining quota, and expiry."""
        free_limit, default_premium_limit = await self._get_limits()
        day = today_key()
        used = await self._repos.get_daily_usage(int(user_id), day)
        extra_searches = await self._repos.get_extra_searches(int(user_id))
        bonus_credits = await self._get_bonus_credits(int(user_id))

        if self._is_privileged(user_id, is_admin=is_admin):
            return {
                "tier": "admin",
                "is_premium": True,
                "is_premium_active": True,
                "is_exempt": True,
                "is_trial": False,
                "badge": "ADMIN",
                "daily_limit": 999999,
                "used_today": used,
                "remaining": 999999,
                "extra_searches": extra_searches,
                "bonus_credits": bonus_credits,
                "top_up_credits": extra_searches,
                "expires_at": None,
                "time_left_seconds": None,
                "plan_id": "admin",
                "plan_name": "Admin",
                "reset_note": QUOTA_RESET_NOTE,
                "history_limit": self._settings.history_limit_premium,
            }

        prem = await self._repos.get_premium(int(user_id))
        if prem:
            try:
                raw_prem_limit = int(prem.get("daily_search_limit") or 0)
            except (TypeError, ValueError):
                raw_prem_limit = 0
            # Clamp stale legacy 250 default stored on existing MongoDB docs down to the current configured limit
            if raw_prem_limit <= 0 or (raw_prem_limit == 250 and default_premium_limit < 250):
                limit = default_premium_limit
            else:
                limit = max(default_premium_limit, raw_prem_limit)
            plan_id = str(prem.get("plan_id", "premium"))
            plan_name = await self._resolve_plan_name(plan_id)
            expires_at = ensure_utc(prem.get("expires_at"))
            time_left_seconds = (
                max(0, int((expires_at - utc_now()).total_seconds())) if expires_at is not None else None
            )
            return {
                "tier": "premium",
                "is_premium": True,
                "is_premium_active": True,
                "is_exempt": False,
                "is_trial": False,
                "badge": "PREMIUM",
                "daily_limit": limit,
                "used_today": used,
                "remaining": max(0, limit - used),
                "extra_searches": extra_searches,
                "bonus_credits": bonus_credits,
                "top_up_credits": extra_searches,
                "expires_at": prem.get("expires_at"),
                "time_left_seconds": time_left_seconds,
                "plan_id": plan_id,
                "plan_name": plan_name,
                "reset_note": QUOTA_RESET_NOTE,
                "history_limit": self._settings.history_limit_premium,
            }

        from services.stream_links import get_active_trial_record

        trial = await get_active_trial_record(self._repos, int(user_id))
        if trial is not None:
            trial_exp = ensure_utc(trial.get("trial_expires_at"))
            now = utc_now()
            raw_limit = int(
                trial.get("daily_search_limit")
                or trial.get("custom_daily_limit")
                or trial.get("trial_daily_limit")
                or 0
            )
            limit = raw_limit if raw_limit > 0 else default_premium_limit
            return {
                "tier": "premium",
                "is_premium": True,
                "is_premium_active": True,
                "is_exempt": False,
                "is_trial": True,
                "badge": "TRIAL",
                "daily_limit": limit,
                "used_today": used,
                "remaining": max(0, limit - used),
                "extra_searches": extra_searches,
                "bonus_credits": bonus_credits,
                "top_up_credits": extra_searches,
                "expires_at": trial_exp,
                "time_left_seconds": max(0, int((trial_exp - now).total_seconds())) if trial_exp else 0,
                "plan_id": "free_trial",
                "plan_name": "Free Trial",
                "reset_note": QUOTA_RESET_NOTE,
                "history_limit": self._settings.history_limit_premium,
            }

        return {
            "tier": "free",
            "is_premium": False,
            "is_premium_active": False,
            "is_exempt": False,
            "is_trial": False,
            "badge": "FREE",
            "daily_limit": free_limit,
            "used_today": used,
            "remaining": max(0, free_limit - used),
            "extra_searches": extra_searches,
            "bonus_credits": bonus_credits,
            "top_up_credits": extra_searches,
            "expires_at": None,
            "time_left_seconds": None,
            "plan_id": "free",
            "plan_name": "Free Plan",
            "reset_note": QUOTA_RESET_NOTE,
            "history_limit": self._settings.history_limit_free,
        }

    async def check_search_allowed(
        self,
        user_id: int,
        is_admin: bool = False,
        *,
        handler: str = "check",
    ) -> tuple[bool, dict[str, Any]]:
        """Non-mutating fail-closed quota check with diagnostic logging."""
        day = today_key()
        try:
            info = await self.get_user_tier_info(user_id, is_admin=is_admin)
            is_priv = info["tier"] == "admin"
            is_bot_prem = info["tier"] == "premium"
            is_prem_active = bool(info.get("is_premium_active", is_bot_prem or is_priv))
            has_usable_topup = is_prem_active and int(info.get("extra_searches", 0) or 0) > 0
            allowed = (
                True
                if info.get("is_exempt")
                else (
                    info["remaining"] > 0
                    or info.get("bonus_credits", 0) > 0
                    or has_usable_topup
                )
            )
            _log_quota_decision(
                user_id=int(user_id),
                is_owner_or_admin=is_priv,
                bot_premium=is_bot_prem,
                used=int(info["used_today"]),
                limit=int(info["daily_limit"]),
                date_key=day,
                handler=handler,
                allowed=allowed,
                bonus_credits=int(info.get("bonus_credits", 0) or 0),
                top_up_credits=int(info.get("extra_searches", 0) or 0),
            )
            return allowed, info
        except Exception:
            logger.exception("Quota check failed closed for user_id=%s handler=%s", user_id, handler)
            fallback = _fail_closed_info(self._settings.free_daily_search_limit or 3)
            _log_quota_decision(
                user_id=int(user_id),
                is_owner_or_admin=False,
                bot_premium=False,
                used=int(fallback["used_today"]),
                limit=int(fallback["daily_limit"]),
                date_key=day,
                handler=handler,
                allowed=False,
            )
            return False, fallback

    async def consume_request(
        self,
        user_id: int,
        is_admin: bool = False,
        *,
        handler: str = "consume",
    ) -> tuple[bool, dict[str, Any]]:
        """Atomically check & consume 1 IST daily request unit (strictly fail-closed).

        OWNER_ID, ADMIN_IDS, and active MongoDB bot Premium users are always exempt.
        """
        day = today_key()
        try:
            info = await self.get_user_tier_info(user_id, is_admin=is_admin)
            if info["tier"] == "admin":
                _log_quota_decision(
                    user_id=int(user_id),
                    is_owner_or_admin=True,
                    bot_premium=False,
                    used=int(info["used_today"]),
                    limit=int(info["daily_limit"]),
                    date_key=day,
                    handler=handler,
                    allowed=True,
                )
                return True, info

            if info["tier"] == "premium":
                allowed, new_count = await self._repos.try_consume_daily_usage(
                    int(user_id),
                    int(info["daily_limit"]),
                    date_key=day,
                )
                updated = dict(info)
                updated["used_today"] = int(new_count)
                updated["remaining"] = max(0, int(info["daily_limit"]) - int(new_count))
                updated["used_from_extra"] = False
                updated["credit_source"] = "daily" if allowed else ""
                if not allowed:
                    overflow_ok, new_bonus, new_extra, src = await self._try_consume_overflow_credit(
                        int(user_id),
                        info,
                        allow_topup=True,
                    )
                    updated["bonus_credits"] = int(new_bonus)
                    updated["extra_searches"] = int(new_extra)
                    updated["top_up_credits"] = int(new_extra)
                    if overflow_ok:
                        allowed = True
                        updated["used_from_extra"] = True
                        updated["credit_source"] = src
                _log_quota_decision(
                    user_id=int(user_id),
                    is_owner_or_admin=False,
                    bot_premium=True,
                    used=int(new_count),
                    limit=int(info["daily_limit"]),
                    date_key=day,
                    handler=handler,
                    allowed=bool(allowed),
                    bonus_credits=int(updated.get("bonus_credits", 0) or 0),
                    top_up_credits=int(updated.get("extra_searches", 0) or 0),
                )
                return bool(allowed), updated

            allowed, new_count = await self._repos.try_consume_daily_usage(
                int(user_id),
                int(info["daily_limit"]),
                date_key=day,
            )
            updated = dict(info)
            updated["used_today"] = int(new_count)
            updated["remaining"] = max(0, int(info["daily_limit"]) - int(new_count))
            updated["used_from_extra"] = False
            updated["credit_source"] = "daily" if allowed else ""
            if not allowed:
                # Non-premium / expired users keep top_up_credits locked in wallet; bonus_credits remain unchanged.
                overflow_ok, new_bonus, new_extra, src = await self._try_consume_overflow_credit(
                    int(user_id),
                    info,
                    allow_topup=False,
                )
                updated["bonus_credits"] = int(new_bonus)
                updated["extra_searches"] = int(new_extra)
                updated["top_up_credits"] = int(new_extra)
                if overflow_ok:
                    allowed = True
                    updated["used_from_extra"] = True
                    updated["credit_source"] = src
            _log_quota_decision(
                user_id=int(user_id),
                is_owner_or_admin=False,
                bot_premium=False,
                used=int(new_count),
                limit=int(info["daily_limit"]),
                date_key=day,
                handler=handler,
                allowed=bool(allowed),
                bonus_credits=int(updated.get("bonus_credits", 0) or 0),
                top_up_credits=int(updated.get("extra_searches", 0) or 0),
            )
            return bool(allowed), updated
        except Exception:
            logger.exception("Quota consume failed closed for user_id=%s handler=%s", user_id, handler)
            fallback = _fail_closed_info(self._settings.free_daily_search_limit or 3)
            _log_quota_decision(
                user_id=int(user_id),
                is_owner_or_admin=False,
                bot_premium=False,
                used=int(fallback["used_today"]),
                limit=int(fallback["daily_limit"]),
                date_key=day,
                handler=handler,
                allowed=False,
            )
            return False, fallback

    async def refund_request(self, user_id: int, is_admin: bool = False) -> None:
        """Refund 1 quota unit when an operation could not deliver (e.g. PM forbidden)."""
        try:
            if self._is_privileged(user_id, is_admin=is_admin):
                return
            prem = await self._repos.get_premium(int(user_id))
            if prem:
                return
            await self._repos.decrement_daily_usage(int(user_id), date_key=today_key())
        except Exception:
            logger.exception("Quota refund failed for user_id=%s", user_id)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
