# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for Smart Upsell Logic (Free/Expired -> Premium, Active Premium -> Top-Up)."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from handlers.user.stream import STREAM_PREMIUM_REQUIRED_ALERT, cb_stream_online
from keyboards.user_kb import (
    account_menu_keyboard,
    quota_exceeded_keyboard,
    stream_access_keyboard,
)
from services.lucky_offer import (
    LOW_CREDIT_0_TEXT,
    LOW_CREDIT_1_TEXT,
    LOW_CREDIT_2_TEXT,
    maybe_send_low_credit_reminder,
)
from services.premium import format_quota_exceeded_text, is_tier_premium_active


def _dummy_t(key: str, default: str | None = None, **kwargs) -> str:
    return default.format(**kwargs) if default is not None else key


def _first_btn(kb) -> tuple[str, str]:
    btn = kb.inline_keyboard[0][0]
    return str(btn.text), str(btn.callback_data)


class TestSmartUpsellLogic(unittest.IsolatedAsyncioTestCase):
    def test_quota_exceeded_copy_and_keyboard_split_by_tier(self) -> None:
        self.assertFalse(is_tier_premium_active({"tier": "free", "is_premium_active": False}))
        self.assertTrue(is_tier_premium_active({"tier": "premium", "is_premium_active": True}))

        free_text = format_quota_exceeded_text(3, is_premium_active=False)
        self.assertIn("220 min file save", free_text)
        self.assertIn("Watch Online streaming", free_text)
        self.assertIn("higher daily", free_text)
        self.assertEqual(
            _first_btn(quota_exceeded_keyboard(is_group=False, is_premium_active=False)),
            ("💎 Upgrade to Premium", "menu:premium"),
        )

        prem_text = format_quota_exceeded_text(30, is_premium_active=True)
        self.assertIn("Top-Up Credits", prem_text)
        self.assertIn("never resets at midnight", prem_text)
        self.assertIn("Watch Online", prem_text)
        self.assertEqual(
            _first_btn(quota_exceeded_keyboard(is_group=False, is_premium_active=True)),
            ("⚡ Top-Up Searches", "menu:topup"),
        )

    def test_my_profile_and_stream_keyboards_split_by_tier(self) -> None:
        self.assertEqual(
            _first_btn(account_menu_keyboard(_dummy_t, is_premium_active=False)),
            ("💎 Buy Premium", "menu:premium"),
        )
        self.assertEqual(
            _first_btn(account_menu_keyboard(_dummy_t, is_premium_active=True)),
            ("⚡ Top-Up Searches", "menu:topup"),
        )

        self.assertEqual(
            _first_btn(stream_access_keyboard(is_premium_active=False, t=_dummy_t)),
            ("💎 Upgrade to Premium", "menu:premium"),
        )
        self.assertEqual(
            _first_btn(stream_access_keyboard(is_premium_active=True, t=_dummy_t)),
            ("⚡ Top-Up Searches", "menu:topup"),
        )

    async def test_low_credit_alerts_2_1_0_smart_upsell(self) -> None:
        settings = SimpleNamespace(
            lucky_offer_bonus_min=1,
            lucky_offer_bonus_max=3,
            lucky_offer_discounts=(10,),
            lucky_offer_expiry_minutes=60,
        )
        repos = MagicMock()
        repos.get_or_create_lucky_offer = AsyncMock(return_value=None)

        with patch("services.lucky_offer.schedule_object_delete"):
            # Free / Expired user at 2, 1, 0 remaining -> ALWAYS Premium upsell, never Top-Up offer
            for rem, expected_base in ((2, LOW_CREDIT_2_TEXT), (1, LOW_CREDIT_1_TEXT), (0, LOW_CREDIT_0_TEXT)):
                bot = SimpleNamespace(send_message=AsyncMock(return_value=SimpleNamespace(message_id=1)))
                await maybe_send_low_credit_reminder(
                    bot,  # type: ignore[arg-type]
                    chat_id=10,
                    user_id=10,
                    tier_info={"tier": "free", "is_premium_active": False, "remaining": rem, "extra_searches": 0},
                    repos=repos,
                    settings=settings,
                )
                kwargs = bot.send_message.call_args.kwargs
                self.assertIn(expected_base, kwargs["text"])
                self.assertIn("220 min file save", kwargs["text"])
                self.assertEqual(_first_btn(kwargs["reply_markup"]), ("💎 Upgrade to Premium", "menu:premium"))
            repos.get_or_create_lucky_offer.assert_not_awaited()

            # Active Premium user at 2, 1, 0 remaining -> ALWAYS Top-Up upsell
            for rem, expected_base in ((2, LOW_CREDIT_2_TEXT), (1, LOW_CREDIT_1_TEXT), (0, LOW_CREDIT_0_TEXT)):
                bot = SimpleNamespace(send_message=AsyncMock(return_value=SimpleNamespace(message_id=2)))
                await maybe_send_low_credit_reminder(
                    bot,  # type: ignore[arg-type]
                    chat_id=20,
                    user_id=20,
                    tier_info={"tier": "premium", "is_premium_active": True, "remaining": rem, "extra_searches": 0},
                    repos=repos,
                    settings=settings,
                )
                kwargs = bot.send_message.call_args.kwargs
                self.assertIn(expected_base, kwargs["text"])
                self.assertIn("never resets at midnight", kwargs["text"])
                self.assertEqual(_first_btn(kwargs["reply_markup"]), ("⚡ Top-Up Searches", "menu:topup"))

    async def test_stream_online_prompts_premium_for_free_and_topup_for_exhausted_premium(self) -> None:
        settings = SimpleNamespace(
            owner_id=100,
            all_admin_ids=(100,),
            premium_daily_search_limit=30,
            stream_base_url="https://stream.example.com",
            stream_secret="s" * 24,
        )
        doc = {"fingerprint": "fp_x", "channel_id": -1001234567890, "message_id": 7, "file_name": "m.mp4", "file_size": 100}

        # Free user -> locked alert + Upgrade to Premium button
        free_repos = MagicMock()
        free_repos.get_user = AsyncMock(return_value={"stream_online_enabled": True})
        free_repos.get_premium = AsyncMock(return_value=None)
        free_repos.get_user_trial = AsyncMock(return_value=None)
        free_repos.get_extra_searches = AsyncMock(return_value=0)
        cb_free = SimpleNamespace(
            from_user=SimpleNamespace(id=501),
            data="stream:fp_x",
            answer=AsyncMock(),
            message=SimpleNamespace(answer=AsyncMock()),
        )
        await cb_stream_online(cb_free, free_repos, settings)  # type: ignore[arg-type]
        cb_free.answer.assert_awaited_once_with(STREAM_PREMIUM_REQUIRED_ALERT, show_alert=True)
        self.assertEqual(
            _first_btn(cb_free.message.answer.call_args.kwargs["reply_markup"]),
            ("💎 Upgrade to Premium", "menu:premium"),
        )

        # Active Premium user exhausted -> Top-Up upsell + Top-Up Searches button
        prem_repos = MagicMock()
        prem_repos.get_user = AsyncMock(return_value={"stream_online_enabled": True})
        prem_repos.get_premium = AsyncMock(return_value={"plan_id": "plan_30d", "daily_search_limit": 30})
        prem_repos.get_user_trial = AsyncMock(return_value=None)
        prem_repos.get_file_by_fingerprint = AsyncMock(return_value=doc)
        prem_repos.try_consume_daily_usage = AsyncMock(return_value=(False, 30))
        prem_repos.try_consume_extra_search = AsyncMock(return_value=(False, 0))
        cb_prem = SimpleNamespace(
            from_user=SimpleNamespace(id=502),
            data="stream:fp_x",
            answer=AsyncMock(),
            message=SimpleNamespace(answer=AsyncMock()),
        )
        await cb_stream_online(cb_prem, prem_repos, settings)  # type: ignore[arg-type]
        self.assertIn("Top-Up Credits", cb_prem.message.answer.call_args.args[0])
        self.assertEqual(
            _first_btn(cb_prem.message.answer.call_args.kwargs["reply_markup"]),
            ("⚡ Top-Up Searches", "menu:topup"),
        )


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
