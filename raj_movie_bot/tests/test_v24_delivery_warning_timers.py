# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Regression tests for deep-link reaction flow, 3-button file layout + More toggle,
synced persistent warning reply, free-user low-credit reminders (<=2), updated timers,
and global button-click auto-delete timer reset."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from pathlib import Path
import sys
import types
from unittest.mock import AsyncMock, MagicMock, patch
import unittest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _ensure_stubs() -> None:
    if "aiogram" not in sys.modules:
        aiogram = types.ModuleType("aiogram")
        aiogram.BaseMiddleware = type("BaseMiddleware", (), {})
        aiogram.Bot = type("Bot", (), {})
        sys.modules["aiogram"] = aiogram


_ensure_stubs()

from handlers.user.stream import cb_file_more_toggle  # noqa: E402
from keyboards.user_kb import file_delivery_keyboard  # noqa: E402
from middlewares.command_reaction import (  # noqa: E402
    CommandReactionMiddleware,
    DEEP_LINK_REACTION_EMOJIS,
)
from services.auto_delete import (  # noqa: E402
    SEARCH_IDLE_DELETE_SECONDS,
    SEARCH_IDLE_RESET_SECONDS,
    START_IDLE_RESET_SECONDS,
    START_WELCOME_AUTO_DELETE_SECONDS,
)
from services.file_delivery import format_file_warning_text, send_file_to_pm  # noqa: E402
from services.lucky_offer import (  # noqa: E402
    LOW_CREDIT_0_TEXT,
    LOW_CREDIT_1_TEXT,
    LOW_CREDIT_2_TEXT,
    maybe_send_low_credit_reminder,
)
from utils.time_utils import utc_now  # noqa: E402


def _make_settings(**overrides) -> types.SimpleNamespace:
    defaults = dict(
        owner_id=100,
        all_admin_ids=(100, 101),
        admin_ids=(101,),
        owner_name="Operator",
        owner_username="op",
        movie_group="https://t.me/op_movies",
        update_channel="https://t.me/op_updates",
        support_group="https://t.me/op_support",
        auto_delete_minutes=3,
        premium_auto_delete_minutes=220,
        free_daily_search_limit=3,
        premium_daily_search_limit=250,
        history_limit_free=0,
        history_limit_premium=25,
        stream_base_url="https://stream.example.com",
        stream_secret="s" * 24,
        lucky_offer_bonus_min=1,
        lucky_offer_bonus_max=10,
        lucky_offer_discounts=(10, 15, 20),
        lucky_offer_expiry_minutes=60,
    )
    defaults.update(overrides)
    return types.SimpleNamespace(**defaults)


class TestV24DeliveryWarningAndTimers(unittest.TestCase):
    def test_compact_3_button_layout_and_more_toggle(self) -> None:
        async def _run() -> None:
            compact = file_delivery_keyboard(
                movie_group="https://t.me/op_movies",
                update_channel="https://t.me/op_updates",
                stream_callback="stream:fp_abc123",
                file_token="fp_abc123",
                expanded=False,
            )
            # Exactly 2 rows, 3 buttons: [Watch Online | More], [Update Channel]
            self.assertEqual(len(compact.inline_keyboard), 2)
            self.assertEqual(len(compact.inline_keyboard[0]), 2)
            self.assertEqual(len(compact.inline_keyboard[1]), 1)
            self.assertEqual(compact.inline_keyboard[0][0].text, "📺 Watch Online")
            self.assertEqual(compact.inline_keyboard[0][0].callback_data, "stream:fp_abc123")
            self.assertEqual(compact.inline_keyboard[0][1].callback_data, "fmore:open:fp_abc123")
            self.assertEqual(compact.inline_keyboard[1][0].text, "📢 Update Channel")

            # Click More -> expands to Info, Free Credits, Movie Group, Update Channel, Back
            msg = types.SimpleNamespace(
                reply_markup=compact,
                edit_reply_markup=AsyncMock(),
            )
            repos = types.SimpleNamespace(get_setting=AsyncMock(return_value={}))
            cb_open = types.SimpleNamespace(
                data="fmore:open:fp_abc123",
                message=msg,
                answer=AsyncMock(),
            )
            await cb_file_more_toggle(cb_open, repos=repos, settings=_make_settings())
            msg.edit_reply_markup.assert_awaited_once()
            exp_kb = msg.edit_reply_markup.call_args.kwargs["reply_markup"]
            exp_cbs = [b.callback_data for row in exp_kb.inline_keyboard for b in row if getattr(b, "callback_data", None)]
            exp_urls = [b.url for row in exp_kb.inline_keyboard for b in row if getattr(b, "url", None)]
            self.assertIn("info:creator", exp_cbs)
            self.assertIn("menu:free_credits", exp_cbs)
            self.assertIn("fmore:close:fp_abc123", exp_cbs)
            self.assertIn("stream:fp_abc123", exp_cbs)
            self.assertIn("https://t.me/op_movies", exp_urls)
            self.assertIn("https://t.me/op_updates", exp_urls)

            # Click Back -> collapses back to compact 3-button layout preserving Watch Online
            msg.reply_markup = exp_kb
            msg.edit_reply_markup.reset_mock()
            cb_close = types.SimpleNamespace(
                data="fmore:close:fp_abc123",
                message=msg,
                answer=AsyncMock(),
            )
            await cb_file_more_toggle(cb_close, repos=repos, settings=_make_settings())
            back_kb = msg.edit_reply_markup.call_args.kwargs["reply_markup"]
            self.assertEqual(len(back_kb.inline_keyboard), 2)
            self.assertEqual(back_kb.inline_keyboard[0][0].callback_data, "stream:fp_abc123")
            self.assertEqual(back_kb.inline_keyboard[0][1].callback_data, "fmore:open:fp_abc123")

        asyncio.run(_run())

    def test_send_file_to_pm_sends_warning_reply_synced_with_file_timer(self) -> None:
        async def _run() -> None:
            scheduled: list[tuple[int, int, object]] = []

            async def _fake_sched(*, chat_id: int, message_id: int, delete_at: object) -> None:
                scheduled.append((chat_id, message_id, delete_at))

            repos = types.SimpleNamespace(
                get_setting=AsyncMock(return_value={}),
                get_premium=AsyncMock(return_value=None),
                increment_file_access=AsyncMock(),
                schedule_pending_delete=AsyncMock(side_effect=_fake_sched),
            )
            bot = types.SimpleNamespace(
                copy_message=AsyncMock(return_value=types.SimpleNamespace(message_id=701)),
                send_message=AsyncMock(return_value=types.SimpleNamespace(message_id=702)),
                set_message_reaction=AsyncMock(),
            )
            doc = {
                "fingerprint": "fp_xyz987654321",
                "title": "Inception",
                "file_name": "Inception.mkv",
                "quality": "1080p",
                "channel_id": -1001,
                "message_id": 11,
                "media_type": "video",
                "file_id": "fid_1",
            }
            from services.file_delivery import WARNING_NOTIFICATION_DELAY_SECONDS, _bg_warning_tasks

            sleep_calls: list[float] = []

            async def _fake_sleep(secs: float) -> None:
                sleep_calls.append(float(secs))

            with patch("services.file_delivery.asyncio.sleep", side_effect=_fake_sleep):
                res = await send_file_to_pm(
                    bot,
                    user_id=500,
                    doc=doc,
                    settings=_make_settings(),
                    repos=repos,
                )
                self.assertTrue(res["ok"])
                self.assertEqual(res["message_id"], 701)
                self.assertEqual(res["warning_msg_id"], 0)
                self.assertTrue(res["warning_scheduled"])
                self.assertEqual(res["warning_delay_seconds"], WARNING_NOTIFICATION_DELAY_SECONDS)
                self.assertEqual(res["auto_delete_minutes"], 3)

                # File auto-delete is persisted immediately; warning waits 10s in background
                self.assertEqual(len(scheduled), 1)
                self.assertEqual((scheduled[0][0], scheduled[0][1]), (500, 701))
                bot.send_message.assert_not_awaited()

                await asyncio.gather(*list(_bg_warning_tasks))

            self.assertEqual(sleep_calls, [10.0])
            # Separate warning sent as reply to file message with Saved Messages guidance
            bot.send_message.assert_awaited_once()
            warn_kwargs = bot.send_message.call_args.kwargs
            self.assertEqual(warn_kwargs["chat_id"], 500)
            self.assertEqual(warn_kwargs["reply_to_message_id"], 701)
            self.assertIn("Saved Messages", warn_kwargs["text"])
            self.assertIn("3 minutes", warn_kwargs["text"])
            self.assertEqual(warn_kwargs["text"], format_file_warning_text(3))

            # Both file (701) and warning (702) scheduled with the EXACT SAME delete_at timestamp
            self.assertEqual(len(scheduled), 2)
            self.assertEqual({(c, m) for c, m, _ in scheduled}, {(500, 701), (500, 702)})
            self.assertEqual(scheduled[0][2], scheduled[1][2])

        asyncio.run(_run())

    def test_deep_link_start_uses_reaction_palette_and_free_low_credit_includes_zero(self) -> None:
        async def _run() -> None:
            mw = CommandReactionMiddleware()
            bot = MagicMock(set_message_reaction=AsyncMock())
            handler = AsyncMock(return_value="ok")
            dl_msg = types.SimpleNamespace(
                text="/start file_abc123",
                chat=types.SimpleNamespace(id=555, type="private"),
                message_id=321,
                bot=bot,
            )
            await mw(handler, dl_msg, {"bot": bot})
            await asyncio.sleep(0.02)
            chosen_reaction = bot.set_message_reaction.call_args.kwargs["reaction"][0]
            emoji = getattr(chosen_reaction, "emoji", None) or chosen_reaction.get("emoji")
            self.assertIn(emoji, DEEP_LINK_REACTION_EMOJIS)

            # Free user low-credit reminder fires at 2, 1, and 0 credits left; skips admin/is_exempt
            offer = {
                "lucky_bonus": 5,
                "discount_percent": 15,
                "expiry_minutes": 60,
                "expires_at": utc_now() + timedelta(minutes=60),
                "claimed": False,
            }
            repos = MagicMock(get_or_create_lucky_offer=AsyncMock(return_value=offer))
            settings = _make_settings()
            rem_bot = MagicMock(send_message=AsyncMock(return_value=types.SimpleNamespace(message_id=1)))
            with patch("services.lucky_offer.schedule_object_delete"):
                await maybe_send_low_credit_reminder(
                    rem_bot,
                    chat_id=77,
                    user_id=77,
                    tier_info={"tier": "admin", "is_exempt": True, "remaining": 0, "extra_searches": 0},
                    repos=repos,
                    settings=settings,
                )
                rem_bot.send_message.assert_not_awaited()

                await maybe_send_low_credit_reminder(
                    rem_bot,
                    chat_id=77,
                    user_id=77,
                    tier_info={"tier": "free", "remaining": 2, "extra_searches": 0},
                    repos=repos,
                    settings=settings,
                )
                self.assertIn(LOW_CREDIT_2_TEXT, rem_bot.send_message.call_args.kwargs["text"])
                kb_2 = rem_bot.send_message.call_args.kwargs["reply_markup"]
                cbs_2 = [b.callback_data for row in kb_2.inline_keyboard for b in row]
                self.assertIn("menu:premium", cbs_2)
                self.assertIn("menu:free_credits", cbs_2)

                await maybe_send_low_credit_reminder(
                    rem_bot,
                    chat_id=77,
                    user_id=77,
                    tier_info={"tier": "free", "remaining": 1, "extra_searches": 0},
                    repos=repos,
                    settings=settings,
                )
                self.assertIn(LOW_CREDIT_1_TEXT, rem_bot.send_message.call_args.kwargs["text"])

                await maybe_send_low_credit_reminder(
                    rem_bot,
                    chat_id=77,
                    user_id=77,
                    tier_info={"tier": "free", "remaining": 0, "extra_searches": 0},
                    repos=repos,
                    settings=settings,
                )
                self.assertIn(LOW_CREDIT_0_TEXT, rem_bot.send_message.call_args.kwargs["text"])

        asyncio.run(_run())

    def test_default_timers_and_global_callback_reset_wiring(self) -> None:
        from services.auto_delete import LOW_CREDIT_AUTO_DELETE_SECONDS
        from services.lucky_offer import LOW_CREDIT_DELAY_SECONDS

        self.assertEqual(START_WELCOME_AUTO_DELETE_SECONDS, 180)
        self.assertEqual(START_IDLE_RESET_SECONDS, 180.0)
        self.assertEqual(SEARCH_IDLE_DELETE_SECONDS, 120.0)
        self.assertEqual(SEARCH_IDLE_RESET_SECONDS, 120.0)
        self.assertEqual(LOW_CREDIT_AUTO_DELETE_SECONDS, 300)
        self.assertEqual(LOW_CREDIT_DELAY_SECONDS, 5.0)

        bot_src = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn("reset_if_sliding_active(", bot_src)
        self.assertIn("SEARCH_IDLE_RESET_SECONDS", bot_src)
        self.assertIn("START_IDLE_RESET_SECONDS", bot_src)

    def test_low_credit_delayed_5s_and_300s_not_shortened_by_menu_reset(self) -> None:
        from services.auto_delete import (
            LOW_CREDIT_AUTO_DELETE_SECONDS,
            _SLIDING_DELETE_DEADLINES,
            cancel_sliding_delete,
            reset_if_sliding_active,
            schedule_or_reset_delete,
        )
        from services.lucky_offer import LOW_CREDIT_DELAY_SECONDS, schedule_low_credit_reminder

        async def _run() -> None:
            events: list[str] = []
            sent_msg = types.SimpleNamespace(chat=types.SimpleNamespace(id=88), message_id=901)

            async def _fake_sleep(secs: float) -> None:
                events.append(f"sleep:{secs}")

            async def _fake_send(**kwargs):
                events.append("send")
                return sent_msg

            bot = MagicMock(send_message=AsyncMock(side_effect=_fake_send), delete_message=AsyncMock())
            repos = MagicMock(get_or_create_lucky_offer=AsyncMock(return_value=None))
            settings = _make_settings()

            # Admin/exempt and >2 remaining do NOT spawn a background task
            self.assertIsNone(
                schedule_low_credit_reminder(
                    bot,
                    chat_id=88,
                    user_id=88,
                    tier_info={"tier": "admin", "is_exempt": True, "remaining": 0, "extra_searches": 0},
                    repos=repos,
                    settings=settings,
                )
            )
            self.assertIsNone(
                schedule_low_credit_reminder(
                    bot,
                    chat_id=88,
                    user_id=88,
                    tier_info={"tier": "free", "remaining": 3, "extra_searches": 0},
                    repos=repos,
                    settings=settings,
                )
            )

            # Free user with 2 credits -> non-blocking task sleeps 5.0s, then sends with 300s auto-delete
            with patch("services.lucky_offer.asyncio.sleep", side_effect=_fake_sleep), patch(
                "services.lucky_offer.schedule_object_delete"
            ) as mock_del:
                task = schedule_low_credit_reminder(
                    bot,
                    chat_id=88,
                    user_id=88,
                    tier_info={"tier": "free", "remaining": 2, "extra_searches": 0},
                    repos=repos,
                    settings=settings,
                )
                self.assertIsNotNone(task)
                events.append("file_delivery_done")
                await task

            # File delivery finished BEFORE sleep:5.0 and send
            self.assertEqual(events, ["file_delivery_done", f"sleep:{LOW_CREDIT_DELAY_SECONDS}", "send"])
            mock_del.assert_called_once()
            self.assertEqual(mock_del.call_args.kwargs["delay_seconds"], float(LOW_CREDIT_AUTO_DELETE_SECONDS))

            # Sliding 180s menu reset must NOT shorten an active 300s low-credit timer
            schedule_or_reset_delete(bot, 88, 901, delay_seconds=300.0)
            before_deadline = _SLIDING_DELETE_DEADLINES[(88, 901)]
            cb = types.SimpleNamespace(
                bot=bot,
                message=types.SimpleNamespace(chat=types.SimpleNamespace(id=88), message_id=901, delete=AsyncMock()),
            )
            reset_if_sliding_active(cb, delay_seconds=180.0)
            after_deadline = _SLIDING_DELETE_DEADLINES[(88, 901)]
            self.assertGreaterEqual(after_deadline, before_deadline - 0.5)
            cancel_sliding_delete(88, 901)

        asyncio.run(_run())

    def test_free_exhausted_then_7d_premium_resets_usage_applies_250_and_clears_cache(self) -> None:
        from database.repositories import DatabaseRepositories
        from payments.workflow import PaymentWorkflow
        from services.cache import CacheService
        from services.premium import PremiumService
        from test_features_v5 import _InMemoryDB
        from utils.time_utils import today_key

        async def _run() -> None:
            db = _InMemoryDB()
            for col_name in ("admins", "subscriptions", "daily_usage", "payments", "activity_logs", "premium_users", "users"):
                col = db[col_name]
                if not hasattr(col, "insert_one"):
                    async def _ins(doc, _col=col):
                        _col.docs.append(dict(doc))
                        return types.SimpleNamespace(inserted_id=len(_col.docs))

                    col.insert_one = _ins
            repos = DatabaseRepositories(db)
            cache = CacheService(redis_url="")
            settings = _make_settings(premium_daily_search_limit=250)
            premium = PremiumService(repos, settings, cache=cache)
            wf = PaymentWorkflow(repos, cache=cache, settings=settings)

            uid = 9901
            admin_id = 1001
            await db["admins"].update_one({"user_id": admin_id}, {"$set": {"user_id": admin_id, "role": "owner"}}, upsert=True)
            await db["subscriptions"].update_one(
                {"plan_id": "plan_7d"},
                {
                    "$set": {
                        "plan_id": "plan_7d",
                        "name": "Starter — 7 Days",
                        "duration_days": 7,
                        "price": 35,
                        "currency": "INR",
                        "daily_search_limit": 15,
                        "active": True,
                    }
                },
                upsert=True,
            )
            # Simulate exhausted user with stale high usage (29) and populated caches
            await db["daily_usage"].update_one(
                {"user_id": uid, "date_key": today_key()},
                {"$set": {"user_id": uid, "date_key": today_key(), "count": 29}},
                upsert=True,
            )
            await cache.set_json(f"user_cache:{uid}", {"stale": True})
            await cache.set_json(f"quota_cache:{uid}", {"used": 29, "limit": 20})
            await cache.set_json(f"premium_status_cache:{uid}", {"is_premium": False})

            # Before purchase -> blocked as free user
            allowed_before, info_before = await premium.check_search_allowed(uid, handler="before_buy")
            self.assertFalse(allowed_before)
            self.assertFalse(info_before["is_premium"])

            # Submit & approve 7-day Premium plan (plan_7d -> 15/day, not legacy 250)
            pay = await wf.submit_request(user_id=uid, plan_id="plan_7d", reference_id="UPI99012345")
            _, prem_doc = await wf.approve_payment(payment_id=pay["payment_id"], admin_id=admin_id)
            self.assertEqual(prem_doc["daily_search_limit"], 15)

            # Caches cleared immediately
            self.assertIsNone(await cache.get_json(f"user_cache:{uid}"))
            self.assertIsNone(await cache.get_json(f"quota_cache:{uid}"))
            self.assertIsNone(await cache.get_json(f"premium_status_cache:{uid}"))

            # Usage reset to 0, bot_premium=True, daily_limit=15, search ALLOWED
            allowed_after, info_after = await premium.consume_request(uid, handler="after_buy")
            self.assertTrue(allowed_after)
            self.assertTrue(info_after["is_premium"])
            self.assertEqual(info_after["daily_limit"], 15)
            self.assertEqual(info_after["used_today"], 1)
            self.assertEqual(info_after["remaining"], 14)

        asyncio.run(_run())

    def test_strict_delivery_order_file_warning_10s_then_low_credit_15s(self) -> None:
        from handlers.user.start import cmd_start
        from services.auto_delete import LOW_CREDIT_AUTO_DELETE_SECONDS
        from services.file_delivery import WARNING_NOTIFICATION_DELAY_SECONDS, _bg_warning_tasks
        from services.lucky_offer import _bg_low_credit_tasks

        async def _run() -> None:
            events: list[str] = []

            async def _fake_copy(**kwargs):
                events.append("file_sent")
                return types.SimpleNamespace(message_id=801)

            async def _fake_send(**kwargs):
                if kwargs.get("reply_to_message_id") == 801:
                    events.append("warning_sent")
                    return types.SimpleNamespace(message_id=802)
                events.append("low_credit_sent")
                return types.SimpleNamespace(message_id=803, chat=types.SimpleNamespace(id=501))

            async def _fake_sleep(secs: float) -> None:
                events.append(f"sleep:{float(secs)}")

            bot = MagicMock(
                copy_message=AsyncMock(side_effect=_fake_copy),
                send_message=AsyncMock(side_effect=_fake_send),
                set_message_reaction=AsyncMock(),
            )
            doc = {
                "fingerprint": "fp_order_12345",
                "title": "Interstellar",
                "file_name": "Interstellar.mkv",
                "quality": "1080p",
                "channel_id": -1001,
                "message_id": 22,
                "media_type": "video",
                "file_id": "fid_order",
            }
            repos = MagicMock(
                get_setting=AsyncMock(return_value={}),
                get_file_by_fingerprint=AsyncMock(return_value=doc),
                get_premium=AsyncMock(return_value=None),
                increment_file_access=AsyncMock(),
                schedule_pending_delete=AsyncMock(),
                get_or_create_lucky_offer=AsyncMock(return_value=None),
            )
            premium = MagicMock(
                consume_request=AsyncMock(
                    return_value=(True, {"tier": "free", "remaining": 2, "extra_searches": 0, "daily_limit": 3})
                )
            )
            msg = MagicMock(
                text="/start file_fp_order_12345",
                from_user=types.SimpleNamespace(id=501, first_name="User"),
                chat=types.SimpleNamespace(id=501, type="private"),
                message_id=10,
                answer=AsyncMock(),
            )
            t_fn = lambda k, **kw: k
            with patch("services.file_delivery.asyncio.sleep", side_effect=_fake_sleep), patch(
                "services.lucky_offer.asyncio.sleep", side_effect=_fake_sleep
            ), patch("services.lucky_offer.schedule_object_delete") as mock_low_del:
                await cmd_start(
                    msg,
                    bot,
                    _make_settings(),
                    repos,
                    MagicMock(),
                    None,
                    premium,
                    None,
                    t_fn,
                    is_admin=False,
                )
                # File already delivered BEFORE warning or low-credit reminder ran
                self.assertEqual(events, ["file_sent"])
                msg.answer.assert_not_awaited()

                # Await both background tasks and verify strict order: file -> 10s warning -> 15s low-credit
                await asyncio.gather(*list(_bg_warning_tasks), *list(_bg_low_credit_tasks))
                self.assertEqual(
                    events,
                    [
                        "file_sent",
                        f"sleep:{WARNING_NOTIFICATION_DELAY_SECONDS}",
                        "warning_sent",
                        f"sleep:{WARNING_NOTIFICATION_DELAY_SECONDS + 5.0}",
                        "low_credit_sent",
                    ],
                )
                mock_low_del.assert_called_once()
                self.assertEqual(
                    mock_low_del.call_args.kwargs["delay_seconds"],
                    float(LOW_CREDIT_AUTO_DELETE_SECONDS),
                )

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
