# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests verifying PREMIUM_DAILY_SEARCH_LIMIT defaults to 30 and clamps legacy 250 docs."""

from __future__ import annotations

import os
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from config import Settings, load_settings
from handlers.user.account import _build_account_text
from payments.workflow import PaymentWorkflow
from services.premium import PremiumService
from services.stream_links import consume_stream_quota


class TestPremiumDailyLimit30(unittest.IsolatedAsyncioTestCase):
    def test_config_default_is_30_not_250(self) -> None:
        self.assertEqual(Settings.premium_daily_search_limit, 30)
        env = {
            "BOT_TOKEN": "123456:TESTTOKEN",
            "MONGO_URI": "mongodb://localhost:27017",
            "OWNER_ID": "1001",
            "ADMIN_IDS": "1001",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = load_settings()
        self.assertEqual(cfg.premium_daily_search_limit, 30)

    async def test_legacy_250_doc_clamped_to_30_on_read_and_profile(self) -> None:
        used_map = {501: 0}
        exp = datetime.now(timezone.utc) + timedelta(days=7)

        repos = SimpleNamespace(
            get_setting=AsyncMock(return_value={}),
            get_daily_usage=AsyncMock(side_effect=lambda uid, day: used_map.get(int(uid), 0)),
            get_extra_searches=AsyncMock(return_value=0),
            get_bonus_credits=AsyncMock(return_value=0),
            get_premium=AsyncMock(
                return_value={
                    "user_id": 501,
                    "plan_id": "plan_7d",
                    "daily_search_limit": 250,
                    "expires_at": exp,
                }
            ),
            get_user_trial=AsyncMock(return_value=None),
            get_plan=AsyncMock(return_value={"plan_id": "plan_7d", "name": "Starter — 7 Days", "daily_search_limit": 15}),
            get_user=AsyncMock(return_value={"user_id": 501, "is_vip": False}),
            try_consume_daily_usage=AsyncMock(return_value=(True, 1)),
        )
        settings = SimpleNamespace(
            owner_id=1001,
            all_admin_ids=(1001,),
            free_daily_search_limit=3,
            premium_daily_search_limit=30,
            history_limit_free=15,
            history_limit_premium=100,
        )
        premium = PremiumService(repos, settings)  # type: ignore[arg-type]

        # 0/15 initially (plan_7d legacy 250 clamped to canonical 15)
        profile_0 = await _build_account_text(501, "Raj", "", "en", premium)
        self.assertIn("0/15", profile_0)
        self.assertIn("Remaining: <b>15</b>", profile_0)
        self.assertNotIn("250", profile_0)

        # 2/15 after 2 searches (Remaining: 13)
        used_map[501] = 2
        profile_2 = await _build_account_text(501, "Raj", "", "en", premium)
        self.assertIn("2/15", profile_2)
        self.assertIn("Remaining: <b>13</b>", profile_2)
        self.assertNotIn("250", profile_2)
        self.assertNotIn("248", profile_2)

        # Stream Online quota check also clamps legacy 250 -> 15 for plan_7d
        ok, info = await consume_stream_quota(repos, settings, 501)  # type: ignore[arg-type]
        self.assertTrue(ok)
        self.assertEqual(info["daily_limit"], 15)

    async def test_plan_7d_ignores_env_250_on_read_and_payment_approval(self) -> None:
        exp = datetime.now(timezone.utc) + timedelta(days=7)
        settings_env_250 = SimpleNamespace(
            owner_id=1001,
            all_admin_ids=(1001,),
            free_daily_search_limit=3,
            premium_daily_search_limit=250,
            history_limit_free=15,
            history_limit_premium=100,
        )
        repos = SimpleNamespace(
            is_admin=AsyncMock(return_value=True),
            get_payment=AsyncMock(
                return_value={
                    "payment_id": "PAY_30",
                    "user_id": 777,
                    "plan_id": "plan_7d",
                    "duration_days": 7,
                    "status": "pending",
                    "payment_type": "premium",
                }
            ),
            update_payment_status=AsyncMock(
                return_value={
                    "payment_id": "PAY_30",
                    "user_id": 777,
                    "plan_id": "plan_7d",
                    "duration_days": 7,
                    "status": "approved",
                    "payment_type": "premium",
                }
            ),
            get_plan=AsyncMock(return_value={"plan_id": "plan_7d", "name": "Starter — 7 Days", "daily_search_limit": 15}),
            get_setting=AsyncMock(return_value={"premium_daily_search_limit": 30}),
            grant_premium=AsyncMock(return_value={"user_id": 777, "plan_id": "plan_7d", "daily_search_limit": 15, "expires_at": exp}),
            log_activity=AsyncMock(),
            get_daily_usage=AsyncMock(return_value=2),
            get_extra_searches=AsyncMock(return_value=0),
            get_bonus_credits=AsyncMock(return_value=0),
            get_premium=AsyncMock(return_value={"user_id": 777, "plan_id": "plan_7d", "daily_search_limit": 250, "expires_at": exp}),
            get_user_trial=AsyncMock(return_value=None),
        )
        wf = PaymentWorkflow(repos, settings=settings_env_250)  # type: ignore[arg-type]
        await wf.approve_payment(payment_id="PAY_30", admin_id=1001)
        self.assertEqual(repos.grant_premium.call_args.kwargs["daily_search_limit"], 15)

        premium = PremiumService(repos, settings_env_250)  # type: ignore[arg-type]
        tier = await premium.get_user_tier_info(777)
        self.assertEqual(tier["daily_limit"], 15)
        self.assertEqual(tier["used_today"], 2)
        self.assertEqual(tier["remaining"], 13)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
