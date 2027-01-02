# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for plan-wise daily limits (15/20/35/50/100) across workflow, quota, stream, profile & notifications."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from handlers.admin.payments import cb_review_payment
from handlers.user.account import _build_account_text
from payments.plans import resolve_effective_premium_limit, resolve_plan_daily_limit
from payments.workflow import PaymentWorkflow
from services.payment_progress import format_tiered_approval_notification
from services.premium import PremiumService
from services.stream_links import consume_stream_quota

_PLAN_MATRIX = (
    ("plan_7d", 7, 15, "SILVER_PREMIUM"),
    ("plan_30d", 30, 20, "DIAMOND_VIP"),
    ("plan_90d", 90, 35, "ROYAL_ELITE"),
    ("plan_180d", 180, 50, "ROYAL_ELITE"),
    ("plan_365d", 365, 100, "ROYAL_ELITE"),
)


class TestPlanWiseDailyLimits(unittest.IsolatedAsyncioTestCase):
    async def test_all_five_tiers_workflow_profile_stream_and_legacy_250_clamp(self) -> None:
        settings = SimpleNamespace(
            owner_id=1001,
            all_admin_ids=(1001,),
            free_daily_search_limit=3,
            premium_daily_search_limit=30,
            history_limit_free=15,
            history_limit_premium=100,
        )
        exp = datetime.now(timezone.utc) + timedelta(days=30)

        for plan_id, days, expected_limit, expected_tier in _PLAN_MATRIX:
            with self.subTest(plan_id=plan_id):
                self.assertEqual(resolve_plan_daily_limit(None, plan_id=plan_id, duration_days=days), expected_limit)
                self.assertEqual(
                    resolve_effective_premium_limit({"plan_id": plan_id, "daily_search_limit": 250}),
                    expected_limit,
                )

                repos = SimpleNamespace(
                    is_admin=AsyncMock(return_value=True),
                    get_setting=AsyncMock(return_value={"premium_daily_search_limit": 30}),
                    get_payment=AsyncMock(
                        return_value={
                            "payment_id": f"PAY_{days}",
                            "user_id": 5000 + days,
                            "plan_id": plan_id,
                            "duration_days": days,
                            "status": "pending",
                            "payment_type": "premium",
                        }
                    ),
                    update_payment_status=AsyncMock(
                        return_value={
                            "payment_id": f"PAY_{days}",
                            "user_id": 5000 + days,
                            "plan_id": plan_id,
                            "duration_days": days,
                            "status": "approved",
                            "payment_type": "premium",
                        }
                    ),
                    get_plan=AsyncMock(return_value={"plan_id": plan_id, "duration_days": days, "name": plan_id}),
                    grant_premium=AsyncMock(
                        return_value={
                            "user_id": 5000 + days,
                            "plan_id": plan_id,
                            "daily_search_limit": expected_limit,
                            "expires_at": exp,
                        }
                    ),
                    log_activity=AsyncMock(),
                    get_daily_usage=AsyncMock(return_value=0),
                    get_extra_searches=AsyncMock(return_value=0),
                    get_bonus_credits=AsyncMock(return_value=0),
                    get_premium=AsyncMock(
                        return_value={
                            "user_id": 5000 + days,
                            "plan_id": plan_id,
                            "daily_search_limit": 250,
                            "expires_at": exp,
                        }
                    ),
                    get_user_trial=AsyncMock(return_value=None),
                    get_user=AsyncMock(return_value={"user_id": 5000 + days, "is_vip": False}),
                    try_consume_daily_usage=AsyncMock(return_value=(True, 1)),
                )

                # 1) Payment approval stores exact plan limit
                wf = PaymentWorkflow(repos, settings=settings)  # type: ignore[arg-type]
                await wf.approve_payment(payment_id=f"PAY_{days}", admin_id=1001)
                self.assertEqual(repos.grant_premium.call_args.kwargs["daily_search_limit"], expected_limit)

                # 2) My Profile shows 0/{expected_limit} even with legacy 250 in DB
                premium = PremiumService(repos, settings)  # type: ignore[arg-type]
                profile = await _build_account_text(5000 + days, "User", "", "en", premium)
                self.assertIn(f"0/{expected_limit}", profile)
                self.assertIn(f"Remaining: <b>{expected_limit}</b>", profile)
                self.assertNotIn("250", profile)

                # 3) Stream Online enforces exact plan limit
                ok, info = await consume_stream_quota(repos, settings, 5000 + days)  # type: ignore[arg-type]
                self.assertTrue(ok)
                self.assertEqual(info["daily_limit"], expected_limit)

                # 4) Tiered approval notification shows dynamic {expected_limit} Searches
                tier, text = format_tiered_approval_notification(
                    duration_days=days,
                    plan_label=f"{days} Days",
                    expiry_date="2027-02-01 12:00",
                    daily_limit=expected_limit,
                )
                self.assertEqual(tier, expected_tier)
                self.assertIn(f"Daily Limit  : {expected_limit} Searches", text)
                self.assertNotIn("Daily Limit  : 30 Searches", text)

                # 5) Admin approval handler forwards exact daily_search_limit into notification
                updated = {
                    "payment_id": f"PAY_{days}",
                    "user_id": 5000 + days,
                    "plan_id": plan_id,
                    "duration_days": days,
                    "amount": 35,
                    "currency": "INR",
                }
                result = {"expires_at": exp, "daily_search_limit": expected_limit}
                wf_mock = SimpleNamespace(approve_payment=AsyncMock(return_value=(updated, result)))
                bot = SimpleNamespace(send_message=AsyncMock(), edit_message_text=AsyncMock())
                cb = SimpleNamespace(
                    data=f"payadm:ok:PAY_{days}",
                    from_user=SimpleNamespace(id=1),
                    answer=AsyncMock(),
                    message=SimpleNamespace(caption="", text="review", edit_caption=AsyncMock(), edit_text=AsyncMock()),
                )
                with patch("handlers.admin.payments.safe_edit_caption_or_text", new=AsyncMock()):
                    await cb_review_payment(cb, bot, wf_mock)  # type: ignore[arg-type]
                sent_text = bot.send_message.call_args.args[1]
                self.assertIn(f"Daily Limit  : {expected_limit} Searches", sent_text)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
