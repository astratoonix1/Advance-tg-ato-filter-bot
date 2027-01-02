# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for tiered payment approval notifications, inline buttons, and top-up display."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from handlers.admin.payments import cb_review_payment
from services.payment_progress import (
    format_tiered_approval_notification,
    format_topup_approval_notification,
    payment_approved_keyboard,
    resolve_approval_tier,
)


def _extract_buttons(kb) -> list[tuple[str, str]]:
    return [
        (str(btn.text), str(btn.callback_data))
        for row in kb.inline_keyboard
        for btn in row
    ]


class TestTieredApprovalNotifications(unittest.IsolatedAsyncioTestCase):
    def test_resolve_approval_tier_boundaries(self) -> None:
        self.assertEqual(resolve_approval_tier(7), "SILVER_PREMIUM")
        self.assertEqual(resolve_approval_tier(15), "SILVER_PREMIUM")
        self.assertEqual(resolve_approval_tier(27), "SILVER_PREMIUM")
        self.assertEqual(resolve_approval_tier(28), "DIAMOND_VIP")
        self.assertEqual(resolve_approval_tier(30), "DIAMOND_VIP")
        self.assertEqual(resolve_approval_tier(31), "DIAMOND_VIP")
        self.assertEqual(resolve_approval_tier(32), "ROYAL_ELITE")
        self.assertEqual(resolve_approval_tier(90), "ROYAL_ELITE")
        self.assertEqual(resolve_approval_tier(365), "ROYAL_ELITE")

    def test_templates_exact_content_and_html_escaping(self) -> None:
        tier_s, text_s = format_tiered_approval_notification(
            duration_days=7,
            plan_label="7 Days <test>",
            expiry_date="2027-01-09 12:00",
        )
        self.assertEqual(tier_s, "SILVER_PREMIUM")
        self.assertIn("🥇 𝗦𝗜𝗟𝗩𝗘𝗥 𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗢𝗡", text_s)
        self.assertIn("⭐ STAR PASS (7 Days &lt;test&gt;)", text_s)
        self.assertIn("2027-01-09 12:00", text_s)
        self.assertIn("Watch Online ON", text_s)
        self.assertIn("Enjoy uninterrupted movies!", text_s)

        tier_d, text_d = format_tiered_approval_notification(
            duration_days=30,
            plan_label="30 Days",
            expiry_date="2027-02-01 12:00",
        )
        self.assertEqual(tier_d, "DIAMOND_VIP")
        self.assertIn("💎 𝗗𝗜𝗔𝗠𝗢𝗡𝗗 𝗩𝗜𝗣 𝗨𝗡𝗟𝗢𝗖𝗞𝗘𝗗", text_d)
        self.assertIn("💎 DIAMOND VIP (30 Days)", text_d)
        self.assertIn("4GB+ Fast Stream", text_d)
        self.assertIn("Fastest Delivery", text_d)
        self.assertIn("Welcome to the VIP club!", text_d)

        tier_r, text_r = format_tiered_approval_notification(
            duration_days=90,
            plan_label="90 Days",
            expiry_date="2027-04-02 12:00",
        )
        self.assertEqual(tier_r, "ROYAL_ELITE")
        self.assertIn("👑 𝗥𝗢𝗬𝗔𝗟 𝗘𝗟𝗜𝗧𝗘 𝗨𝗡𝗟𝗢𝗖𝗞𝗘𝗗", text_r)
        self.assertIn("👑 ROYAL ELITE (90 Days)", text_r)
        self.assertIn("4GB+ Priority Stream", text_r)
        self.assertIn("Top Priority Speed", text_r)
        self.assertIn("Congrats! You unlocked the highest VIP tier!", text_r)

        text_t = format_topup_approval_notification(credits=25, new_balance=40)
        self.assertIn("⚡ 𝗧𝗢𝗣-𝗨𝗣 𝗦𝗨𝗖𝗖𝗘𝗦𝗦𝗙𝗨𝗟", text_t)
        self.assertIn("▸ Credited : +25 Searches", text_t)
        self.assertIn("▸ Balance  : 40 Total Extra", text_t)
        self.assertIn("Never Resets at Midnight", text_t)
        self.assertIn("after daily quota &amp; for Watch Online!", text_t)

    def test_payment_approved_keyboard_row(self) -> None:
        kb = payment_approved_keyboard()
        self.assertEqual(len(kb.inline_keyboard), 1)
        self.assertEqual(
            _extract_buttons(kb),
            [
                ("🔍 Search Now", "menu:search"),
                ("👤 My Profile", "menu:account"),
            ],
        )

    async def test_cb_review_payment_sends_all_four_tiers_and_buttons(self) -> None:
        cases = [
            (
                "PAY-W7",
                {"payment_id": "PAY-W7", "user_id": 101, "plan_id": "plan_7d", "duration_days": 7, "amount": 35, "currency": "INR"},
                {"expires_at": datetime(2027, 1, 9, 10, 0, tzinfo=timezone.utc), "daily_search_limit": 30},
                "🥇 𝗦𝗜𝗟𝗩𝗘𝗥 𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗢𝗡",
                "⭐ STAR PASS (7 Days)",
            ),
            (
                "PAY-M30",
                {"payment_id": "PAY-M30", "user_id": 102, "plan_id": "plan_30d", "duration_days": 30, "amount": 99, "currency": "INR"},
                {"expires_at": datetime(2027, 2, 1, 10, 0, tzinfo=timezone.utc), "daily_search_limit": 30},
                "💎 𝗗𝗜𝗔𝗠𝗢𝗡𝗗 𝗩𝗜𝗣 𝗨𝗡𝗟𝗢𝗖𝗞𝗘𝗗",
                "💎 DIAMOND VIP (30 Days)",
            ),
            (
                "PAY-Q90",
                {"payment_id": "PAY-Q90", "user_id": 103, "plan_id": "plan_90d", "duration_days": 90, "amount": 249, "currency": "INR"},
                {"expires_at": datetime(2027, 4, 2, 10, 0, tzinfo=timezone.utc), "daily_search_limit": 30},
                "👑 𝗥𝗢𝗬𝗔𝗟 𝗘𝗟𝗜𝗧𝗘 𝗨𝗡𝗟𝗢𝗖𝗞𝗘𝗗",
                "👑 ROYAL ELITE (90 Days)",
            ),
            (
                "PAY-TOP",
                {"payment_id": "PAY-TOP", "user_id": 104, "plan_id": "topup_20", "duration_days": 0, "amount": 18, "currency": "INR", "payment_type": "topup"},
                {"payment_type": "topup", "added_searches": 25, "extra_searches": 40},
                "⚡ 𝗧𝗢𝗣-𝗨𝗣 𝗦𝗨𝗖𝗖𝗘𝗦𝗦𝗙𝗨𝗟",
                "▸ Credited : +25 Searches",
            ),
        ]

        for pid, updated_doc, result_doc, expected_header, expected_line in cases:
            # 1) Fallback send_message path (no tracker message)
            wf = SimpleNamespace(approve_payment=AsyncMock(return_value=(updated_doc, result_doc)))
            bot = SimpleNamespace(send_message=AsyncMock(), edit_message_text=AsyncMock())
            cb = SimpleNamespace(
                data=f"payadm:ok:{pid}",
                from_user=SimpleNamespace(id=1),
                answer=AsyncMock(),
                message=SimpleNamespace(caption="", text="review", edit_caption=AsyncMock(), edit_text=AsyncMock()),
            )
            with patch("handlers.admin.payments.safe_edit_caption_or_text", new=AsyncMock()):
                await cb_review_payment(cb, bot, wf)  # type: ignore[arg-type]

            bot.send_message.assert_awaited_once()
            args, kwargs = bot.send_message.call_args
            self.assertEqual(args[0], updated_doc["user_id"])
            self.assertIn(expected_header, args[1])
            self.assertIn(expected_line, args[1])
            self.assertEqual(
                _extract_buttons(kwargs["reply_markup"]),
                [("🔍 Search Now", "menu:search"), ("👤 My Profile", "menu:account")],
            )

            # 2) Tracker edit path (status_chat_id + status_message_id present)
            tracked_doc = {**updated_doc, "status_chat_id": updated_doc["user_id"], "status_message_id": 888}
            wf2 = SimpleNamespace(approve_payment=AsyncMock(return_value=(tracked_doc, result_doc)))
            bot2 = SimpleNamespace(send_message=AsyncMock(), edit_message_text=AsyncMock())
            with patch("handlers.admin.payments.safe_edit_caption_or_text", new=AsyncMock()):
                await cb_review_payment(cb, bot2, wf2)  # type: ignore[arg-type]

            bot2.send_message.assert_not_awaited()
            bot2.edit_message_text.assert_awaited_once()
            ek = bot2.edit_message_text.call_args.kwargs
            self.assertIn(expected_header, ek["text"])
            self.assertIn(expected_line, ek["text"])
            self.assertEqual(
                _extract_buttons(ek["reply_markup"]),
                [("🔍 Search Now", "menu:search"), ("👤 My Profile", "menu:account")],
            )

    async def test_topup_menu_bold_lucky_offer_prices(self) -> None:
        from handlers.user.payments import cb_topup_menu

        def _dummy_t(key: str, default: str | None = None, **kwargs) -> str:
            if default is not None:
                return default.format(**kwargs)
            return key

        offer = {"lucky_bonus": 3, "discount_percent": 10, "expiry_minutes": 60, "claimed": False}
        repos = SimpleNamespace(
            get_extra_searches=AsyncMock(return_value=0),
            get_setting=AsyncMock(return_value={}),
            get_or_create_lucky_offer=AsyncMock(return_value=offer),
        )
        settings = SimpleNamespace(
            upi_id="rajdev9101@oksbi",
            lucky_offer_bonus_min=1,
            lucky_offer_bonus_max=10,
            lucky_offer_discounts=(10,),
            lucky_offer_expiry_minutes=60,
        )
        cb = SimpleNamespace(
            from_user=SimpleNamespace(id=77),
            message=SimpleNamespace(chat=SimpleNamespace(id=77, type="private"), message_id=12),
            answer=AsyncMock(),
        )
        with (
            patch("handlers.user.payments.render_screen", new=AsyncMock()) as mock_render,
            patch("handlers.user.payments._maybe_start_font_animation"),
            patch("handlers.user.payments._cancel_msg_font_animation"),
            patch("handlers.user.payments.reset_if_sliding_active"),
        ):
            await cb_topup_menu(cb, settings, repos, _dummy_t)  # type: ignore[arg-type]

        rendered = mock_render.call_args.kwargs["text"]
        self.assertIn("Buy 10 → Get 14 Total!", rendered)
        self.assertIn("▸ ⚡ <b>5 Searches</b> — <s>₹6</s> <b>₹5</b> · <i>5 total</i>", rendered)
        self.assertIn("▸ ⚡ <b>10 Searches</b> — <s>₹12</s> <b>₹10</b> 🎲 <i>(+3 Lucky Free)</i> · <b>14 total</b>", rendered)
        self.assertNotIn("5 Searches</b> — <s>₹5</s>", rendered)
        self.assertNotIn("5 Searches</b> — <s>₹6</s> <b>₹5</b> 🎲", rendered)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
