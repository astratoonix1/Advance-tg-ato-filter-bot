# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for the Interactive Admin Broadcast Wizard (FSM) and Users+Groups delivery."""

from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter

from database.collections import ALL_COLLECTIONS, Collections
from handlers.admin.broadcast import (
    BroadcastWizard,
    _show_preview,
    cb_broadcast_send,
    cb_broadcast_skip_media,
    cb_broadcast_skip_text,
    cb_broadcast_target,
    cb_open_broadcast_wizard,
    format_broadcast_summary,
    is_valid_broadcast_url,
    msg_broadcast_button_title,
    msg_broadcast_button_url,
    msg_broadcast_photo,
    msg_broadcast_text,
)
from keyboards.admin_kb import (
    admin_dashboard_keyboard,
    broadcast_target_keyboard,
    build_broadcast_markup,
)
from services.broadcaster import BroadcasterService


class _MemoryFSMState:
    def __init__(self) -> None:
        self.state = None
        self.data: dict = {}

    async def clear(self) -> None:
        self.state = None
        self.data = {}

    async def set_state(self, state) -> None:
        self.state = state

    async def update_data(self, **kwargs) -> None:
        self.data.update(kwargs)

    async def get_data(self) -> dict:
        return dict(self.data)


class TestBroadcastWizard(unittest.TestCase):
    def test_groups_collection_registered_and_dashboard_button_present(self) -> None:
        self.assertIn(Collections.GROUPS, ALL_COLLECTIONS)
        kb = admin_dashboard_keyboard(is_owner=True)
        cbs = [btn.callback_data for row in kb.inline_keyboard for btn in row]
        self.assertIn("admin:broadcast", cbs)

        tgt_kb = broadcast_target_keyboard()
        tgt_cbs = [btn.callback_data for row in tgt_kb.inline_keyboard for btn in row]
        self.assertEqual(tgt_cbs, ["bc:tgt:users", "bc:tgt:groups", "bc:tgt:both", "bc:cancel"])

    def test_url_validation_and_markup_builder(self) -> None:
        self.assertTrue(is_valid_broadcast_url("https://t.me/raj_movie_bot"))
        self.assertTrue(is_valid_broadcast_url("http://example.com/path"))
        self.assertTrue(is_valid_broadcast_url("tg://resolve?domain=telegram"))
        self.assertFalse(is_valid_broadcast_url("ftp://example.com"))
        self.assertFalse(is_valid_broadcast_url("t.me/no_scheme"))
        self.assertFalse(is_valid_broadcast_url("https://bad url with spaces"))
        self.assertFalse(is_valid_broadcast_url(""))

        markup = build_broadcast_markup(
            [
                {"text": "🚀 Start Tonny Bot", "url": "https://t.me/tonny_bot"},
                {"text": "📢 Channel", "url": "tg://resolve?domain=mychannel"},
            ]
        )
        self.assertIsNotNone(markup)
        self.assertEqual(len(markup.inline_keyboard), 2)
        self.assertEqual(markup.inline_keyboard[0][0].text, "🚀 Start Tonny Bot")
        self.assertEqual(markup.inline_keyboard[1][0].url, "tg://resolve?domain=mychannel")
        self.assertIsNone(build_broadcast_markup([]))

    def test_full_wizard_flow_validation_and_send(self) -> None:
        async def _run() -> None:
            state = _MemoryFSMState()

            # Step 1: Open wizard from Admin Panel
            cb_start = MagicMock()
            cb_start.answer = AsyncMock()
            cb_start.message = MagicMock()
            cb_start.message.answer = AsyncMock()
            await cb_open_broadcast_wizard(cb_start, state)
            self.assertEqual(state.state, BroadcastWizard.choosing_target)

            # Choose Both (Users + Groups)
            cb_tgt = MagicMock()
            cb_tgt.data = "bc:tgt:both"
            cb_tgt.answer = AsyncMock()
            cb_tgt.message = MagicMock()
            cb_tgt.message.answer = AsyncMock()
            await cb_broadcast_target(cb_tgt, state)
            self.assertEqual(state.state, BroadcastWizard.waiting_media)
            self.assertEqual(state.data["target"], "both")

            # Skip media -> trying to skip text too must warn and keep waiting_text
            cb_skip_m = MagicMock()
            cb_skip_m.answer = AsyncMock()
            cb_skip_m.message = MagicMock()
            cb_skip_m.message.answer = AsyncMock()
            await cb_broadcast_skip_media(cb_skip_m, state)
            self.assertEqual(state.state, BroadcastWizard.waiting_text)

            cb_skip_t = MagicMock()
            cb_skip_t.answer = AsyncMock()
            cb_skip_t.message = MagicMock()
            cb_skip_t.message.answer = AsyncMock()
            await cb_broadcast_skip_text(cb_skip_t, state)
            cb_skip_t.answer.assert_awaited_once()
            self.assertTrue(cb_skip_t.answer.await_args.kwargs.get("show_alert"))
            self.assertEqual(state.state, BroadcastWizard.waiting_text)

            # Send photo then text
            msg_photo = MagicMock()
            msg_photo.photo = [SimpleNamespace(file_id="small_id"), SimpleNamespace(file_id="big_photo_id")]
            msg_photo.answer = AsyncMock()
            await msg_broadcast_photo(msg_photo, state)
            self.assertEqual(state.data["photo_file_id"], "big_photo_id")
            self.assertEqual(state.state, BroadcastWizard.waiting_text)

            msg_txt = MagicMock()
            msg_txt.html_text = "<b>Big Announcement</b>"
            msg_txt.text = "Big Announcement"
            msg_txt.answer = AsyncMock()
            await msg_broadcast_text(msg_txt, state)
            self.assertEqual(state.data["text"], "<b>Big Announcement</b>")
            self.assertEqual(state.state, BroadcastWizard.button_prompt)

            # Button title + invalid URL rejected + valid URL saved
            msg_title = MagicMock()
            msg_title.text = "🚀 Start Tonny Bot"
            msg_title.answer = AsyncMock()
            await msg_broadcast_button_title(msg_title, state)
            self.assertEqual(state.state, BroadcastWizard.waiting_button_url)

            msg_bad_url = MagicMock()
            msg_bad_url.text = "not-a-url"
            msg_bad_url.answer = AsyncMock()
            await msg_broadcast_button_url(msg_bad_url, state)
            self.assertEqual(state.state, BroadcastWizard.waiting_button_url)
            self.assertEqual(len(state.data["buttons"]), 0)

            msg_ok_url = MagicMock()
            msg_ok_url.text = "https://t.me/tonny_bot"
            msg_ok_url.answer = AsyncMock()
            await msg_broadcast_button_url(msg_ok_url, state)
            self.assertEqual(state.state, BroadcastWizard.after_button)
            self.assertEqual(len(state.data["buttons"]), 1)

            # Confirm Send
            status_msg = MagicMock()
            status_msg.edit_text = AsyncMock()
            cb_send = MagicMock()
            cb_send.from_user = SimpleNamespace(id=999)
            cb_send.answer = AsyncMock()
            cb_send.message = MagicMock()
            cb_send.message.answer = AsyncMock(return_value=status_msg)

            broadcaster = MagicMock()
            broadcaster.broadcast_payload = AsyncMock(
                return_value={
                    "broadcast_id": "BC-TEST01",
                    "target": "both",
                    "total": 4,
                    "sent": 3,
                    "failed": 0,
                    "blocked": 1,
                    "users_sent": 2,
                    "users_failed": 0,
                    "users_blocked": 0,
                    "groups_sent": 1,
                    "groups_failed": 0,
                    "groups_blocked": 1,
                }
            )
            await cb_broadcast_send(cb_send, MagicMock(), broadcaster, state)
            self.assertIsNone(state.state)
            broadcaster.broadcast_payload.assert_awaited_once()
            edited = status_msg.edit_text.await_args.args[0]
            self.assertIn("Users: <b>2 sent / 0 failed</b>", edited)
            self.assertIn("Groups: <b>1 sent / 0 failed</b>", edited)

        asyncio.run(_run())

    def test_broadcaster_payload_handles_users_groups_retry_and_kicked(self) -> None:
        async def _run() -> None:
            repos = MagicMock()
            repos.iter_broadcast_user_ids = AsyncMock(return_value=[11, 22])
            repos.iter_broadcast_group_ids = AsyncMock(return_value=[-1001, -1002])
            repos.mark_group_inactive = AsyncMock()
            repos.create_broadcast = AsyncMock(return_value={"broadcast_id": "BC-WIZ1"})
            repos.finish_broadcast = AsyncMock()
            repos.log_activity = AsyncMock()

            bot = MagicMock()

            async def _fake_send_photo(chat_id, photo, caption=None, reply_markup=None):
                if chat_id == 11:
                    return True
                if chat_id == 22:
                    # First call triggers RetryAfter, second succeeds
                    if _fake_send_photo.retried:
                        return True
                    _fake_send_photo.retried = True
                    exc = TelegramRetryAfter("flood")
                    exc.retry_after = 0.01
                    raise exc
                if chat_id == -1001:
                    return True
                if chat_id == -1002:
                    raise TelegramForbiddenError("kicked")

            _fake_send_photo.retried = False
            bot.send_photo = AsyncMock(side_effect=_fake_send_photo)

            svc = BroadcasterService(repos, delay_seconds=0.02)
            report = await svc.broadcast_payload(
                bot=bot,
                admin_id=1,
                target="both",
                photo_file_id="pic_1",
                text="Hello all!",
                reply_markup=build_broadcast_markup([{"text": "Open", "url": "https://t.me/bot"}]),
            )
            self.assertEqual(report["users_sent"], 2)
            self.assertEqual(report["users_failed"], 0)
            self.assertEqual(report["groups_sent"], 1)
            self.assertEqual(report["groups_blocked"], 1)
            repos.mark_group_inactive.assert_awaited_once_with(-1002)

            summary = format_broadcast_summary(report)
            self.assertIn("Both (Users + Groups)", summary)
            self.assertIn("Users: <b>2 sent / 0 failed</b>", summary)
            self.assertIn("Groups: <b>1 sent / 0 failed</b>", summary)

        asyncio.run(_run())

    def test_preview_parse_mode_fallback_and_always_sends_confirm_buttons(self) -> None:
        async def _run() -> None:
            # Case 1: first preview fails with HTML parse error -> retries with parse_mode=None and sends confirm buttons
            state = _MemoryFSMState()
            await state.update_data(
                target="both",
                photo_file_id="pic_99",
                video_file_id=None,
                text="<b>Broken HTML",
                buttons=[{"text": "Open", "url": "https://t.me/bot"}],
            )
            msg = MagicMock()
            msg.answer = AsyncMock()
            msg.answer_photo = AsyncMock(
                side_effect=[TelegramBadRequest("can't parse entities"), True]
            )
            await _show_preview(msg, state)
            self.assertEqual(msg.answer_photo.await_count, 2)
            self.assertEqual(msg.answer_photo.await_args_list[1].kwargs.get("parse_mode"), None)
            # Preview keeps custom link button only; separate confirmation message has bc:send / bc:cancel
            preview_kb = msg.answer_photo.await_args_list[1].kwargs["reply_markup"]
            self.assertEqual(preview_kb.inline_keyboard[0][0].url, "https://t.me/bot")
            confirm_kb = msg.answer.await_args_list[-1].kwargs["reply_markup"]
            confirm_cbs = [b.callback_data for row in confirm_kb.inline_keyboard for b in row]
            self.assertEqual(confirm_cbs, ["bc:send", "bc:cancel"])

            # Case 2: both preview attempts fail -> shows exact error reason AND still sends confirm buttons
            msg_fail = MagicMock()
            msg_fail.answer = AsyncMock()
            msg_fail.answer_photo = AsyncMock(side_effect=TelegramBadRequest("BUTTON_URL_INVALID"))
            await _show_preview(msg_fail, state)
            last_text = msg_fail.answer.await_args_list[-1].args[0]
            self.assertIn("BUTTON_URL_INVALID", last_text)
            fail_kb = msg_fail.answer.await_args_list[-1].kwargs["reply_markup"]
            fail_cbs = [b.callback_data for row in fail_kb.inline_keyboard for b in row]
            self.assertEqual(fail_cbs, ["bc:send", "bc:cancel"])

        asyncio.run(_run())

    def test_deliver_payload_parse_mode_fallback(self) -> None:
        async def _run() -> None:
            repos = MagicMock()
            bot = MagicMock()
            bot.send_message = AsyncMock(
                side_effect=[TelegramBadRequest("can't parse entities"), True]
            )
            svc = BroadcasterService(repos, delay_seconds=0.02)
            await svc._deliver_payload(bot=bot, chat_id=42, text="<b>Unclosed", reply_markup=None)
            self.assertEqual(bot.send_message.await_count, 2)
            self.assertEqual(bot.send_message.await_args_list[1].kwargs.get("parse_mode"), None)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
