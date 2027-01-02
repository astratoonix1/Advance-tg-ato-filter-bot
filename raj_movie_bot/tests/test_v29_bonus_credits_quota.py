# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Regression tests verifying bonus_credits count toward search quota & low-credit alerts."""

from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from database.repositories import DatabaseRepositories
from handlers.admin.users import cb_user_adjust_bonus_credits, handle_bonus_credits_input
from handlers.user.account import _build_account_text
from services.lucky_offer import compute_total_remaining, maybe_send_low_credit_reminder
from services.premium import PremiumService


class _FakeUsersCol:
    def __init__(self, doc: dict) -> None:
        self.doc = dict(doc)

    async def find_one(self, filt: dict, proj: dict | None = None):
        if int(self.doc.get("user_id", -1)) != int(filt.get("user_id", -2)):
            return None
        return dict(self.doc)

    async def update_one(self, filt: dict, update: dict, upsert: bool = False) -> None:
        if "$set" in update:
            self.doc.update(update["$set"])
        if "$inc" in update:
            for k, v in update["$inc"].items():
                self.doc[k] = int(self.doc.get(k, 0) or 0) + int(v)

    async def find_one_and_update(self, filt: dict, update: dict, return_document=None, upsert: bool = False):
        if int(self.doc.get("user_id", -1)) != int(filt.get("user_id", -2)):
            return None
        for k, cond in filt.items():
            if k == "user_id":
                continue
            if isinstance(cond, dict) and "$gte" in cond:
                if int(self.doc.get(k, 0) or 0) < int(cond["$gte"]):
                    return None
        if "$inc" in update:
            for k, v in update["$inc"].items():
                self.doc[k] = int(self.doc.get(k, 0) or 0) + int(v)
        if "$set" in update:
            self.doc.update(update["$set"])
        return dict(self.doc)


class _MemCache:
    def __init__(self) -> None:
        self.store: dict[str, object] = {}
        self.deleted: list[str] = []

    async def get_json(self, key: str):
        return self.store.get(key)

    async def set_json(self, key: str, value: object, ttl: int = 0) -> None:
        self.store[key] = value

    async def delete(self, key: str) -> None:
        self.deleted.append(key)
        self.store.pop(key, None)


class _FakeState:
    def __init__(self, data: dict | None = None) -> None:
        self.data = dict(data or {})

    async def get_data(self) -> dict:
        return dict(self.data)

    async def clear(self) -> None:
        self.data.clear()


def _make_settings(free_limit: int = 15, prem_limit: int = 250) -> SimpleNamespace:
    return SimpleNamespace(
        owner_id=1,
        all_admin_ids=(1,),
        admin_ids=(),
        free_daily_search_limit=free_limit,
        premium_daily_search_limit=prem_limit,
        history_limit_free=5,
        history_limit_premium=50,
        lucky_offer_bonus_min=1,
        lucky_offer_bonus_max=5,
        lucky_offer_discounts=(10,),
        lucky_offer_expiry_minutes=60,
        movie_group_link="",
        update_channel_link="",
        support_group_link="",
        creator_name="Raj Dev",
        creator_username="raj_dev_01",
        creator_url="https://t.me/raj_dev_01",
        creator_movie_group="",
        creator_update_channel="",
        creator_support_group="",
    )


def _make_repos(users_col: _FakeUsersCol, *, used_today: int = 15, daily_limit: int = 15) -> DatabaseRepositories:
    repos = DatabaseRepositories({"users": users_col})  # type: ignore[arg-type]
    usage = {"count": used_today}

    async def _get_setting(key: str, default=None):
        if key == "runtime_flags":
            return {"free_daily_search_limit": daily_limit, "premium_daily_search_limit": 250}
        return default

    async def _get_daily_usage(user_id: int, date_key: str) -> int:
        return usage["count"]

    async def _try_consume_daily_usage(user_id: int, limit: int, date_key: str | None = None):
        if usage["count"] >= limit:
            return False, usage["count"]
        usage["count"] += 1
        return True, usage["count"]

    repos.get_setting = AsyncMock(side_effect=_get_setting)  # type: ignore[method-assign]
    repos.get_daily_usage = AsyncMock(side_effect=_get_daily_usage)  # type: ignore[method-assign]
    repos.try_consume_daily_usage = AsyncMock(side_effect=_try_consume_daily_usage)  # type: ignore[method-assign]
    repos.get_premium = AsyncMock(return_value=None)  # type: ignore[method-assign]
    repos.get_user_trial = AsyncMock(return_value=None)  # type: ignore[method-assign]
    repos.is_admin = AsyncMock(return_value=False)  # type: ignore[method-assign]
    repos.log_activity = AsyncMock()  # type: ignore[method-assign]
    repos.get_or_create_lucky_offer = AsyncMock(return_value=None)  # type: ignore[method-assign]
    return repos


class TestBonusCreditsQuota(unittest.IsolatedAsyncioTestCase):
    async def test_daily_exhausted_with_bonus_credits_allows_and_consumes_bonus_first(self) -> None:
        uid = 6247015342
        col = _FakeUsersCol(
            {
                "user_id": uid,
                "first_name": "Tester",
                "bonus_credits": 11,
                "extra_searches": 2,
                "daily_searches": 15,
                "total_searches": 15,
            }
        )
        repos = _make_repos(col, used_today=15, daily_limit=15)
        svc = PremiumService(repos, _make_settings(free_limit=15))  # type: ignore[arg-type]

        allowed_check, info_check = await svc.check_search_allowed(uid, handler="test_check")
        self.assertTrue(allowed_check)
        self.assertEqual(info_check["remaining"], 0)
        self.assertEqual(info_check["bonus_credits"], 11)
        self.assertEqual(info_check["extra_searches"], 2)
        self.assertEqual(info_check["top_up_credits"], 2)
        self.assertEqual(compute_total_remaining(info_check), 13)

        allowed, info = await svc.consume_request(uid, handler="test_search")
        self.assertTrue(allowed)
        self.assertTrue(info["used_from_extra"])
        self.assertEqual(info["credit_source"], "bonus")
        self.assertEqual(info["bonus_credits"], 10)
        self.assertEqual(info["extra_searches"], 2)
        self.assertEqual(col.doc["bonus_credits"], 10)
        self.assertEqual(col.doc["extra_searches"], 2)
        self.assertEqual(compute_total_remaining(info), 12)

        # Drain remaining bonus_credits, then verify fallback consumes extra_searches (top-up)
        col.doc["bonus_credits"] = 0
        allowed2, info2 = await svc.consume_request(uid, handler="test_search_topup")
        self.assertTrue(allowed2)
        self.assertEqual(info2["credit_source"], "extra")
        self.assertEqual(info2["bonus_credits"], 0)
        self.assertEqual(info2["extra_searches"], 1)
        self.assertEqual(col.doc["extra_searches"], 1)

        # Drain last top-up -> now BLOCK
        col.doc["extra_searches"] = 0
        allowed3, info3 = await svc.consume_request(uid, handler="test_search_empty")
        self.assertFalse(allowed3)
        self.assertEqual(compute_total_remaining(info3), 0)

    async def test_low_credit_alert_respects_combined_daily_bonus_topup(self) -> None:
        bot = MagicMock()
        bot.send_message = AsyncMock(return_value=SimpleNamespace(message_id=1, chat=SimpleNamespace(id=123)))
        repos = MagicMock()
        repos.get_or_create_lucky_offer = AsyncMock(return_value=None)
        settings = _make_settings()

        # Daily 0 + bonus 11 + top-up 0 = 11 -> NO alert
        await maybe_send_low_credit_reminder(
            bot,
            chat_id=123,
            user_id=123,
            tier_info={"tier": "free", "remaining": 0, "bonus_credits": 11, "extra_searches": 0, "top_up_credits": 0},
            repos=repos,
            settings=settings,
            auto_delete_seconds=0,
        )
        bot.send_message.assert_not_awaited()

        # Daily 0 + bonus 2 + top-up 1 = 3 -> NO alert
        await maybe_send_low_credit_reminder(
            bot,
            chat_id=123,
            user_id=123,
            tier_info={"tier": "free", "remaining": 0, "bonus_credits": 2, "extra_searches": 1, "top_up_credits": 1},
            repos=repos,
            settings=settings,
            auto_delete_seconds=0,
        )
        bot.send_message.assert_not_awaited()

        # Daily 0 + bonus 1 + top-up 1 = 2 -> ALERT
        await maybe_send_low_credit_reminder(
            bot,
            chat_id=123,
            user_id=123,
            tier_info={"tier": "free", "remaining": 0, "bonus_credits": 1, "extra_searches": 1, "top_up_credits": 1},
            repos=repos,
            settings=settings,
            auto_delete_seconds=0,
        )
        self.assertEqual(bot.send_message.await_count, 1)

        # Daily 0 + bonus 1 + top-up 0 = 1 -> ALERT
        await maybe_send_low_credit_reminder(
            bot,
            chat_id=123,
            user_id=123,
            tier_info={"tier": "free", "remaining": 0, "bonus_credits": 1, "extra_searches": 0, "top_up_credits": 0},
            repos=repos,
            settings=settings,
            auto_delete_seconds=0,
        )
        self.assertEqual(bot.send_message.await_count, 2)

        # Daily 0 + bonus 0 + top-up 0 = 0 -> ALERT
        await maybe_send_low_credit_reminder(
            bot,
            chat_id=123,
            user_id=123,
            tier_info={"tier": "free", "remaining": 0, "bonus_credits": 0, "extra_searches": 0, "top_up_credits": 0},
            repos=repos,
            settings=settings,
            auto_delete_seconds=0,
        )
        self.assertEqual(bot.send_message.await_count, 3)

    async def test_compute_total_remaining_no_double_count_and_backward_compat(self) -> None:
        self.assertEqual(
            compute_total_remaining({"tier": "free", "remaining": 0, "bonus_credits": 5, "extra_searches": 3, "top_up_credits": 3}),
            8,
        )
        # Legacy dict with only remaining + extra_searches
        self.assertEqual(compute_total_remaining({"tier": "free", "remaining": 1, "extra_searches": 2}), 3)
        # Dict with bonus_credits + extra_searches (no top_up_credits)
        self.assertEqual(compute_total_remaining({"tier": "free", "remaining": 0, "bonus_credits": 4, "extra_searches": 2}), 6)
        self.assertIsNone(compute_total_remaining({"tier": "admin", "is_exempt": True}))

    async def test_admin_bonus_credit_adjust_invalidates_cache_and_unblocks_immediately(self) -> None:
        uid = 6247015342
        col = _FakeUsersCol(
            {
                "user_id": uid,
                "first_name": "Raj",
                "bonus_credits": 0,
                "extra_searches": 0,
                "daily_searches": 15,
                "total_searches": 15,
            }
        )
        repos = _make_repos(col, used_today=15, daily_limit=15)
        cache = _MemCache()
        await cache.set_json(f"user_cache:{uid}", {"stale": True})
        await cache.set_json(f"quota_cache:{uid}", {"used": 15, "limit": 15})
        settings = _make_settings(free_limit=15)
        svc = PremiumService(repos, settings, cache=cache)  # type: ignore[arg-type]

        # Initially blocked at 15/15 with 0 bonus credits
        ok_before, _ = await svc.check_search_allowed(uid, handler="before_bonus")
        self.assertFalse(ok_before)

        # Admin gives +5 bonus credits via inline button
        cb = SimpleNamespace(
            data=f"users:bcred:{uid}:5",
            from_user=SimpleNamespace(id=1, first_name="Owner"),
            message=SimpleNamespace(
                chat=SimpleNamespace(id=1, type="private"),
                message_id=20,
                text="more",
                caption=None,
                photo=None,
                video=None,
                animation=None,
                document=None,
                edit_text=AsyncMock(),
                answer=AsyncMock(),
            ),
            answer=AsyncMock(),
        )
        await cb_user_adjust_bonus_credits(cb, repos, settings, cache=cache)  # type: ignore[arg-type]
        self.assertIsNone(await cache.get_json(f"user_cache:{uid}"))
        self.assertIsNone(await cache.get_json(f"quota_cache:{uid}"))
        self.assertEqual(col.doc["bonus_credits"], 5)

        # Immediately allowed!
        ok_after, info_after = await svc.check_search_allowed(uid, handler="after_bonus")
        self.assertTrue(ok_after)
        self.assertEqual(compute_total_remaining(info_after), 5)

        # Custom FSM +6 -> 11 total
        msg_fsm = SimpleNamespace(text="+6", answer=AsyncMock())
        await handle_bonus_credits_input(msg_fsm, _FakeState({"target_uid": uid}), repos, settings, cache=cache)  # type: ignore[arg-type]
        self.assertEqual(col.doc["bonus_credits"], 11)

        # Profile displays combined bonus + top-up credits
        profile_txt = await _build_account_text(uid, "Raj", "", "en", svc)
        self.assertIn("Bonus / Top-Up Credits: <b>11</b>", profile_txt)

        # -5 button reduces to 6
        cb.data = f"users:bcred:{uid}:-5"
        await cb_user_adjust_bonus_credits(cb, repos, settings, cache=cache)  # type: ignore[arg-type]
        self.assertEqual(col.doc["bonus_credits"], 6)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
