# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests verifying non-premium / expired users cannot bypass quota or Stream Online via Top-Up credits."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from handlers.user.payments import (
    TOPUP_PREMIUM_LOCK_ALERT,
    TOPUP_PREMIUM_LOCK_NOTICE,
    cb_select_topup,
    cb_submit_topup_proof,
    cb_topup_menu,
)
from handlers.user.stream import STREAM_PREMIUM_REQUIRED_ALERT, cb_stream_online
from services.premium import PremiumService
from services.stream_links import (
    consume_stream_quota,
    get_stream_access_status,
    is_stream_eligible,
    resolve_stream_access_from_tier,
)


def _dummy_t(key: str, default: str | None = None, **kwargs) -> str:
    return default.format(**kwargs) if default is not None else key


def _make_settings(**overrides) -> SimpleNamespace:
    base = {
        "owner_id": 100,
        "all_admin_ids": (100, 101),
        "free_daily_search_limit": 3,
        "premium_daily_search_limit": 30,
        "history_limit_free": 0,
        "history_limit_premium": 50,
        "upi_id": "rajdev9101@oksbi",
        "payment_note": "",
        "payment_instructions": "Pay exact amount",
        "payment_qr_url": "assets/upi_qr.png",
        "stream_base_url": "https://stream.example.com",
        "stream_secret": "s" * 24,
        "lucky_offer_bonus_min": 1,
        "lucky_offer_bonus_max": 3,
        "lucky_offer_discounts": (10,),
        "lucky_offer_expiry_minutes": 60,
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _make_repos(
    *,
    premium: dict | None = None,
    trial: dict | None = None,
    extra_searches: int = 10,
    used_today: int = 3,
    bonus_credits: int = 0,
) -> MagicMock:
    state = {"extra": int(extra_searches), "used": int(used_today), "bonus": int(bonus_credits)}

    async def _try_consume_daily(_uid: int, limit: int, date_key: str = ""):
        if state["used"] < limit:
            state["used"] += 1
            return True, state["used"]
        return False, state["used"]

    async def _try_consume_extra(_uid: int):
        if state["extra"] > 0:
            state["extra"] -= 1
            return True, state["extra"]
        return False, 0

    async def _try_consume_bonus(_uid: int):
        if state["bonus"] > 0:
            state["bonus"] -= 1
            return True, state["bonus"]
        return False, 0

    repos = MagicMock()
    repos.state = state
    repos.get_setting = AsyncMock(return_value={})
    repos.get_premium = AsyncMock(return_value=premium)
    repos.get_user_trial = AsyncMock(return_value=trial)
    repos.expire_user_trial = AsyncMock()
    repos.get_user = AsyncMock(return_value={"user_id": 500, "stream_online_enabled": True})
    repos.get_daily_usage = AsyncMock(side_effect=lambda _u, _d: state["used"])
    repos.get_extra_searches = AsyncMock(side_effect=lambda _u: state["extra"])
    repos.get_bonus_credits = AsyncMock(side_effect=lambda _u: state["bonus"])
    repos.try_consume_daily_usage = AsyncMock(side_effect=_try_consume_daily)
    repos.try_consume_extra_search = AsyncMock(side_effect=_try_consume_extra)
    repos.try_consume_bonus_credit = AsyncMock(side_effect=_try_consume_bonus)
    repos.get_or_create_lucky_offer = AsyncMock(return_value=None)
    repos.get_active_lucky_offer = AsyncMock(return_value=None)
    repos.get_file_by_fingerprint = AsyncMock(
        return_value={"fingerprint": "fp_123", "channel_id": -1001234567890, "message_id": 42, "file_name": "movie.mp4", "file_size": 1024}
    )
    return repos


class TestTopupAndStreamPremiumGate(unittest.IsolatedAsyncioTestCase):
    async def test_free_and_expired_users_cannot_consume_topup_credits_in_search(self) -> None:
        settings = _make_settings(free_daily_search_limit=3)
        repos = _make_repos(premium=None, trial=None, extra_searches=10, used_today=3, bonus_credits=0)
        svc = PremiumService(repos, settings)  # type: ignore[arg-type]

        allowed, info = await svc.check_search_allowed(500, handler="search_check")
        self.assertFalse(allowed)
        self.assertFalse(info["is_premium_active"])
        self.assertEqual(info["extra_searches"], 10)

        consumed, after = await svc.consume_request(500, handler="search_consume")
        self.assertFalse(consumed)
        self.assertEqual(after["extra_searches"], 10)
        self.assertEqual(repos.state["extra"], 10)
        repos.try_consume_extra_search.assert_not_awaited()

    async def test_active_premium_user_can_still_use_topup_credits_after_daily_quota(self) -> None:
        settings = _make_settings(premium_daily_search_limit=30)
        repos = _make_repos(
            premium={"user_id": 500, "plan_id": "plan_30d", "daily_search_limit": 30},
            extra_searches=5,
            used_today=30,
        )
        svc = PremiumService(repos, settings)  # type: ignore[arg-type]

        allowed, info = await svc.check_search_allowed(500, handler="prem_check")
        self.assertTrue(allowed)
        self.assertTrue(info["is_premium_active"])

        consumed, after = await svc.consume_request(500, handler="prem_consume")
        self.assertTrue(consumed)
        self.assertEqual(after["credit_source"], "extra")
        self.assertEqual(after["extra_searches"], 4)
        self.assertEqual(repos.state["extra"], 4)

    async def test_stream_online_strictly_blocks_non_premium_even_with_topup_credits(self) -> None:
        settings = _make_settings()
        repos = _make_repos(premium=None, trial=None, extra_searches=15)

        self.assertEqual(
            resolve_stream_access_from_tier({"tier": "free", "extra_searches": 15}),
            {"allowed": False, "mode": "locked", "daily_limit": 0, "remaining": 0, "extra_searches": 15},
        )
        status = await get_stream_access_status(repos, settings, 500)
        self.assertFalse(status["allowed"])
        self.assertEqual(status["mode"], "locked")
        self.assertEqual(status["extra_searches"], 15)
        self.assertFalse(await is_stream_eligible(repos, settings, 500))

        ok, info = await consume_stream_quota(repos, settings, 500)
        self.assertFalse(ok)
        self.assertEqual(info["source"], "locked")
        self.assertEqual(repos.state["extra"], 15)
        repos.try_consume_extra_search.assert_not_awaited()

        cb = SimpleNamespace(
            from_user=SimpleNamespace(id=500),
            data="stream:fp_123",
            answer=AsyncMock(),
            message=SimpleNamespace(answer=AsyncMock()),
        )
        await cb_stream_online(cb, repos, settings)  # type: ignore[arg-type]
        cb.answer.assert_awaited_once_with()
        self.assertEqual(cb.message.answer.call_args.args[0], STREAM_PREMIUM_REQUIRED_ALERT)
        self.assertEqual(repos.state["extra"], 15)

    async def test_topup_wallet_shows_lock_notice_and_blocks_purchase_for_non_premium(self) -> None:
        settings = _make_settings()
        repos = _make_repos(premium=None, trial=None, extra_searches=7)
        cb_menu = SimpleNamespace(
            from_user=SimpleNamespace(id=500),
            message=SimpleNamespace(chat=SimpleNamespace(id=500, type="private"), message_id=10, answer=AsyncMock()),
            answer=AsyncMock(),
        )
        with (
            patch("handlers.user.payments.render_screen", new=AsyncMock()) as mock_render,
            patch("handlers.user.payments._maybe_start_font_animation"),
            patch("handlers.user.payments._cancel_msg_font_animation"),
            patch("handlers.user.payments.reset_if_sliding_active"),
        ):
            await cb_topup_menu(cb_menu, settings, repos, _dummy_t)  # type: ignore[arg-type]
        rendered = mock_render.call_args.kwargs["text"]
        self.assertIn(TOPUP_PREMIUM_LOCK_NOTICE, rendered)
        self.assertIn("/plans", rendered)

        state = SimpleNamespace(set_state=AsyncMock(), update_data=AsyncMock())
        repos.list_plans = AsyncMock(
            return_value=[{"plan_id": "plan_30d", "name": "Monthly", "price": 99, "duration_days": 30, "active": True}]
        )
        cb_buy = SimpleNamespace(
            data="topup:topup_10",
            from_user=SimpleNamespace(id=500),
            message=SimpleNamespace(
                chat=SimpleNamespace(id=500, type="private"),
                message_id=11,
                edit_text=AsyncMock(),
                answer=AsyncMock(),
            ),
            answer=AsyncMock(),
        )
        with patch("handlers.user.payments.safe_edit_callback", new=AsyncMock()) as mock_edit:
            await cb_select_topup(cb_buy, state, settings, repos, t=_dummy_t)  # type: ignore[arg-type]
        cb_buy.answer.assert_awaited_once_with()
        state.set_state.assert_not_awaited()
        mock_edit.assert_awaited_once()
        self.assertIn("Top-Up Locked", mock_edit.call_args.args[1])

        cb_proof = SimpleNamespace(
            data="topupproof:topup_10",
            from_user=SimpleNamespace(id=500),
            message=SimpleNamespace(
                chat=SimpleNamespace(id=500, type="private"),
                message_id=12,
                edit_text=AsyncMock(),
                answer=AsyncMock(),
            ),
            answer=AsyncMock(),
        )
        with patch("handlers.user.payments.safe_edit_callback", new=AsyncMock()) as mock_edit_proof:
            await cb_submit_topup_proof(cb_proof, state, t=_dummy_t, repos=repos, settings=settings)  # type: ignore[arg-type]
        cb_proof.answer.assert_awaited_once_with()
        state.set_state.assert_not_awaited()
        mock_edit_proof.assert_awaited_once()
        self.assertIn("Top-Up Locked", mock_edit_proof.call_args.args[1])

    async def test_topup_wallet_unlocked_for_active_premium(self) -> None:
        settings = _make_settings()
        repos = _make_repos(
            premium={"user_id": 500, "plan_id": "plan_30d", "daily_search_limit": 30},
            extra_searches=7,
        )
        cb_menu = SimpleNamespace(
            from_user=SimpleNamespace(id=500),
            message=SimpleNamespace(chat=SimpleNamespace(id=500, type="private"), message_id=10, answer=AsyncMock()),
            answer=AsyncMock(),
        )
        with (
            patch("handlers.user.payments.render_screen", new=AsyncMock()) as mock_render,
            patch("handlers.user.payments._maybe_start_font_animation"),
            patch("handlers.user.payments._cancel_msg_font_animation"),
            patch("handlers.user.payments.reset_if_sliding_active"),
        ):
            await cb_topup_menu(cb_menu, settings, repos, _dummy_t)  # type: ignore[arg-type]
        rendered = mock_render.call_args.kwargs["text"]
        self.assertNotIn("Top-Up Locked", rendered)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
