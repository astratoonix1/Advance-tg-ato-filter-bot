# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for AI voice cooldown, Referral System, Daily Streak, Promo Codes, and Expiry Reminder."""

from __future__ import annotations

import asyncio
import copy
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Ensure stub aiogram modules exist before importing handlers/services (same pattern as test_features_v5)
import test_features_v5  # noqa: F401, E402

from pymongo.errors import DuplicateKeyError  # noqa: E402

from config import load_settings  # noqa: E402
from database.collections import ALL_COLLECTIONS, Collections  # noqa: E402
from database.repositories import DatabaseRepositories  # noqa: E402
from keyboards.user_kb import account_menu_keyboard  # noqa: E402


class _FakeUpdateResult:
    def __init__(self, modified_count: int) -> None:
        self.modified_count = modified_count


def _match_filter(doc: dict, filt: dict) -> bool:
    for key, cond in filt.items():
        if key == "$expr":
            # Support only {"$lt": ["$uses_count", "$max_uses"]}
            lt = cond.get("$lt")
            if lt and len(lt) == 2:
                left = doc.get(lt[0].lstrip("$"), 0)
                right = doc.get(lt[1].lstrip("$"), 0)
                if not (left < right):
                    return False
            continue
        val = doc.get(key)
        if isinstance(cond, dict):
            if "$in" in cond and val not in cond["$in"]:
                return False
            if "$gt" in cond and not (val is not None and val > cond["$gt"]):
                return False
            if "$lte" in cond and not (val is not None and val <= cond["$lte"]):
                return False
            if "$ne" in cond:
                target = cond["$ne"]
                if isinstance(val, list):
                    if target in val:
                        return False
                elif val == target:
                    return False
        else:
            if val != cond:
                return False
    return True


def _apply_update(doc: dict, update: dict, *, is_insert: bool = False) -> None:
    if is_insert and "$setOnInsert" in update:
        for k, v in update["$setOnInsert"].items():
            doc.setdefault(k, copy.deepcopy(v))
    for k, v in update.get("$set", {}).items():
        doc[k] = copy.deepcopy(v)
    for k, v in update.get("$inc", {}).items():
        doc[k] = int(doc.get(k, 0) or 0) + int(v)
    for k, v in update.get("$addToSet", {}).items():
        arr = doc.setdefault(k, [])
        if v not in arr:
            arr.append(v)


class _FakeCursor:
    def __init__(self, docs: list[dict]) -> None:
        self._docs = docs

    async def to_list(self, length: int = 200) -> list[dict]:
        return [copy.deepcopy(d) for d in self._docs[:length]]


class _FakeCollection:
    def __init__(self, unique_key: str = "") -> None:
        self.docs: list[dict] = []
        self.unique_key = unique_key

    async def find_one(self, filt: dict, projection=None):
        for doc in self.docs:
            if _match_filter(doc, filt):
                return copy.deepcopy(doc)
        return None

    def find(self, filt: dict):
        return _FakeCursor([d for d in self.docs if _match_filter(d, filt)])

    async def insert_one(self, doc: dict):
        if self.unique_key:
            for existing in self.docs:
                if existing.get(self.unique_key) == doc.get(self.unique_key):
                    raise DuplicateKeyError(f"Duplicate {self.unique_key}")
        self.docs.append(copy.deepcopy(doc))

    async def update_one(self, filt: dict, update: dict, upsert: bool = False):
        for doc in self.docs:
            if _match_filter(doc, filt):
                _apply_update(doc, update, is_insert=False)
                return _FakeUpdateResult(1)
        if upsert:
            new_doc: dict = {}
            _apply_update(new_doc, update, is_insert=True)
            self.docs.append(new_doc)
            return _FakeUpdateResult(1)
        return _FakeUpdateResult(0)

    async def find_one_and_update(self, filt: dict, update: dict, upsert: bool = False, return_document=None):
        from pymongo import ReturnDocument

        for doc in self.docs:
            if _match_filter(doc, filt):
                before = copy.deepcopy(doc)
                _apply_update(doc, update, is_insert=False)
                return before if return_document == ReturnDocument.BEFORE else copy.deepcopy(doc)
        if upsert:
            new_doc: dict = {}
            _apply_update(new_doc, update, is_insert=True)
            self.docs.append(new_doc)
            return None if return_document == ReturnDocument.BEFORE else copy.deepcopy(new_doc)
        return None


class _FakeDB:
    def __init__(self) -> None:
        self._cols: dict[str, _FakeCollection] = {
            Collections.USERS: _FakeCollection("user_id"),
            Collections.PROMO_CODES: _FakeCollection("code"),
            Collections.PREMIUM_USERS: _FakeCollection("user_id"),
        }

    def __getitem__(self, name: str) -> _FakeCollection:
        return self._cols.setdefault(name, _FakeCollection())


def _make_settings():
    with patch.dict(
        "os.environ",
        {
            "BOT_TOKEN": "123456:TESTTOKEN",
            "OWNER_ID": "12345",
            "MONGO_URI": "mongodb://localhost:27017",
        },
        clear=True,
    ):
        return load_settings(validate=True)


class TestGrowthFeatures(unittest.TestCase):
    def test_promo_collection_and_account_buttons(self) -> None:
        from handlers.user.growth import cb_free_credits_info, cb_free_credits_menu
        from keyboards.user_kb import file_delivery_keyboard, free_credits_keyboard, plans_keyboard

        self.assertIn(Collections.PROMO_CODES, ALL_COLLECTIONS)
        cfg = _make_settings()
        self.assertEqual(cfg.voice_guide_cooldown_seconds, 600)
        self.assertEqual(cfg.referral_reward_searches, 2)
        self.assertEqual(cfg.streak_reward_searches, 2)
        self.assertEqual(cfg.streak_target_days, 7)

        # Free Credits entry button appears on My Account, Premium Plans, and delivered movie file
        acc_kb = account_menu_keyboard(lambda k, **kw: k)
        acc_cbs = [btn.callback_data for row in acc_kb.inline_keyboard for btn in row]
        self.assertIn("menu:free_credits", acc_cbs)

        plans_kb = plans_keyboard([], lambda k, **kw: k)
        plans_cbs = [btn.callback_data for row in plans_kb.inline_keyboard for btn in row]
        self.assertIn("menu:free_credits", plans_cbs)

        deliv_kb = file_delivery_keyboard(
            movie_group="https://t.me/g",
            update_channel="https://t.me/u",
            stream_callback="stream:fp_1",
        )
        self.assertEqual(len(deliv_kb.inline_keyboard), 2)
        self.assertEqual(deliv_kb.inline_keyboard[0][1].callback_data, "fmore:open")
        deliv_expanded = file_delivery_keyboard(
            movie_group="https://t.me/g",
            update_channel="https://t.me/u",
            stream_callback="stream:fp_1",
            expanded=True,
        )
        exp_cbs = [getattr(btn, "callback_data", None) for row in deliv_expanded.inline_keyboard for btn in row]
        self.assertIn("menu:free_credits", exp_cbs)

        # Compact Free Credits hub layout: Row 1 has [Invite][Bonus][Redeem], Row 2 has [Info & Rules]
        fc_kb = free_credits_keyboard(from_file=False)
        self.assertEqual(
            [b.callback_data for b in fc_kb.inline_keyboard[0]],
            ["menu:referral", "menu:claim", "menu:redeem"],
        )
        self.assertEqual(
            [b.callback_data for b in fc_kb.inline_keyboard[1]],
            ["menu:free_credits_info", "voice:bonus"],
        )
        self.assertEqual(fc_kb.inline_keyboard[2][0].callback_data, "menu:account")

        fc_file_kb = free_credits_keyboard(from_file=True)
        self.assertEqual(fc_file_kb.inline_keyboard[2][0].callback_data, "msg:close")

        async def _run_ui() -> None:
            # Tapped from a video/document message -> answers below without deleting movie file
            vid_msg = MagicMock(video=object(), document=None, photo=None, answer=AsyncMock())
            cb_vid = MagicMock(message=vid_msg, answer=AsyncMock())
            with patch("handlers.user.growth.safe_edit_or_send", new=AsyncMock()) as mock_edit:
                await cb_free_credits_menu(cb_vid, cfg)
            vid_msg.answer.assert_awaited_once()
            mock_edit.assert_not_awaited()
            self.assertEqual(
                vid_msg.answer.call_args.kwargs["reply_markup"].inline_keyboard[-1][0].callback_data,
                "msg:close",
            )

            # Tapped from text menu (Account/Premium) -> edits in place cleanly
            txt_msg = MagicMock(video=None, document=None, photo=None, animation=None, audio=None)
            cb_txt = MagicMock(message=txt_msg, answer=AsyncMock())
            with patch("handlers.user.growth.safe_edit_or_send", new=AsyncMock()) as mock_edit:
                await cb_free_credits_menu(cb_txt, cfg)
            mock_edit.assert_awaited_once()

            # Info & Rules screen covers all 4 sections
            cb_info = MagicMock(message=txt_msg, answer=AsyncMock())
            with patch("handlers.user.growth.safe_edit_or_send", new=AsyncMock()) as mock_edit:
                await cb_free_credits_info(cb_info, cfg)
            info_text = mock_edit.call_args.args[1]
            self.assertIn("Invite &amp; Earn", info_text)
            self.assertIn("Daily Bonus", info_text)
            self.assertIn("Promo / Redeem Code", info_text)
            self.assertIn("Plan Comparison", info_text)

        asyncio.run(_run_ui())

    def test_referral_system_anti_spam_and_first_search_reward(self) -> None:
        from handlers.user.growth import _build_referral_screen

        async def _run() -> None:
            db = _FakeDB()
            repos = DatabaseRepositories(db)  # type: ignore[arg-type]
            cfg = _make_settings()

            await db[Collections.USERS].insert_one({"user_id": 100, "extra_searches": 0, "total_searches": 5})
            await db[Collections.USERS].insert_one({"user_id": 200, "extra_searches": 0, "total_searches": 0})
            await db[Collections.USERS].insert_one({"user_id": 300, "extra_searches": 0, "total_searches": 3})

            # Self-referral blocked
            self.assertFalse(await repos.set_referred_by(100, 100))
            # Existing user who already searched cannot be retroactively referred
            self.assertFalse(await repos.set_referred_by(300, 100))
            # New user attributed once
            self.assertTrue(await repos.set_referred_by(200, 100))
            # Duplicate attribution blocked
            self.assertFalse(await repos.set_referred_by(200, 300))

            # First search awards referrer +2 Extra Top-Up Searches
            reward = await repos.claim_referral_reward(200, reward_searches=2)
            self.assertIsNotNone(reward)
            assert reward is not None
            self.assertEqual(reward["referrer_id"], 100)
            self.assertEqual(reward["reward_searches"], 2)
            self.assertEqual(reward["extra_searches"], 2)
            self.assertEqual(reward["referral_count"], 1)

            # Second search MUST NOT double-reward
            self.assertIsNone(await repos.claim_referral_reward(200, reward_searches=2))

            fake_bot = MagicMock(get_me=AsyncMock(return_value=types.SimpleNamespace(username="tonny2_bot")))
            text, _ = await _build_referral_screen(bot=fake_bot, repos=repos, settings=cfg, user_id=100)
            self.assertIn("https://t.me/tonny2_bot?start=ref_100", text)
            self.assertIn("Total Successful Invites: <b>1</b>", text)
            self.assertIn("Total Searches Earned: <b>2</b>", text)

        asyncio.run(_run())

    def test_daily_streak_7_day_reward_and_reset(self) -> None:
        async def _run() -> None:
            db = _FakeDB()
            repos = DatabaseRepositories(db)  # type: ignore[arg-type]
            base = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)

            # Day 1 claim succeeds
            r1 = await repos.claim_daily_streak(501, target_days=7, reward_searches=2, now=base)
            self.assertTrue(r1["claimed"])
            self.assertEqual(r1["display_streak"], 1)
            self.assertEqual(r1["reward_searches"], 0)

            # Second claim same IST day rejected
            r1_dup = await repos.claim_daily_streak(501, target_days=7, reward_searches=2, now=base + timedelta(hours=2))
            self.assertFalse(r1_dup["claimed"])
            self.assertTrue(r1_dup["already_claimed"])

            # Days 2..6 increment streak
            for day in range(2, 7):
                r = await repos.claim_daily_streak(
                    501, target_days=7, reward_searches=2, now=base + timedelta(days=day - 1)
                )
                self.assertTrue(r["claimed"])
                self.assertEqual(r["display_streak"], day)
                self.assertFalse(r["completed_streak"])

            # Day 7 completes streak and credits +2 bonus searches, resetting cycle to 0
            r7 = await repos.claim_daily_streak(501, target_days=7, reward_searches=2, now=base + timedelta(days=6))
            self.assertTrue(r7["claimed"])
            self.assertTrue(r7["completed_streak"])
            self.assertEqual(r7["reward_searches"], 2)
            self.assertEqual(r7["extra_searches"], 2)
            self.assertEqual(r7["streak_count"], 0)

            # Missed day resets streak back to Day 1
            r_miss = await repos.claim_daily_streak(501, target_days=7, reward_searches=2, now=base + timedelta(days=9))
            self.assertTrue(r_miss["claimed"])
            self.assertEqual(r_miss["display_streak"], 1)

        asyncio.run(_run())

    def test_promo_code_generation_and_redeem_validations(self) -> None:
        from handlers.admin.promos import cmd_genpromo

        async def _run() -> None:
            db = _FakeDB()
            repos = DatabaseRepositories(db)  # type: ignore[arg-type]

            # Admin generates searches promo via /genpromo
            msg = MagicMock(
                from_user=types.SimpleNamespace(id=12345),
                text="/genpromo DIWALI10 searches 10 2 5",
                answer=AsyncMock(),
            )
            await cmd_genpromo(msg, repos)
            self.assertIn("DIWALI10", msg.answer.call_args.args[0])

            # Invalid code rejected
            bad = await repos.redeem_promo_code(user_id=10, code="NOPE999")
            self.assertFalse(bad["ok"])
            self.assertEqual(bad["reason"], "invalid")

            # First user redeems successfully (+10 searches)
            ok1 = await repos.redeem_promo_code(user_id=10, code="diwali10")
            self.assertTrue(ok1["ok"])
            self.assertEqual(ok1["reward_type"], "searches")
            self.assertEqual(ok1["extra_searches"], 10)

            # Same user redeeming again rejected
            dup = await repos.redeem_promo_code(user_id=10, code="DIWALI10")
            self.assertFalse(dup["ok"])
            self.assertEqual(dup["reason"], "already_redeemed")

            # Second user redeems (hits max_uses=2)
            ok2 = await repos.redeem_promo_code(user_id=11, code="DIWALI10")
            self.assertTrue(ok2["ok"])

            # Third user blocked by max_uses
            full = await repos.redeem_promo_code(user_id=12, code="DIWALI10")
            self.assertFalse(full["ok"])
            self.assertEqual(full["reason"], "max_uses")

            # Expired code rejected
            await repos.create_promo_code(
                code="OLDCODE",
                reward_type="searches",
                reward_value=5,
                max_uses=5,
                expiry_days=1,
                created_by=12345,
            )
            expired = await repos.redeem_promo_code(
                user_id=13,
                code="OLDCODE",
                now=datetime.now(timezone.utc) + timedelta(days=5),
            )
            self.assertFalse(expired["ok"])
            self.assertEqual(expired["reason"], "expired")

            # Premium promo grants days cleanly
            await repos.create_promo_code(
                code="TONNYFREE",
                reward_type="premium",
                reward_value=3,
                max_uses=5,
                expiry_days=7,
                created_by=12345,
            )
            prem = await repos.redeem_promo_code(user_id=14, code="TONNYFREE", default_premium_limit=25)
            self.assertTrue(prem["ok"])
            self.assertEqual(prem["reward_type"], "premium")
            self.assertEqual(prem["reward_value"], 3)

        asyncio.run(_run())

    def test_expiry_reminder_job_sends_once_with_renew_button(self) -> None:
        if "apscheduler" not in sys.modules:
            ap_mod = types.ModuleType("apscheduler")
            ap_sched = types.ModuleType("apscheduler.schedulers")
            ap_async = types.ModuleType("apscheduler.schedulers.asyncio")

            class _FakeScheduler:
                def __init__(self, timezone: str = "UTC") -> None:
                    self.running = False

            ap_async.AsyncIOScheduler = _FakeScheduler  # type: ignore[attr-defined]
            sys.modules["apscheduler"] = ap_mod
            sys.modules["apscheduler.schedulers"] = ap_sched
            sys.modules["apscheduler.schedulers.asyncio"] = ap_async

        from services.scheduler import BotScheduler

        async def _run() -> None:
            db = _FakeDB()
            repos = DatabaseRepositories(db)  # type: ignore[arg-type]
            now = datetime.now(timezone.utc)
            await db[Collections.PREMIUM_USERS].insert_one(
                {
                    "user_id": 777,
                    "plan_id": "plan_30d",
                    "active": True,
                    "expires_at": now + timedelta(hours=36),
                    "reminder_sent": False,
                }
            )
            # Far-future user should NOT receive reminder
            await db[Collections.PREMIUM_USERS].insert_one(
                {
                    "user_id": 888,
                    "plan_id": "plan_30d",
                    "active": True,
                    "expires_at": now + timedelta(days=10),
                    "reminder_sent": False,
                }
            )
            bot = MagicMock(send_message=AsyncMock())
            sched = BotScheduler(
                bot=bot,
                db_manager=MagicMock(),
                repos=repos,
                cache=MagicMock(),
            )
            await sched._send_renewal_reminders_job()
            self.assertEqual(bot.send_message.await_count, 1)
            args = bot.send_message.call_args
            self.assertEqual(args.args[0], 777)
            self.assertIn("𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗘𝗫𝗣𝗜𝗥𝗬 𝗥𝗘𝗠𝗜𝗡𝗗𝗘𝗥", args.args[1])
            kb = args.kwargs["reply_markup"]
            self.assertEqual(kb.inline_keyboard[0][0].callback_data, "menu:premium")

            # Re-running in the same expiry cycle sends NO duplicate alert
            await sched._send_renewal_reminders_job()
            self.assertEqual(bot.send_message.await_count, 1)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
