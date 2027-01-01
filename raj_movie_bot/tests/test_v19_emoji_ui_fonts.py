# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for emoji→AI routing, 6 upgraded showcase screens, and live font-style animation."""

from __future__ import annotations

import asyncio
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_features_v5  # noqa: F401, E402

from database.collections import DEFAULT_PLANS  # noqa: E402
from localization.manager import LocalizationManager  # noqa: E402
from payments.plans import (  # noqa: E402
    TOPUP_PACKS,
    format_plan_showcase_line,
    format_topup_showcase_line,
)
from services.ai_support import contains_emoji  # noqa: E402
from services.auto_delete import cancel_sliding_delete, schedule_or_reset_delete  # noqa: E402
from utils.fonts import (  # noqa: E402
    COMPACT_ANIMATION_STYLES,
    FONT_STYLE_NAMES,
    animate_font_cycle,
    cancel_font_cycle,
    has_font_cycle,
    start_font_cycle,
    swap_text_font_style,
    to_font_style,
)


def _make_bad_req(msg: str) -> Exception:
    from aiogram.exceptions import TelegramBadRequest

    try:
        return TelegramBadRequest(method=MagicMock(), message=msg)
    except TypeError:
        return TelegramBadRequest(msg)


def _make_retry(seconds: float = 0.01) -> Exception:
    from aiogram.exceptions import TelegramRetryAfter

    try:
        return TelegramRetryAfter(method=MagicMock(), message="Flood", retry_after=seconds)
    except TypeError:
        exc = TelegramRetryAfter("Flood")
        exc.retry_after = seconds  # type: ignore[attr-defined]
        return exc


class TestEmojiRoutingAndShowcaseUI(unittest.TestCase):
    def test_contains_emoji_detection(self) -> None:
        for txt in ("😂", "hi 🔥", "Avatar 😎", "🇮🇳", "❤️", "✨ hello", "1️⃣", "⭐"):
            self.assertTrue(contains_emoji(txt), f"Expected emoji detected in {txt!r}")
        for plain in ("Avatar 2024", "KGF Chapter 2 1080p", "पुष्पा 2", "দঙ্গল", "মুভি", "𝗣𝗥𝗘𝗠𝗜𝗨𝗠", "━━━━▸", ""):
            self.assertFalse(contains_emoji(plain), f"Unexpected emoji match in {plain!r}")

    def test_handle_plain_text_search_routes_emoji_messages_to_ai(self) -> None:
        from handlers.user.search import handle_plain_text_search

        async def _run() -> None:
            bot = MagicMock(get_me=AsyncMock(return_value=types.SimpleNamespace(username="testbot")))
            repos = MagicMock()
            repos.get_setting = AsyncMock(return_value={"ai_assistant_enabled": True})
            cache = MagicMock()
            premium = MagicMock()
            premium.get_user_tier_info = AsyncMock(return_value={"is_premium": False})
            settings = MagicMock()
            tmdb = MagicMock()
            ai_support = MagicMock()
            ai_support.is_configured = True
            ai_support.ask = AsyncMock(return_value={"ok": True, "text": "AI Emoji Reply!"})

            for sample in ("😂", "Avatar 🔥"):
                msg = MagicMock(
                    text=sample,
                    chat=types.SimpleNamespace(type="private", id=42),
                    from_user=types.SimpleNamespace(id=42, is_bot=False),
                    reply_to_message=None,
                    answer=AsyncMock(),
                )
                with patch("handlers.user.search.execute_search_screen", new=AsyncMock()) as mock_search:
                    await handle_plain_text_search(
                        msg,
                        bot=bot,
                        repos=repos,
                        cache=cache,
                        premium=premium,
                        settings=settings,
                        tmdb=tmdb,
                        t=lambda k, **kw: k,
                        is_admin=False,
                        ai_support=ai_support,
                        force_sub=None,
                    )
                mock_search.assert_not_awaited()
                msg.answer.assert_awaited_once()
                self.assertEqual(msg.answer.call_args.args[0], "AI Emoji Reply!")

        asyncio.run(_run())

    def test_all_six_upgraded_screens_render_cleanly_with_dynamic_values(self) -> None:
        from handlers.user.growth import (
            _build_free_credits_info_text,
            _build_free_credits_text,
            _format_claim_result,
        )
        from handlers.user.payments import _render_plans

        mgr = LocalizationManager(default_language="en")
        t = lambda _k, /, **kw: mgr.translate("en", _k, **kw)
        settings = types.SimpleNamespace(
            upi_id="rajdev9101@oksbi",
            premium_auto_delete_minutes=220,
            auto_delete_minutes=3,
            referral_reward_searches=4,
            streak_target_days=7,
            streak_reward_searches=5,
            free_daily_search_limit=3,
        )
        repos = MagicMock()
        repos.list_plans = AsyncMock(return_value=DEFAULT_PLANS)
        repos.get_setting = AsyncMock(return_value={})

        async def _check() -> None:
            # 1. Premium Plans
            plans_text, _ = await _render_plans(repos, settings, t)
            ET.fromstring(f"<root>{plans_text}</root>")
            self.assertIn("𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗦𝗨𝗕𝗦𝗖𝗥𝗜𝗣𝗧𝗜𝗢𝗡 𝗣𝗟𝗔𝗡𝗦 (₹)", plans_text)
            self.assertIn("<code>220 min</code>", plans_text)
            self.assertIn("<code>3 min</code>", plans_text)
            self.assertIn("<code>rajdev9101@oksbi</code>", plans_text)
            for plan in DEFAULT_PLANS:
                self.assertIn(format_plan_showcase_line(plan), plans_text)

            # 2. Free Credits Hub
            hub_text = _build_free_credits_text(settings, t=t)
            ET.fromstring(f"<root>{hub_text}</root>")
            self.assertIn("𝗙𝗥𝗘𝗘 𝗖𝗥𝗘𝗗𝗜𝗧𝗦 𝗛𝗨𝗕", hub_text)
            self.assertIn("<code>+4</code>", hub_text)
            self.assertIn("<code>+5</code>", hub_text)

            # 3. Daily Check-In Claimed (Day 3 / 7, reward_searches=0 from repo on intermediate day)
            claim_text = _format_claim_result(
                {"display_streak": 3, "target_days": 7, "extra_searches": 11, "reward_searches": 0},
                t=t,
                streak_reward=5,
            )
            ET.fromstring(f"<root>{claim_text}</root>")
            self.assertIn("𝗗𝗔𝗜𝗟𝗬 𝗖𝗛𝗘𝗖𝗞-𝗜𝗡 𝗖𝗟𝗔𝗜𝗠𝗘𝗗", claim_text)
            self.assertIn("Day 3 / 7", claim_text)
            self.assertIn("▓▓▓░░░░", claim_text)
            self.assertIn("+5 Bonus Searches", claim_text)
            self.assertIn("11 searches", claim_text)

            # 4. Redeem Prompt
            redeem_text = mgr.translate("en", "redeem_prompt_text")
            ET.fromstring(f"<root>{redeem_text}</root>")
            self.assertIn("𝗥𝗘𝗗𝗘𝗘𝗠 𝗣𝗥𝗢𝗠𝗢 𝗖𝗢𝗗𝗘", redeem_text)
            self.assertIn("official channel is mandatory", redeem_text)

            # 5. Free Credits Info & Rules
            info_text = _build_free_credits_info_text(settings, t=t)
            ET.fromstring(f"<root>{info_text}</root>")
            self.assertIn("𝗙𝗥𝗘𝗘 𝗖𝗥𝗘𝗗𝗜𝗧𝗦 — 𝗜𝗡𝗙𝗢 &amp; 𝗥𝗨𝗟𝗘𝗦", info_text)
            self.assertIn("Plan Comparison", info_text)
            self.assertIn("official channel is mandatory", info_text)

            # 6. Top-Up Wallet
            topup_text = mgr.translate("en", "topup_header_text", balance=19) + "\n" + "\n".join(
                format_topup_showcase_line(pack) for pack in TOPUP_PACKS
            ) + "\n━━━━━━━━━━━━━━━━━━\n" + mgr.translate("en", "upi_id_label", upi_id="rajdev9101@oksbi")
            ET.fromstring(f"<root>{topup_text}</root>")
            self.assertIn("𝗦𝗘𝗔𝗥𝗖𝗛 𝗧𝗢𝗣-𝗨𝗣 𝗪𝗔𝗟𝗟𝗘𝗧", topup_text)
            self.assertIn("<code>19 searches</code>", topup_text)
            self.assertIn("<code>₹99</code> 🎁 <i>(+10 Free)</i> · <b>110 total</b>", topup_text)

        asyncio.run(_check())

    def test_swap_text_font_style_preserves_html_and_cycles_all_14_styles(self) -> None:
        base = "<b>💎 𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗣𝗟𝗔𝗡𝗦</b>\n━━━━━━━━━━━━━━━━━━\n<code>₹119</code>"
        seen: set[str] = set()
        for style in FONT_STYLE_NAMES:
            swapped = swap_text_font_style(base, style, header_only=True)
            ET.fromstring(f"<root>{swapped}</root>")
            self.assertTrue(swapped.startswith("<b>💎 "))
            self.assertTrue(swapped.endswith("\n━━━━━━━━━━━━━━━━━━\n<code>₹119</code>"))
            seen.add(swapped.splitlines()[0])
        self.assertEqual(len(seen), len(FONT_STYLE_NAMES))
        self.assertNotEqual(to_font_style("HELLO", "Monospace"), to_font_style("HELLO", "Bold Italic"))

    def test_animate_font_cycle_finite_and_error_safe(self) -> None:
        from utils.fonts import ACTIVE_ANIMATION_TASKS, SHOWCASE_ANIMATION_STYLES, cancel_font_animation

        async def _run() -> None:
            dummy_markup = object()
            # 1. Exact finite cycle count, preserves parse_mode='HTML' and reply_markup
            bot = MagicMock(edit_message_text=AsyncMock())
            count = await animate_font_cycle(
                bot,
                1001,
                55,
                base_text="<b>💎 𝗣𝗥𝗘𝗠𝗜𝗨𝗠</b>\nBody",
                reply_markup=dummy_markup,
                styles=COMPACT_ANIMATION_STYLES,
                interval_seconds=0.0,
                max_cycles=3,
            )
            self.assertEqual(count, 3)
            self.assertEqual(bot.edit_message_text.await_count, 3)
            edited_headers = []
            for call in bot.edit_message_text.call_args_list:
                self.assertEqual(call.kwargs["parse_mode"], "HTML")
                self.assertIs(call.kwargs["reply_markup"], dummy_markup)
                ET.fromstring(f"<root>{call.kwargs['text']}</root>")
                edited_headers.append(call.kwargs["text"].splitlines()[0])
            # Bold Italic -> Monospace -> Bold Sans (3 distinct headers)
            self.assertEqual(len(set(edited_headers)), 3)
            self.assertEqual(edited_headers[-1], "<b>💎 𝗣𝗥𝗘𝗠𝗜𝗨𝗠</b>")

            # 2. MessageNotModified ignored, RetryAfter handled, deleted message stops loop and logs WARNING
            bot2 = MagicMock(
                edit_message_text=AsyncMock(
                    side_effect=[
                        _make_bad_req("Bad Request: message is not modified"),
                        _make_retry(0.01),
                        None,
                        _make_bad_req("Bad Request: message to edit not found"),
                        None,
                    ]
                )
            )
            with self.assertLogs("utils.fonts", level="WARNING") as cm:
                count2 = await animate_font_cycle(
                    bot2,
                    1001,
                    56,
                    base_text="<b>🎁 𝗛𝗨𝗕</b>\nBody",
                    interval_seconds=0.0,
                    max_cycles=6,
                )
            self.assertEqual(count2, 1)
            self.assertEqual(bot2.edit_message_text.await_count, 4)
            self.assertTrue(any("rate-limited" in msg for msg in cm.output))
            self.assertTrue(any("message to edit not found" in msg for msg in cm.output))

            # 3. Managed start_font_cycle tracks ACTIVE_ANIMATION_TASKS & cancels via cancel_font_animation / auto_delete
            bot3 = MagicMock(edit_message_text=AsyncMock(), delete_message=AsyncMock())
            t1 = start_font_cycle(
                bot3,
                2002,
                77,
                base_text="<b>⚡ 𝗪𝗔𝗟𝗟𝗘𝗧</b>\nBody",
                interval_seconds=5.0,
                max_cycles=len(SHOWCASE_ANIMATION_STYLES),
            )
            self.assertIsNotNone(t1)
            self.assertIn((2002, 77), ACTIVE_ANIMATION_TASKS)
            self.assertTrue(has_font_cycle(2002, 77))
            self.assertTrue(cancel_font_animation(2002, 77))
            await asyncio.sleep(0)
            self.assertFalse(has_font_cycle(2002, 77))
            self.assertNotIn((2002, 77), ACTIVE_ANIMATION_TASKS)

            start_font_cycle(
                bot3,
                2002,
                88,
                base_text="<b>⚡ 𝗪𝗔𝗟𝗟𝗘𝗧</b>\nBody",
                interval_seconds=5.0,
                max_cycles=len(SHOWCASE_ANIMATION_STYLES),
            )
            schedule_or_reset_delete(bot3, 2002, 88, 60.0)
            self.assertTrue(has_font_cycle(2002, 88))
            cancel_sliding_delete(2002, 88)
            await asyncio.sleep(0)
            self.assertFalse(has_font_cycle(2002, 88))

        asyncio.run(_run())

    def test_start_has_no_font_animation_and_profile_cancels_active_animation(self) -> None:
        from handlers.user.account import cb_account
        from handlers.user.payments import cb_premium_menu
        from handlers.user.start import cmd_start
        from utils.fonts import ACTIVE_ANIMATION_TASKS

        async def _run() -> None:
            # 1. /start must NEVER start font animation
            import re

            start_mod_text = (ROOT / "handlers" / "user" / "start.py").read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"\bstart_font_cycle\b", start_mod_text))
            self.assertIsNone(re.search(r"\banimate_font_cycle\b", start_mod_text))

            bot = MagicMock(edit_message_text=AsyncMock(), edit_message_caption=AsyncMock())
            sent_welcome = types.SimpleNamespace(chat=types.SimpleNamespace(id=3003), message_id=101, photo=[object()])
            msg = MagicMock(
                text="/start",
                from_user=types.SimpleNamespace(id=3003, first_name="Raj"),
                chat=types.SimpleNamespace(id=3003, type="private"),
            )
            repos = MagicMock()
            repos.get_setting = AsyncMock(return_value={})
            repos.list_plans = AsyncMock(return_value=DEFAULT_PLANS)
            settings = types.SimpleNamespace(
                bot_name="Test Bot",
                upi_id="test@oksbi",
                premium_auto_delete_minutes=220,
                auto_delete_minutes=3,
                voice_guide_cooldown_seconds=600,
                banner_urls=(),
                banner_url="",
            )
            with (
                patch("handlers.user.start._send_and_delete_welcome_intro", new=AsyncMock()),
                patch("handlers.user.start._send_start_banner", new=AsyncMock(return_value=sent_welcome)),
                patch("handlers.user.start.schedule_object_delete"),
            ):
                await cmd_start(
                    msg,
                    bot=bot,
                    settings=settings,
                    repos=repos,
                    db_manager=MagicMock(),
                    cache=MagicMock(),
                    premium=MagicMock(),
                    tmdb=MagicMock(),
                    t=lambda k, **kw: k,
                )
            self.assertNotIn((3003, 101), ACTIVE_ANIMATION_TASKS)
            cancel_sliding_delete(3003, 101)

            # 2. cb_premium_menu animates the NEWLY SENT message_id returned by safe_edit_or_send
            old_msg = types.SimpleNamespace(chat=types.SimpleNamespace(id=4004), message_id=200, photo=[object()])
            new_msg = types.SimpleNamespace(chat=types.SimpleNamespace(id=4004), message_id=201, photo=None)
            cb_prem = MagicMock(
                bot=bot,
                from_user=types.SimpleNamespace(id=4004, first_name="Raj", username=""),
                message=old_msg,
                answer=AsyncMock(),
            )
            with (
                patch("handlers.user.payments.safe_edit_or_send", new=AsyncMock(return_value=new_msg)),
                patch("handlers.user.payments._send_promo_audio", new=AsyncMock()),
            ):
                await cb_premium_menu(cb_prem, settings, repos, lambda k, **kw: k)
            self.assertNotIn((4004, 200), ACTIVE_ANIMATION_TASKS)
            self.assertIn((4004, 201), ACTIVE_ANIMATION_TASKS)

            # 3. Clicking My Profile immediately cancels active animation on that message
            cb_prof = MagicMock(
                bot=bot,
                from_user=types.SimpleNamespace(id=4004, first_name="Raj", username=""),
                message=new_msg,
                answer=AsyncMock(),
            )
            premium = MagicMock()
            premium.get_user_tier_info = AsyncMock(
                return_value={
                    "tier": "free",
                    "plan_name": "Free Plan",
                    "daily_limit": 3,
                    "used_today": 0,
                    "remaining_today": 3,
                    "extra_searches": 0,
                    "is_premium": False,
                    "is_trial": False,
                    "expires_at": None,
                }
            )
            with patch("handlers.user.account.safe_edit_or_send", new=AsyncMock()):
                await cb_account(cb_prof, premium, "en", lambda k, **kw: k)
            await asyncio.sleep(0)
            self.assertNotIn((4004, 201), ACTIVE_ANIMATION_TASKS)
            self.assertFalse(has_font_cycle(4004, 201))

            # 4. bot.py registers global callback cancellation middleware
            bot_py = (ROOT / "bot.py").read_text(encoding="utf-8")
            self.assertIn("_cancel_font_animation_middleware", bot_py)
            self.assertIn("cancel_font_animation(chat_id, msg_id)", bot_py)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
