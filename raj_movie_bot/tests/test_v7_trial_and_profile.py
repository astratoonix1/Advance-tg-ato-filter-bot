# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for dynamic Free Trial controls, menu rearrangement, and Credits-based My Profile."""

from __future__ import annotations

import asyncio
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

from config import Settings
from handlers.admin.trial import (
    TrialConfigForm,
    cb_trial_menu,
    cb_trial_pick_limit,
    cb_trial_pick_unit,
    cb_trial_reset,
    cb_trial_toggle,
    msg_trial_daily_limit,
    msg_trial_value,
)
from handlers.user.account import _build_account_text, _build_progress_bar
from handlers.user.payments import cmd_myplan
from keyboards.admin_kb import admin_dashboard_keyboard, admin_trial_keyboard, admin_trial_limit_keyboard
from keyboards.user_kb import account_menu_keyboard, main_menu_keyboard, more_menu_keyboard
from localization.manager import LocalizationManager
from services.premium import PremiumService
from utils.time_utils import utc_now


def _make_settings() -> Settings:
    return Settings(
        bot_token="123456:FAKE",
        owner_id=1001,
        owner_name="Owner",
        owner_username="owner_handle",
        admin_ids=(1002,),
        mongo_uri="mongodb://localhost:27017",
        mongo_db_name="test_db",
        free_daily_search_limit=3,
        premium_daily_search_limit=20,
        history_limit_free=5,
        history_limit_premium=25,
    )


class _FakeRepos:
    def __init__(self) -> None:
        self.settings: dict[str, dict] = {}
        self.users: dict[int, dict] = {}
        self.premiums: dict[int, dict] = {}
        self.daily_usage: dict[tuple[int, str], int] = {}
        self.extra_searches: dict[int, int] = {}
        self.logs: list[dict] = []

    async def get_setting(self, key: str, default=None):
        return self.settings.get(key, default)

    async def set_setting(self, key: str, value) -> None:
        self.settings[key] = dict(value) if isinstance(value, dict) else value

    async def get_free_trial_config(self) -> dict:
        raw = self.settings.get("free_trial_config", {}) or {}
        unit = str(raw.get("unit") or "days").lower()
        value = max(0, int(raw.get("value") or 0))
        mult = {"minutes": 60, "hours": 3600, "days": 86400}.get(unit, 86400)
        dur = value * mult
        daily_limit = max(0, int(raw.get("daily_search_limit") or raw.get("daily_limit") or 0))
        return {
            "enabled": bool(raw.get("enabled", False)) and dur > 0,
            "unit": unit,
            "value": value,
            "duration_seconds": dur,
            "daily_limit": daily_limit,
            "daily_search_limit": daily_limit,
        }

    async def set_free_trial_config(self, *, enabled: bool, unit: str = "days", value: int = 0, daily_limit: int = 0) -> dict:
        norm_unit = unit.lower()
        mult = {"minutes": 60, "hours": 3600, "days": 86400}[norm_unit]
        dur = max(0, int(value)) * mult
        norm_limit = max(0, int(daily_limit))
        payload = {
            "enabled": bool(enabled) and dur > 0,
            "unit": norm_unit,
            "value": max(0, int(value)),
            "duration_seconds": dur,
            "daily_limit": norm_limit,
            "daily_search_limit": norm_limit,
        }
        self.settings["free_trial_config"] = payload
        return dict(payload)

    async def get_user_trial(self, user_id: int):
        doc = self.users.get(int(user_id))
        if not doc:
            return None
        return dict(doc)

    async def grant_free_trial(self, user_id: int, *, duration_seconds: int, daily_limit: int) -> dict:
        uid = int(user_id)
        existing = self.users.get(uid)
        if existing and existing.get("trial_used"):
            return {}
        now = utc_now()
        doc = {
            "user_id": uid,
            "trial_active": True,
            "trial_used": True,
            "trial_started_at": now,
            "trial_expires_at": now + timedelta(seconds=duration_seconds),
            "trial_daily_limit": daily_limit,
            "daily_search_limit": daily_limit,
        }
        self.users[uid] = doc
        return dict(doc)

    async def expire_user_trial(self, user_id: int) -> None:
        uid = int(user_id)
        if uid in self.users:
            self.users[uid]["trial_active"] = False

    async def get_premium(self, user_id: int):
        doc = self.premiums.get(int(user_id))
        if not doc or not doc.get("active"):
            return None
        if doc["expires_at"] <= utc_now():
            return None
        return dict(doc)

    async def get_daily_usage(self, user_id: int, date_key: str) -> int:
        return int(self.daily_usage.get((int(user_id), date_key), 0))

    async def try_consume_daily_usage(self, user_id: int, limit: int, *, date_key: str) -> tuple[bool, int]:
        key = (int(user_id), date_key)
        cur = int(self.daily_usage.get(key, 0))
        if cur >= int(limit):
            return False, cur
        self.daily_usage[key] = cur + 1
        return True, cur + 1

    async def try_consume_extra_search(self, user_id: int) -> tuple[bool, int]:
        uid = int(user_id)
        cur = int(self.extra_searches.get(uid, 0))
        if cur <= 0:
            return False, 0
        self.extra_searches[uid] = cur - 1
        return True, cur - 1

    async def get_extra_searches(self, user_id: int) -> int:
        return int(self.extra_searches.get(int(user_id), 0))

    async def list_plans(self, active_only: bool = True):
        return []

    async def get_plan(self, plan_id: str):
        return None

    async def log_activity(
        self,
        event_type: str,
        message: str,
        *,
        level: str = "INFO",
        actor_id: int | None = None,
        metadata: dict | None = None,
    ) -> None:
        self.logs.append(
            {
                "event_type": event_type,
                "message": message,
                "level": level,
                "actor_id": actor_id,
                "metadata": metadata or {},
            }
        )


class _FakeFSMContext:
    def __init__(self) -> None:
        self.state = None
        self.data: dict = {}

    async def set_state(self, state) -> None:
        self.state = state

    async def update_data(self, **kwargs) -> None:
        self.data.update(kwargs)

    async def get_data(self) -> dict:
        return dict(self.data)

    async def clear(self) -> None:
        self.state = None
        self.data.clear()


class _FakeMessage:
    def __init__(self, text: str = "", user_id: int = 1001) -> None:
        self.text = text
        self.from_user = SimpleNamespace(id=user_id, first_name="Admin")
        self.chat = SimpleNamespace(id=user_id, type="private")
        self.replies: list[str] = []

    async def answer(self, text: str, reply_markup=None, **kwargs) -> None:
        self.replies.append(text)

    async def edit_text(self, text: str, reply_markup=None, **kwargs) -> None:
        self.replies.append(text)


class _FakeCallback:
    def __init__(self, data: str, user_id: int = 1001) -> None:
        self.data = data
        self.from_user = SimpleNamespace(id=user_id, first_name="Admin")
        self.message = _FakeMessage(user_id=user_id)
        self.answers: list[tuple[str | None, bool]] = []

    async def answer(self, text: str | None = None, show_alert: bool = False) -> None:
        self.answers.append((text, show_alert))


class TestAdminFreeTrial(unittest.TestCase):
    def test_admin_dashboard_and_trial_keyboards_have_required_buttons(self) -> None:
        dash_kb = admin_dashboard_keyboard(is_owner=True)
        dash_cbs = [b.callback_data for row in dash_kb.inline_keyboard for b in row]
        dash_texts = [b.text for row in dash_kb.inline_keyboard for b in row]
        self.assertIn("admin:trial", dash_cbs)
        self.assertIn("🎁 Free Trial", dash_texts)

        trial_kb = admin_trial_keyboard(enabled=True, unit="hours")
        trial_cbs = [b.callback_data for row in trial_kb.inline_keyboard for b in row]
        self.assertIn("admin:trial:unit:minutes", trial_cbs)
        self.assertIn("admin:trial:unit:hours", trial_cbs)
        self.assertIn("admin:trial:unit:days", trial_cbs)
        self.assertIn("admin:trial:toggle", trial_cbs)
        self.assertIn("admin:trial:reset", trial_cbs)

        limit_kb = admin_trial_limit_keyboard()
        limit_buttons = [b for row in limit_kb.inline_keyboard for b in row]
        limit_cbs = [b.callback_data for b in limit_buttons]
        for n in (20, 30, 50, 100, 200, 500):
            self.assertIn(f"admin:trial:limit:{n}", limit_cbs)
        for btn in limit_buttons:
            self.assertTrue(getattr(btn, "style", None))
            self.assertLessEqual(len(btn.callback_data.encode("utf-8")), 64)

    def test_fsm_minutes_hours_days_toggle_and_reset(self) -> None:
        from utils.log_channel import LogChannelService

        async def _run() -> None:
            repos = _FakeRepos()
            state = _FakeFSMContext()
            fake_bot = SimpleNamespace(send_message=AsyncMock())
            log_ch = LogChannelService(-1001234567890)

            # Opening menu initially shows OFF
            cb = _FakeCallback("admin:trial")
            await cb_trial_menu(cb, repos, state)
            self.assertIn("OFF", cb.message.replies[-1])

            # Toggle ON before configuring should alert
            cb_bad_toggle = _FakeCallback("admin:trial:toggle")
            await cb_trial_toggle(cb_bad_toggle, repos, bot=fake_bot, log_channel=log_ch)
            self.assertTrue(cb_bad_toggle.answers[-1][1])

            # 1 Minute -> Step 2 quick preset button (50/day)
            await cb_trial_pick_unit(_FakeCallback("admin:trial:unit:minutes"), state)
            self.assertEqual(state.state, TrialConfigForm.waiting_value)
            min_msg = _FakeMessage("1")
            await msg_trial_value(min_msg, repos, state, bot=fake_bot, log_channel=log_ch)
            self.assertEqual(state.state, TrialConfigForm.waiting_daily_limit)
            self.assertIn("Is trial ke liye daily search limit kitna rakhna hai?", min_msg.replies[-1])
            cb_limit = _FakeCallback("admin:trial:limit:50")
            await cb_trial_pick_limit(cb_limit, repos, state, bot=fake_bot, log_channel=log_ch)
            cfg = await repos.get_free_trial_config()
            self.assertTrue(cfg["enabled"])
            self.assertEqual(cfg["unit"], "minutes")
            self.assertEqual(cfg["value"], 1)
            self.assertEqual(cfg["duration_seconds"], 60)
            self.assertEqual(cfg["daily_limit"], 50)
            self.assertEqual(cfg["daily_search_limit"], 50)
            self.assertIn("Free Trial updated", cb_limit.message.replies[-1])
            self.assertIn("50 searches/day", cb_limit.message.replies[-1])
            self.assertIsNone(state.state)

            # 2 Hours -> Step 2 custom typed limit (75/day)
            await cb_trial_pick_unit(_FakeCallback("admin:trial:unit:hours"), state)
            hr_msg = _FakeMessage("2")
            await msg_trial_value(hr_msg, repos, state, bot=fake_bot, log_channel=log_ch)
            self.assertEqual(state.state, TrialConfigForm.waiting_daily_limit)
            bad_limit_msg = _FakeMessage("0")
            await msg_trial_daily_limit(bad_limit_msg, repos, state, bot=fake_bot, log_channel=log_ch)
            self.assertEqual(state.state, TrialConfigForm.waiting_daily_limit)
            self.assertIn("Daily search limit must be between", bad_limit_msg.replies[-1])
            hr_limit_msg = _FakeMessage("75")
            await msg_trial_daily_limit(hr_limit_msg, repos, state, bot=fake_bot, log_channel=log_ch)
            cfg = await repos.get_free_trial_config()
            self.assertEqual(cfg["duration_seconds"], 7200)
            self.assertEqual(cfg["daily_search_limit"], 75)
            self.assertIn("2 Hours", hr_limit_msg.replies[-1])
            self.assertIn("75 searches/day", hr_limit_msg.replies[-1])

            # 3 Days -> Step 2 preset button (100/day)
            await cb_trial_pick_unit(_FakeCallback("admin:trial:unit:days"), state)
            day_msg = _FakeMessage("3")
            await msg_trial_value(day_msg, repos, state, bot=fake_bot, log_channel=log_ch)
            day_limit_cb = _FakeCallback("admin:trial:limit:100")
            await cb_trial_pick_limit(day_limit_cb, repos, state, bot=fake_bot, log_channel=log_ch)
            cfg = await repos.get_free_trial_config()
            self.assertEqual(cfg["duration_seconds"], 3 * 86400)
            self.assertEqual(cfg["daily_search_limit"], 100)
            self.assertIn("3 Days", day_limit_cb.message.replies[-1])
            self.assertIn("100 searches/day", day_limit_cb.message.replies[-1])
            self.assertIn("1001", day_limit_cb.message.replies[-1])
            self.assertTrue(any(l["event_type"] == "admin_trial_config" for l in repos.logs))

            # Toggle OFF then back ON (keeps 100 searches/day)
            await cb_trial_toggle(_FakeCallback("admin:trial:toggle"), repos, bot=fake_bot, log_channel=log_ch)
            self.assertFalse((await repos.get_free_trial_config())["enabled"])
            await cb_trial_toggle(_FakeCallback("admin:trial:toggle"), repos, bot=fake_bot, log_channel=log_ch)
            re_enabled = await repos.get_free_trial_config()
            self.assertTrue(re_enabled["enabled"])
            self.assertEqual(re_enabled["daily_search_limit"], 100)

            # Invalid duration input rejected without changing config
            await cb_trial_pick_unit(_FakeCallback("admin:trial:unit:minutes"), state)
            bad_msg = _FakeMessage("3 Days")
            await msg_trial_value(bad_msg, repos, state, bot=fake_bot, log_channel=log_ch)
            self.assertIn("valid positive whole number", bad_msg.replies[-1])
            self.assertEqual(state.state, TrialConfigForm.waiting_value)

            # Reset disables & clears duration and limit
            await cb_trial_reset(_FakeCallback("admin:trial:reset"), repos, state, bot=fake_bot, log_channel=log_ch)
            cfg = await repos.get_free_trial_config()
            self.assertFalse(cfg["enabled"])
            self.assertEqual(cfg["duration_seconds"], 0)
            self.assertEqual(cfg["daily_search_limit"], 0)
            self.assertIsNone(state.state)
            self.assertGreaterEqual(fake_bot.send_message.await_count, 5)

        asyncio.run(_run())

    def test_custom_trial_daily_limit_lifecycle_and_myplan(self) -> None:
        async def _run() -> None:
            repos = _FakeRepos()
            settings = _make_settings()  # free=3, default premium=20
            prem_svc = PremiumService(repos, settings)
            state = _FakeFSMContext()
            i18n = LocalizationManager("en")
            t_en = lambda key, **kw: i18n.translate("en", key, **kw)

            # Admin configures 2 days trial with custom 30 searches/day (higher than default premium=20)
            await cb_trial_pick_unit(_FakeCallback("admin:trial:unit:days"), state)
            await msg_trial_value(_FakeMessage("2"), repos, state)
            self.assertEqual(state.state, TrialConfigForm.waiting_daily_limit)
            limit_cb = _FakeCallback("admin:trial:limit:30")
            await cb_trial_pick_limit(limit_cb, repos, state)
            self.assertIn("2 Days", limit_cb.message.replies[-1])
            self.assertIn("30 searches/day", limit_cb.message.replies[-1])

            # Eligible user auto-activates trial -> persists daily_search_limit=30
            granted = await prem_svc.maybe_activate_free_trial(5001)
            self.assertIsNotNone(granted)
            self.assertEqual(granted["daily_search_limit"], 30)
            self.assertEqual(granted["trial_daily_limit"], 30)

            # Active trial enforces 30/day (NOT default premium limit 20/day)
            tier = await prem_svc.get_user_tier_info(5001)
            self.assertTrue(tier["is_trial"])
            self.assertEqual(tier["daily_limit"], 30)
            for _ in range(25):
                allowed, _ = await prem_svc.consume_request(5001, handler="test_search")
                self.assertTrue(allowed)
            for _ in range(5):
                allowed, _ = await prem_svc.consume_request(5001, handler="test_search")
                self.assertTrue(allowed)
            allowed_31, info_31 = await prem_svc.consume_request(5001, handler="test_search")
            self.assertFalse(allowed_31)
            self.assertEqual(info_31["daily_limit"], 30)

            # /account and /myplan display the custom trial limit (30)
            acc_txt = await _build_account_text(5001, "Karan", "karan", "en", prem_svc, t=t_en)
            self.assertIn("30/30", acc_txt)
            self.assertIn("Free Trial Active", acc_txt)

            myplan_msg = _FakeMessage("/myplan", user_id=5001)
            await cmd_myplan(myplan_msg, settings, repos, t_en, premium=prem_svc, is_admin=False)
            self.assertIn("Free Trial", myplan_msg.replies[-1])
            self.assertIn("30/30 searches/day", myplan_msg.replies[-1])

            # Once expired, falls back automatically to FREE_DAILY_SEARCH_LIMIT (3)
            repos.users[5001]["trial_expires_at"] = utc_now() - timedelta(seconds=5)
            expired_tier = await prem_svc.get_user_tier_info(5001)
            self.assertEqual(expired_tier["tier"], "free")
            self.assertFalse(expired_tier["is_trial"])
            self.assertEqual(expired_tier["daily_limit"], 3)

        asyncio.run(_run())

    def test_trial_eligibility_single_use_and_paid_premium_protection(self) -> None:
        async def _run() -> None:
            repos = _FakeRepos()
            settings = _make_settings()
            prem_svc = PremiumService(repos, settings)
            await repos.set_free_trial_config(enabled=True, unit="minutes", value=5, daily_limit=15)

            # Admin never gets trial
            self.assertIsNone(await prem_svc.maybe_activate_free_trial(1001, is_admin=True))

            # Paid premium user never overwritten
            repos.premiums[2001] = {
                "user_id": 2001,
                "active": True,
                "plan_id": "plan_30d",
                "daily_search_limit": 20,
                "expires_at": utc_now() + timedelta(days=20),
            }
            self.assertIsNone(await prem_svc.maybe_activate_free_trial(2001))
            paid_info = await prem_svc.get_user_tier_info(2001)
            self.assertFalse(paid_info["is_trial"])
            self.assertEqual(paid_info["plan_name"], "Monthly Premium")

            # New eligible user gets exact 5-minute trial
            granted = await prem_svc.maybe_activate_free_trial(3001)
            self.assertIsNotNone(granted)
            trial_info = await prem_svc.get_user_tier_info(3001)
            self.assertTrue(trial_info["is_trial"])
            self.assertTrue(trial_info["is_premium"])
            self.assertEqual(trial_info["daily_limit"], 15)
            self.assertGreater(trial_info["time_left_seconds"], 200)

            # Expired trial drops back to Free and cannot be re-granted
            repos.users[3001]["trial_expires_at"] = utc_now() - timedelta(seconds=10)
            after_exp = await prem_svc.get_user_tier_info(3001)
            self.assertEqual(after_exp["tier"], "free")
            self.assertFalse(after_exp["is_trial"])
            self.assertFalse(repos.users[3001]["trial_active"])
            self.assertIsNone(await prem_svc.maybe_activate_free_trial(3001))

        asyncio.run(_run())


class TestMenuRearrangementAndProfileUI(unittest.TestCase):
    def test_start_more_and_profile_keyboards(self) -> None:
        i18n = LocalizationManager("en")
        t_en = lambda key, **kw: i18n.translate("en", key, **kw)

        main_kb = main_menu_keyboard(t_en, movie_group="https://t.me/g", update_channel="https://t.me/c")
        main_cbs = [b.callback_data for row in main_kb.inline_keyboard for b in row if getattr(b, "callback_data", None)]
        self.assertIn("menu:account", main_cbs)
        self.assertNotIn("menu:info", main_cbs)

        more_kb = more_menu_keyboard(t_en)
        more_cbs = [b.callback_data for row in more_kb.inline_keyboard for b in row if getattr(b, "callback_data", None)]
        self.assertIn("menu:info", more_cbs)
        self.assertNotIn("menu:account", more_cbs)

        prof_kb = account_menu_keyboard(t_en)
        prof_cbs = [b.callback_data for row in prof_kb.inline_keyboard for b in row if getattr(b, "callback_data", None)]
        self.assertEqual(prof_cbs, ["menu:premium", "menu:free_credits", "menu:language", "menu:home"])

    def test_progress_bar_helper(self) -> None:
        self.assertEqual(_build_progress_bar(0, 10, width=10), "░░░░░░░░░░")
        self.assertEqual(_build_progress_bar(5, 10, width=10), "▓▓▓▓▓░░░░░")
        self.assertEqual(_build_progress_bar(15, 10, width=10), "▓▓▓▓▓▓▓▓▓▓")

    def test_profile_renders_in_all_4_languages_for_all_plan_states(self) -> None:
        async def _run() -> None:
            i18n = LocalizationManager("en")
            settings = _make_settings()
            repos = _FakeRepos()
            prem_svc = PremiumService(repos, settings)

            from utils.time_utils import today_key

            day = today_key()
            # Setup users: admin=1001, paid_weekly=4001, trial=4002, free_active=4003, free_exhausted=4004
            repos.premiums[4001] = {
                "user_id": 4001,
                "active": True,
                "plan_id": "plan_7d",
                "daily_search_limit": 15,
                "expires_at": utc_now() + timedelta(days=5),
            }
            repos.daily_usage[(4001, day)] = 4

            await repos.grant_free_trial(4002, duration_seconds=7200, daily_limit=15)
            repos.daily_usage[(4002, day)] = 2

            repos.daily_usage[(4003, day)] = 1
            repos.extra_searches[4003] = 5

            repos.daily_usage[(4004, day)] = 3
            repos.extra_searches[4004] = 0

            for lang in ("en", "hi", "bn", "as"):
                t_fn = lambda key, _l=lang, **kw: i18n.translate(_l, key, **kw)

                admin_txt = await _build_account_text(1001, "Owner", "owner", lang, prem_svc, is_admin=True, t=t_fn)
                self.assertIn("1001", admin_txt)

                weekly_txt = await _build_account_text(4001, "Raj", "raj", lang, prem_svc, t=t_fn)
                self.assertIn("4/15", weekly_txt)
                self.assertIn("▓", weekly_txt)
                if lang == "en":
                    self.assertIn("Weekly Premium", weekly_txt)
                    self.assertIn("Active", weekly_txt)
                    self.assertIn("Remaining:", weekly_txt)
                    self.assertIn("Spent:", weekly_txt)

                trial_txt = await _build_account_text(4002, "Dev", "dev", lang, prem_svc, t=t_fn)
                self.assertIn("2/15", trial_txt)
                if lang == "en":
                    self.assertIn("Free Trial Active", trial_txt)

                free_txt = await _build_account_text(4003, "Sam", "sam", lang, prem_svc, t=t_fn)
                self.assertIn("1/3", free_txt)
                self.assertIn("5", free_txt)

                exh_txt = await _build_account_text(4004, "Ali", "ali", lang, prem_svc, t=t_fn)
                self.assertIn("3/3", exh_txt)
                if lang == "en":
                    self.assertIn(
                        "Your free daily quota has been exhausted. Please come back tomorrow or purchase credits/upgrade to continue.",
                        exh_txt,
                    )

        asyncio.run(_run())


class TestDynamicStartGreeting(unittest.TestCase):
    def test_ist_greeting_windows(self) -> None:
        from datetime import datetime
        from handlers.user.start import get_ist_greeting_info, get_ist_greeting_key
        from utils.time_utils import IST_TZ

        cases = [
            (datetime(2026, 12, 31, 5, 0, tzinfo=IST_TZ), "greeting_morning", "☀️"),
            (datetime(2026, 12, 31, 11, 59, tzinfo=IST_TZ), "greeting_morning", "☀️"),
            (datetime(2026, 12, 31, 12, 0, tzinfo=IST_TZ), "greeting_afternoon", "🌤"),
            (datetime(2026, 12, 31, 16, 59, tzinfo=IST_TZ), "greeting_afternoon", "🌤"),
            (datetime(2026, 12, 31, 17, 0, tzinfo=IST_TZ), "greeting_evening", "🌆"),
            (datetime(2026, 12, 31, 20, 59, tzinfo=IST_TZ), "greeting_evening", "🌆"),
            (datetime(2026, 12, 31, 21, 0, tzinfo=IST_TZ), "greeting_night", "🌙"),
            (datetime(2026, 12, 31, 4, 59, tzinfo=IST_TZ), "greeting_night", "🌙"),
        ]
        for dt, expected_key, expected_emoji in cases:
            self.assertEqual(get_ist_greeting_key(dt), expected_key)
            self.assertEqual(get_ist_greeting_info(dt), (expected_key, expected_emoji))

    def test_start_caption_short_format_all_languages(self) -> None:
        from datetime import datetime
        from handlers.user.start import _render_start_caption
        from utils.fonts import to_bold_serif
        from utils.time_utils import IST_TZ

        async def _run() -> None:
            i18n = LocalizationManager("en")
            repos = _FakeRepos()
            settings = _make_settings()
            settings = Settings(**{**settings.__dict__, "bot_name": "Tonny Bot"})
            morning_dt = datetime(2026, 12, 31, 8, 30, tzinfo=IST_TZ)

            for lang in ("en", "hi", "bn", "as"):
                t_fn = lambda key, _l=lang, **kw: i18n.translate(_l, key, **kw)
                caption, _ = await _render_start_caption(
                    settings=settings,
                    repos=repos,
                    db_manager=None,
                    t=t_fn,
                    user_name="raj",
                    now=morning_dt,
                )
                self.assertIn(to_bold_serif("RAJ"), caption)
                self.assertIn(to_bold_serif("TONNY BOT"), caption)
                self.assertIn("☀️", caption)
                self.assertIn("🚩", caption)
                self.assertNotIn("\n\n", caption)
                self.assertNotIn("PREMIUM FEATURES", caption.upper())
                self.assertNotIn("•", caption)
                if lang == "en":
                    self.assertEqual(
                        caption,
                        f"<b>🚩 𝐉𝐀𝐈 𝐒𝐇𝐑𝐈 𝐑𝐀𝐌 🚩</b>\n"
                        f"<b>👋 𝐇𝐞𝐲 {to_bold_serif('RAJ')}, {to_bold_serif('GOOD MORNING')} ☀️</b>\n"
                        f"<b>⚡ 𝐈 𝐚𝐦 {to_bold_serif('TONNY BOT')} — 𝐭𝐡𝐞 𝐦𝐨𝐬𝐭 𝐩𝐨𝐰𝐞𝐫𝐟𝐮𝐥 𝐚𝐮𝐭𝐨-𝐟𝐢𝐥𝐭𝐞𝐫 𝐛𝐨𝐭.</b>",
                    )

        asyncio.run(_run())


class TestFontStyleGenerator(unittest.TestCase):
    def test_convert_all_fonts_returns_14_styles(self) -> None:
        from utils.fonts import convert_all_fonts

        styles = convert_all_fonts("Raj Dev 01")
        self.assertEqual(len(styles), 14)
        labels = [label for label, _ in styles]
        self.assertIn("Bold Serif", labels)
        self.assertIn("Small Caps", labels)
        self.assertIn("Double-Struck", labels)
        self.assertIn("Monospace", labels)
        self.assertIn("Bubble / Circled", labels)
        self.assertIn("Squared", labels)
        self.assertIn("Wide / Fullwidth", labels)
        for _, converted in styles:
            self.assertTrue(len(converted) > 0)

    def test_fonts_menu_fsm_and_reply_formatting(self) -> None:
        from handlers.user.fonts import FontStyleForm, cb_fonts_menu, format_font_styles_reply, msg_fonts_convert

        async def _run() -> None:
            i18n = LocalizationManager("en")
            t_en = lambda key, **kw: i18n.translate("en", key, **kw)
            state = _FakeFSMContext()

            # Button exists in More menu
            more_kb = more_menu_keyboard(t_en)
            more_cbs = [b.callback_data for row in more_kb.inline_keyboard for b in row if getattr(b, "callback_data", None)]
            self.assertIn("menu:fonts", more_cbs)

            # Entering menu sets FSM state
            cb = _FakeCallback("menu:fonts")
            await cb_fonts_menu(cb, state, t_en)
            self.assertEqual(state.state, FontStyleForm.waiting_text)
            self.assertIn("Font Style", cb.message.replies[-1])

            # Empty input keeps waiting
            empty_msg = _FakeMessage("   ")
            await msg_fonts_convert(empty_msg, state, t_en)
            self.assertEqual(state.state, FontStyleForm.waiting_text)

            # Valid text replies with 14 <code> blocks and clears FSM
            txt_msg = _FakeMessage("Tonny")
            await msg_fonts_convert(txt_msg, state, t_en)
            self.assertIsNone(state.state)
            reply = txt_msg.replies[-1]
            self.assertGreaterEqual(reply.count("<code>"), 14)

            # Formatting works in all 4 languages
            for lang in ("en", "hi", "bn", "as"):
                t_fn = lambda key, _l=lang, **kw: i18n.translate(_l, key, **kw)
                out = format_font_styles_reply("Hello", t_fn)
                self.assertGreaterEqual(out.count("<code>"), 14)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
