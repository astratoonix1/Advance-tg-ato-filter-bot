# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for v17 in-memory sliding/resetting idle auto-delete timers."""

from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from handlers.user.search import (
    _send_search_output,
    cb_search_lang_menu,
    cb_search_paginate,
    cb_search_year_decades,
    cb_send_file,
)
from handlers.user.start import cb_home, cb_more_menu
from services.auto_delete import (
    SEARCH_IDLE_DELETE_SECONDS,
    SEARCH_IDLE_RESET_SECONDS,
    START_IDLE_RESET_SECONDS,
    _SLIDING_DELETE_TASKS,
    cancel_sliding_delete,
    has_sliding_delete,
    reset_if_sliding_active,
    schedule_or_reset_delete,
)


def _dummy_t(key: str, default: str = "", **kwargs):
    text = default or key
    try:
        return text.format(**kwargs)
    except Exception:
        return text


class _MemCache:
    def __init__(self, initial: dict[str, object] | None = None) -> None:
        self._store: dict[str, object] = dict(initial or {})

    async def get_json(self, key: str):
        return self._store.get(key)

    async def set_json(self, key: str, value: object, ttl: int = 0) -> None:
        self._store[key] = value

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)


class TestSlidingAutoDeleteHelper(unittest.TestCase):
    def test_default_idle_timers_are_three_minutes(self) -> None:
        self.assertEqual(SEARCH_IDLE_DELETE_SECONDS, 180.0)
        self.assertEqual(SEARCH_IDLE_RESET_SECONDS, 180.0)
        self.assertEqual(START_IDLE_RESET_SECONDS, 180.0)

    def test_reschedule_cancels_old_task_and_cleans_up_dict(self) -> None:
        async def _run() -> None:
            bot = MagicMock()
            bot.delete_message = AsyncMock()

            t1 = schedule_or_reset_delete(bot, -1001, 42, delay_seconds=0.12)
            self.assertIsNotNone(t1)
            self.assertTrue(has_sliding_delete(-1001, 42))

            await asyncio.sleep(0.03)
            # Reset same (chat_id, message_id) -> t1 MUST be cancelled, t2 takes over
            t2 = schedule_or_reset_delete(bot, -1001, 42, delay_seconds=0.12)
            self.assertIsNotNone(t2)
            self.assertIsNot(t1, t2)
            await asyncio.sleep(0)  # let loop process cancellation
            self.assertTrue(t1.cancelled())
            self.assertTrue(has_sliding_delete(-1001, 42))
            self.assertIs(_SLIDING_DELETE_TASKS.get((-1001, 42)), t2)

            # Old deadline elapsed -> still not deleted because t2 reset the clock
            bot.delete_message.assert_not_awaited()

            # Wait for t2 to finish -> deleted ONCE and dict entry cleaned up
            await t2
            bot.delete_message.assert_awaited_once_with(chat_id=-1001, message_id=42)
            self.assertFalse(has_sliding_delete(-1001, 42))
            self.assertNotIn((-1001, 42), _SLIDING_DELETE_TASKS)

        asyncio.run(_run())

    def test_two_messages_tracked_independently_and_errors_ignored(self) -> None:
        async def _run() -> None:
            bot = MagicMock()
            bot.delete_message = AsyncMock(side_effect=[RuntimeError("msg already deleted"), None])

            t_a = schedule_or_reset_delete(bot, -1002, 10, delay_seconds=0.02)
            t_b = schedule_or_reset_delete(bot, -1002, 11, delay_seconds=0.05)
            self.assertTrue(has_sliding_delete(-1002, 10))
            self.assertTrue(has_sliding_delete(-1002, 11))

            await asyncio.gather(t_a, t_b)
            self.assertEqual(bot.delete_message.await_count, 2)
            self.assertFalse(has_sliding_delete(-1002, 10))
            self.assertFalse(has_sliding_delete(-1002, 11))

        asyncio.run(_run())

    def test_reset_if_sliding_active_only_extends_existing_timer(self) -> None:
        async def _run() -> None:
            bot = MagicMock()
            bot.delete_message = AsyncMock()

            # Standalone command message (NO active timer) -> untouched
            cb_standalone = SimpleNamespace(
                bot=bot,
                message=SimpleNamespace(chat=SimpleNamespace(id=500), message_id=1, delete=AsyncMock()),
            )
            self.assertIsNone(reset_if_sliding_active(cb_standalone, delay_seconds=0.2))
            self.assertFalse(has_sliding_delete(500, 1))

            # /start menu message WITH active timer -> cancelled & replaced
            t1 = schedule_or_reset_delete(bot, 500, 2, delay_seconds=0.5)
            cb_menu = SimpleNamespace(
                bot=bot,
                message=SimpleNamespace(chat=SimpleNamespace(id=500), message_id=2, delete=AsyncMock()),
            )
            t2 = reset_if_sliding_active(cb_menu, delay_seconds=0.5)
            self.assertIsNotNone(t2)
            await asyncio.sleep(0)
            self.assertTrue(t1.cancelled())
            cancel_sliding_delete(500, 2)

        asyncio.run(_run())


class TestSearchAndStartSlidingIntegration(unittest.TestCase):
    def test_send_search_output_schedules_initial_and_reset_delays(self) -> None:
        async def _run() -> None:
            sent_msg = SimpleNamespace(message_id=77, chat=SimpleNamespace(id=-100999), bot=MagicMock())
            msg_event = MagicMock()
            msg_event.chat = SimpleNamespace(id=-100999, type="supergroup")
            msg_event.bot = MagicMock()

            # Use a real dummy Message-like check by patching isinstance inside search.py
            with patch("handlers.user.search.render_screen", new_callable=AsyncMock, return_value=sent_msg), patch(
                "handlers.user.search.schedule_or_reset_delete"
            ) as mock_reset, patch("handlers.user.search.isinstance", side_effect=lambda obj, cls: obj is msg_event):
                await _send_search_output(
                    msg_event,
                    text="Results",
                    reply_markup=None,
                    poster=None,
                    is_group=False,
                )
            mock_reset.assert_called_once()
            self.assertEqual(mock_reset.call_args.args[1], -100999)
            self.assertEqual(mock_reset.call_args.args[2], 77)
            self.assertEqual(mock_reset.call_args.args[3], SEARCH_IDLE_DELETE_SECONDS)

            # CallbackQuery path -> SEARCH_IDLE_RESET_SECONDS
            cb_event = SimpleNamespace(message=sent_msg, bot=MagicMock())
            with patch("handlers.user.search.render_screen", new_callable=AsyncMock, return_value=sent_msg), patch(
                "handlers.user.search.schedule_or_reset_delete"
            ) as mock_reset:
                await _send_search_output(
                    cb_event,
                    text="Page 2",
                    reply_markup=None,
                    poster=None,
                    is_group=False,
                )
            mock_reset.assert_called_once()
            self.assertEqual(mock_reset.call_args.args[3], SEARCH_IDLE_RESET_SECONDS)

        asyncio.run(_run())

    def test_search_callbacks_and_file_button_reset_timer(self) -> None:
        async def _run() -> None:
            cache = _MemCache({"qtok:tok1": {"query": "KGF", "quality": "all"}})
            msg = SimpleNamespace(chat=SimpleNamespace(id=-100888, type="supergroup"), message_id=55, bot=MagicMock())
            cb = SimpleNamespace(
                data="sq:tok1:all:2",
                from_user=SimpleNamespace(id=10),
                message=msg,
                bot=MagicMock(),
                answer=AsyncMock(),
            )
            premium = SimpleNamespace(check_search_allowed=AsyncMock(return_value=(True, {})))
            with patch("handlers.user.search.execute_search_screen", new_callable=AsyncMock, return_value=("Page 2", None, None)), patch(
                "handlers.user.search._send_search_output", new_callable=AsyncMock
            ), patch("handlers.user.search.schedule_or_reset_delete") as mock_reset:
                await cb_search_paginate(
                    callback=cb,
                    repos=SimpleNamespace(),
                    cache=cache,
                    premium=premium,
                    settings=SimpleNamespace(),
                    tmdb=None,
                    t=_dummy_t,
                )
            mock_reset.assert_called()
            self.assertEqual(mock_reset.call_args.args[1:4], (-100888, 55, SEARCH_IDLE_RESET_SECONDS))

            # Language & Year filter buttons
            for fn, data_str in ((cb_search_lang_menu, "sfl:tok1"), (cb_search_year_decades, "sfy:tok1")):
                cb_f = SimpleNamespace(
                    data=data_str,
                    from_user=SimpleNamespace(id=10),
                    message=msg,
                    bot=MagicMock(),
                    answer=AsyncMock(),
                )
                with patch("handlers.user.search._send_search_output", new_callable=AsyncMock), patch(
                    "handlers.user.search.schedule_or_reset_delete"
                ) as mock_reset:
                    await fn(callback=cb_f, cache=cache, t=_dummy_t)
                mock_reset.assert_called()
                self.assertEqual(mock_reset.call_args.args[3], SEARCH_IDLE_RESET_SECONDS)

            # File button resets search list timer without altering delivered file auto-delete
            cb_file = SimpleNamespace(
                data="file:fp123:tok1",
                from_user=SimpleNamespace(id=10),
                message=msg,
                bot=MagicMock(),
                answer=AsyncMock(),
            )
            repos_f = SimpleNamespace(
                get_file_by_fingerprint=AsyncMock(return_value={"fingerprint": "fp123", "title": "KGF"}),
            )
            with patch("handlers.user.search.handle_file_delivery_callback", new_callable=AsyncMock), patch(
                "handlers.user.search.schedule_or_reset_delete"
            ) as mock_reset:
                await cb_send_file(
                    callback=cb_file,
                    bot=MagicMock(),
                    settings=SimpleNamespace(),
                    repos=repos_f,
                    cache=cache,
                    premium=premium,
                    t=_dummy_t,
                )
            mock_reset.assert_called_once()
            self.assertEqual(mock_reset.call_args.args[1:4], (-100888, 55, SEARCH_IDLE_RESET_SECONDS))

        asyncio.run(_run())

    def test_start_menu_buttons_reset_sliding_timer(self) -> None:
        async def _run() -> None:
            msg = SimpleNamespace(chat=SimpleNamespace(id=900, type="private"), message_id=12, photo=[object()], delete=AsyncMock())
            cb = SimpleNamespace(
                data="menu:more",
                from_user=SimpleNamespace(id=900, first_name="Raj"),
                message=msg,
                bot=MagicMock(),
                answer=AsyncMock(),
            )
            with patch("handlers.user.start.render_screen", new_callable=AsyncMock, return_value=msg), patch(
                "handlers.user.start.schedule_or_reset_object_delete"
            ) as mock_reset:
                await cb_more_menu(callback=cb, t=_dummy_t)
            mock_reset.assert_called_once()
            self.assertEqual(mock_reset.call_args.kwargs["delay_seconds"], START_IDLE_RESET_SECONDS)

            with patch("handlers.user.start.render_screen", new_callable=AsyncMock, return_value=msg), patch(
                "handlers.user.start.schedule_or_reset_object_delete"
            ) as mock_reset:
                await cb_home(
                    callback=cb,
                    settings=SimpleNamespace(
                        bot_name="Advance Auto-Filter Bot",
                        banner_urls=(),
                        banner_url="",
                        owner_name="Owner",
                        owner_username="owner",
                        movie_group="",
                        update_channel="",
                        support_group="",
                    ),
                    repos=SimpleNamespace(get_setting=AsyncMock(return_value={})),
                    db_manager=MagicMock(),
                    t=_dummy_t,
                )
            mock_reset.assert_called_once()
            self.assertEqual(mock_reset.call_args.kwargs["delay_seconds"], START_IDLE_RESET_SECONDS)

        asyncio.run(_run())

    def test_delivered_movie_file_timer_remains_untouched(self) -> None:
        src = (Path(__file__).resolve().parent.parent / "services" / "file_delivery.py").read_text(encoding="utf-8")
        self.assertIn("schedule_message_deletion", src)
        self.assertNotIn("schedule_or_reset_delete", src)
        self.assertNotIn("SEARCH_IDLE_DELETE_SECONDS", src)
        self.assertNotIn("SEARCH_IDLE_RESET_SECONDS", src)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
