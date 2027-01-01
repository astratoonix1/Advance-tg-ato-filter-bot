# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for strict no-DB anti-link, group->PM redirects, and red inline Cancel button."""

from __future__ import annotations

import asyncio
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_features_v5  # noqa: F401, E402

from database.collections import DEFAULT_PLANS  # noqa: E402
from keyboards.admin_kb import (  # noqa: E402
    admin_trial_cancel_keyboard,
    admin_trial_limit_keyboard,
    broadcast_cancel_only_keyboard,
    broadcast_preview_keyboard,
    broadcast_target_keyboard,
)
from keyboards.styles import (  # noqa: E402
    CANCEL_BUTTON_TEXT,
    CANCEL_CALLBACK_DATA,
    STYLE_RED,
    cancel_inline_keyboard,
    make_cancel_button,
)
from keyboards.user_kb import font_style_prompt_keyboard  # noqa: E402
from services.anti_link import (  # noqa: E402
    ANTI_LINK_WARNING_DELETE_SECONDS,
    ANTI_LINK_WARNING_TEXT,
    clear_anti_link_caches,
    detect_link_in_message,
    enforce_group_anti_link,
)
from services.auto_delete import TEMP_ALERT_AUTO_DELETE_SECONDS  # noqa: E402
from utils.fonts import ACTIVE_ANIMATION_TASKS, start_font_cycle  # noqa: E402
from utils.group_redirect import (  # noqa: E402
    build_private_redirect_url,
    clear_redirect_cache,
    detect_private_redirect_topic,
)


def _group_msg(
    text: str,
    *,
    user_id: int = 9001,
    chat_id: int = -100123456,
    chat_type: str = "supergroup",
    message_id: int = 77,
    sender_chat=None,
) -> types.SimpleNamespace:
    return types.SimpleNamespace(
        chat=types.SimpleNamespace(type=chat_type, id=chat_id, title="Movies Group"),
        from_user=types.SimpleNamespace(id=user_id, first_name="Alex", last_name="", username="alex", is_bot=False),
        sender_chat=sender_chat,
        text=text,
        caption="",
        entities=(),
        caption_entities=(),
        message_id=message_id,
    )


class TestAntiLinkStrictNoDB(unittest.TestCase):
    def setUp(self) -> None:
        clear_anti_link_caches()

    def test_detects_invite_and_protocol_links_and_aligns_timer(self) -> None:
        self.assertEqual(ANTI_LINK_WARNING_DELETE_SECONDS, float(TEMP_ALERT_AUTO_DELETE_SECONDS))
        for sample in (
            "https://example.com",
            "http://spam.site",
            "t.me/+AbCdEfGhIj",
            "t.me/joinchat/XYZ123",
            "tg://join?invite=Secret",
            "join:t.me/channel_spam",
            "www.pirate.site",
            "chat.whatsapp.com/ABC123",
            "discord.gg/movies",
            "bit.ly/freefile",
        ):
            has_link, _ = detect_link_in_message(_group_msg(sample), bot_username="rajbot")
            self.assertTrue(has_link, f"Expected link match for {sample!r}")

        for safe in ("Avatar 2009", "Mr.India", "2.0 Hindi", "Drishyam 2", "KGF Chapter 2"):
            has_link, _ = detect_link_in_message(_group_msg(safe), bot_username="rajbot")
            self.assertFalse(has_link, f"Unexpected link match for {safe!r}")

    def test_non_admin_link_deleted_no_db_write_and_sent_to_log_channel_fallback(self) -> None:
        anti_link_src = (ROOT / "services" / "anti_link.py").read_text(encoding="utf-8")
        mw_src = (ROOT / "middlewares" / "anti_link.py").read_text(encoding="utf-8")
        self.assertNotIn("repos", anti_link_src)
        self.assertNotIn("log_event", anti_link_src)
        self.assertNotIn("repos", mw_src)

        async def _run() -> None:
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=types.SimpleNamespace(username="rajbot"))
            bot.get_chat_member = AsyncMock(return_value=types.SimpleNamespace(status="member"))
            bot.delete_message = AsyncMock()
            bot.send_message = AsyncMock(return_value=types.SimpleNamespace(message_id=555))
            settings = types.SimpleNamespace(owner_id=100, admin_ids=(200,), log_channel_id=-100999888)

            blocked = await enforce_group_anti_link(
                bot,
                _group_msg("Join t.me/+SecretInvite now"),
                settings=settings,
                log_channel=None,
                warning_delete_seconds=0.01,
            )
            self.assertTrue(blocked)
            bot.delete_message.assert_any_await(chat_id=-100123456, message_id=77)
            self.assertEqual(bot.send_message.await_count, 2)
            self.assertEqual(bot.send_message.call_args_list[0].kwargs["text"], ANTI_LINK_WARNING_TEXT)
            log_kwargs = bot.send_message.call_args_list[1].kwargs
            self.assertEqual(log_kwargs["chat_id"], -100999888)
            self.assertIn("Anti-Link Deleted", log_kwargs["text"])
            self.assertIn("t.me/+SecretInvite", log_kwargs["text"])
            self.assertIn("9001", log_kwargs["text"])
            self.assertIn("-100123456", log_kwargs["text"])

            await asyncio.sleep(0.05)
            bot.delete_message.assert_any_await(chat_id=-100123456, message_id=555)

        asyncio.run(_run())


class TestGroupPrivateRedirect(unittest.TestCase):
    def setUp(self) -> None:
        clear_redirect_cache()

    def test_topic_detection_and_deeplink_urls(self) -> None:
        self.assertEqual(detect_private_redirect_topic("premium plans"), "premium")
        self.assertEqual(detect_private_redirect_topic("how to buy subscription"), "premium")
        self.assertEqual(detect_private_redirect_topic("upi payment"), "premium")
        self.assertEqual(detect_private_redirect_topic("top-up wallet"), "wallet")
        self.assertEqual(detect_private_redirect_topic("redeem code"), "redeem")
        self.assertEqual(detect_private_redirect_topic("free credits"), "credits")
        self.assertIsNone(detect_private_redirect_topic("Avatar 2009"))
        self.assertIsNone(detect_private_redirect_topic("KGF Chapter 2"))
        self.assertEqual(build_private_redirect_url("@raj_movie_bot", "premium"), "https://t.me/raj_movie_bot?start=premium")
        self.assertEqual(build_private_redirect_url("raj_movie_bot", "wallet"), "https://t.me/raj_movie_bot?start=wallet")
        self.assertEqual(build_private_redirect_url("raj_movie_bot", "redeem"), "https://t.me/raj_movie_bot?start=redeem")

    def test_group_text_and_commands_redirect_to_pm(self) -> None:
        from handlers.user.growth import cb_redeem_menu, cmd_free_credits, cmd_redeem
        from handlers.user.payments import cb_premium_menu, cb_topup_menu, cmd_myplan
        from handlers.user.search import handle_plain_text_search

        async def _run() -> None:
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=types.SimpleNamespace(username="raj_test_bot"))
            repos = MagicMock()
            repos.list_plans = AsyncMock(return_value=DEFAULT_PLANS)
            settings = types.SimpleNamespace(upi_id="test@oksbi", premium_auto_delete_minutes=220, auto_delete_minutes=3)
            t = lambda k, **kw: k

            def _make_grp_msg(txt: str):
                sent = types.SimpleNamespace(chat=types.SimpleNamespace(id=-100111), message_id=901)
                return MagicMock(
                    text=txt,
                    chat=types.SimpleNamespace(type="supergroup", id=-100111),
                    from_user=types.SimpleNamespace(id=42, is_bot=False),
                    reply_to_message=None,
                    bot=bot,
                    answer=AsyncMock(return_value=sent),
                )

            # 1. Plain text in group redirects instead of running movie search
            msg = _make_grp_msg("premium plans")
            with (
                patch("handlers.user.search.execute_search_screen", new=AsyncMock()) as mock_search,
                patch("utils.group_redirect.schedule_object_delete") as mock_del,
            ):
                await handle_plain_text_search(
                    msg,
                    bot=bot,
                    repos=repos,
                    cache=MagicMock(),
                    premium=MagicMock(),
                    settings=settings,
                    tmdb=MagicMock(),
                    t=t,
                    is_admin=False,
                    ai_support=None,
                    force_sub=None,
                )
            mock_search.assert_not_awaited()
            mock_del.assert_called_once()
            sent_text = msg.answer.call_args.args[0]
            sent_kb = msg.answer.call_args.kwargs["reply_markup"]
            self.assertIn("handled privately", sent_text)
            btn = sent_kb.inline_keyboard[0][0]
            self.assertEqual(btn.text, "🔒 Open in Private Chat")
            self.assertEqual(btn.url, "https://t.me/raj_test_bot?start=premium")

            # 2. Commands & callbacks in group redirect cleanly without leaking plans/UPI
            for coro_factory, expected_start in (
                (lambda m: cmd_myplan(m, settings, repos, t), "start=premium"),
                (lambda m: cmd_free_credits(m, settings, t), "start=credits"),
                (lambda m: cmd_redeem(m, MagicMock(set_state=AsyncMock()), repos, settings, t), "start=redeem"),
            ):
                gm = _make_grp_msg("/cmd")
                with patch("utils.group_redirect.schedule_object_delete"):
                    await coro_factory(gm)
                kb = gm.answer.call_args.kwargs["reply_markup"]
                self.assertIn(expected_start, kb.inline_keyboard[0][0].url)
                self.assertNotIn("test@oksbi", gm.answer.call_args.args[0])

            for cb_factory, expected_start in (
                (lambda cb: cb_premium_menu(cb, settings, repos, t), "start=premium"),
                (lambda cb: cb_topup_menu(cb, settings, repos, t), "start=wallet"),
                (lambda cb: cb_redeem_menu(cb, MagicMock(set_state=AsyncMock()), t), "start=redeem"),
            ):
                gm = _make_grp_msg("")
                cb = MagicMock(bot=bot, message=gm, from_user=types.SimpleNamespace(id=42), answer=AsyncMock())
                with patch("utils.group_redirect.schedule_object_delete"):
                    await cb_factory(cb)
                cb.answer.assert_awaited_once()
                kb = gm.answer.call_args.kwargs["reply_markup"]
                self.assertIn(expected_start, kb.inline_keyboard[0][0].url)

        asyncio.run(_run())

    def test_start_deeplinks_open_exact_private_screens(self) -> None:
        from handlers.user.start import cmd_start

        async def _run() -> None:
            repos = MagicMock()
            repos.list_plans = AsyncMock(return_value=DEFAULT_PLANS)
            repos.get_setting = AsyncMock(return_value={})
            repos.get_extra_searches = AsyncMock(return_value=12)
            settings = types.SimpleNamespace(
                upi_id="raj@oksbi",
                premium_auto_delete_minutes=220,
                auto_delete_minutes=3,
                referral_reward_searches=4,
                streak_target_days=7,
                streak_reward_searches=5,
                free_daily_search_limit=3,
            )
            t = lambda k, **kw: k
            state = MagicMock(set_state=AsyncMock())

            for payload, expected_hint in (
                ("premium", "𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗦𝗨𝗕𝗦𝗖𝗥𝗜𝗣𝗧𝗜𝗢𝗡 𝗣𝗟𝗔𝗡𝗦"),
                ("wallet", "𝗦𝗘𝗔𝗥𝗖𝗛 𝗧𝗢𝗣-𝗨𝗣 𝗪𝗔𝗟𝗟𝗘𝗧"),
                ("redeem", "𝗥𝗘𝗗𝗘𝗘𝗠 𝗣𝗥𝗢𝗠𝗢 𝗖𝗢𝗗𝗘"),
                ("credits", "𝗙𝗥𝗘𝗘 𝗖𝗥𝗘𝗗𝗜𝗧𝗦 𝗛𝗨𝗕"),
            ):
                msg = MagicMock(
                    text=f"/start {payload}",
                    chat=types.SimpleNamespace(id=77, type="private"),
                    from_user=types.SimpleNamespace(id=77, first_name="Raj"),
                    answer=AsyncMock(return_value=types.SimpleNamespace(chat=types.SimpleNamespace(id=77), message_id=999)),
                )
                with patch("handlers.user.payments._maybe_start_font_animation"), patch(
                    "handlers.user.growth._maybe_start_hub_font_animation"
                ):
                    await cmd_start(
                        msg,
                        bot=MagicMock(),
                        settings=settings,
                        repos=repos,
                        db_manager=MagicMock(),
                        cache=MagicMock(),
                        premium=MagicMock(),
                        tmdb=MagicMock(),
                        t=t,
                        state=state,
                    )
                msg.answer.assert_awaited_once()
                self.assertIn(expected_hint, msg.answer.call_args.args[0])
                if payload == "redeem":
                    state.set_state.assert_awaited_once()
                    kb = msg.answer.call_args.kwargs["reply_markup"]
                    self.assertEqual(kb.inline_keyboard[0][0].text, CANCEL_BUTTON_TEXT)

        asyncio.run(_run())


class TestRedInlineCancelButton(unittest.TestCase):
    def test_cancel_button_style_and_fallback(self) -> None:
        btn = make_cancel_button()
        self.assertEqual(btn.text, "🔴 Cancel")
        self.assertEqual(btn.callback_data, CANCEL_CALLBACK_DATA)
        self.assertEqual(btn.style, STYLE_RED)

        # Fallback when older aiogram rejects style kwarg
        class _LegacyBtn:
            def __init__(self, *, text: str, callback_data: str) -> None:
                self.text = text
                self.callback_data = callback_data

        with patch("aiogram.types.InlineKeyboardButton", _LegacyBtn):
            legacy = make_cancel_button()
        self.assertEqual(legacy.text, "🔴 Cancel")
        self.assertEqual(legacy.callback_data, CANCEL_CALLBACK_DATA)
        self.assertFalse(hasattr(legacy, "style"))

        # Shared keyboards expose 🔴 Cancel
        for kb in (
            cancel_inline_keyboard(),
            font_style_prompt_keyboard(),
            admin_trial_cancel_keyboard(),
            admin_trial_limit_keyboard(),
            broadcast_target_keyboard(),
            broadcast_cancel_only_keyboard(),
            broadcast_preview_keyboard(),
        ):
            texts = [b.text for row in kb.inline_keyboard for b in row]
            self.assertIn("🔴 Cancel", texts)

    def test_cb_fsm_cancel_clears_state_and_cancels_animation(self) -> None:
        from handlers.user.start import cb_fsm_cancel

        async def _run() -> None:
            bot = MagicMock(edit_message_text=AsyncMock())
            start_font_cycle(bot, 888, 111, base_text="<b>Test</b>", interval_seconds=5.0)
            self.assertIn((888, 111), ACTIVE_ANIMATION_TASKS)

            state = MagicMock(clear=AsyncMock())
            cb = MagicMock(
                bot=bot,
                message=types.SimpleNamespace(chat=types.SimpleNamespace(id=888), message_id=111, photo=None),
                answer=AsyncMock(),
            )
            with patch("handlers.user.start.render_screen", new=AsyncMock()) as mock_render:
                await cb_fsm_cancel(cb, state=state)
            await asyncio.sleep(0)
            state.clear.assert_awaited_once()
            self.assertNotIn((888, 111), ACTIVE_ANIMATION_TASKS)
            cb.answer.assert_awaited_once_with("❌ Action cancelled.", show_alert=False)
            self.assertIn("Action cancelled", mock_render.call_args.kwargs["text"])

        asyncio.run(_run())

    def test_payment_and_admin_prompts_attach_cancel_keyboard(self) -> None:
        from handlers.admin.indexing import cb_index_custom_range
        from handlers.admin.users import cb_users_search
        from handlers.user.payments import cb_submit_payment_proof, cb_submit_topup_proof

        async def _run() -> None:
            repos = MagicMock()
            repos.get_plan = AsyncMock(return_value={"plan_id": "plan_30d", "name": "30 Days", "price": 119, "currency": "INR"})
            state = MagicMock(set_state=AsyncMock(), update_data=AsyncMock())

            for fn, args in (
                (cb_submit_payment_proof, (MagicMock(data="payproof:plan_30d", message=MagicMock(chat=types.SimpleNamespace(type="private"), answer=AsyncMock()), answer=AsyncMock()), state, repos, lambda k, **kw: k)),
                (cb_submit_topup_proof, (MagicMock(data="topupproof:topup_10", message=MagicMock(chat=types.SimpleNamespace(type="private"), answer=AsyncMock()), answer=AsyncMock()), state, lambda k, **kw: k)),
                (cb_users_search, (MagicMock(message=MagicMock(answer=AsyncMock()), answer=AsyncMock()), state)),
                (cb_index_custom_range, (MagicMock(data="index:custom:-100555:250", message=MagicMock(answer=AsyncMock()), answer=AsyncMock()), state)),
            ):
                await fn(*args)
                cb = args[0]
                kb = cb.message.answer.call_args.kwargs["reply_markup"]
                self.assertEqual(kb.inline_keyboard[0][0].text, "🔴 Cancel")
                self.assertEqual(kb.inline_keyboard[0][0].callback_data, CANCEL_CALLBACK_DATA)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
