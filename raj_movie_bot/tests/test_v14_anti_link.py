# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for Group Anti-Link protection (detection, bypass, delete+warn, LOG_CHANNEL_ID alert)."""

from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from services.anti_link import (
    ANTI_LINK_WARNING_TEXT,
    TelegramForbiddenError,
    clear_anti_link_caches,
    detect_link_in_message,
    enforce_group_anti_link,
)
from utils.log_channel import LogChannelService


def _make_settings(
    *,
    owner_id: int = 100,
    admin_ids: tuple[int, ...] = (200,),
    anti_link_exempt_admins: bool = False,
) -> SimpleNamespace:
    return SimpleNamespace(
        owner_id=owner_id,
        admin_ids=admin_ids,
        anti_link_exempt_admins=anti_link_exempt_admins,
    )


def _group_msg(
    *,
    text: str = "",
    caption: str = "",
    entities=(),
    caption_entities=(),
    user_id: int = 9001,
    first_name: str = "Spammer",
    username: str = "spam_user",
    sender_chat=None,
    chat_type: str = "supergroup",
    chat_id: int = -100777888,
    chat_title: str = "Test <Group>",
    message_id: int = 55,
) -> SimpleNamespace:
    return SimpleNamespace(
        chat=SimpleNamespace(type=chat_type, id=chat_id, title=chat_title),
        from_user=SimpleNamespace(id=user_id, first_name=first_name, last_name="", username=username),
        sender_chat=sender_chat,
        text=text,
        caption=caption,
        entities=entities,
        caption_entities=caption_entities,
        message_id=message_id,
    )


class TestGroupAntiLink(unittest.TestCase):
    def setUp(self) -> None:
        clear_anti_link_caches()

    def test_detects_urls_entities_captions_and_ignores_clean_queries(self) -> None:
        # Raw URLs & t.me & www
        for sample in (
            "Join https://example.com/free",
            "Check http://spam.site",
            "Watch at t.me/pirate_channel",
            "Visit www.badsite.xyz",
        ):
            ok, _ = detect_link_in_message(_group_msg(text=sample), bot_username="tonny2_bot")
            self.assertTrue(ok, f"Expected link detection for: {sample}")

        # Caption text_link entity
        ok_cap, snip_cap = detect_link_in_message(
            _group_msg(
                caption="Click here",
                caption_entities=[SimpleNamespace(type="text_link", url="https://hidden.link/x")],
            ),
            bot_username="tonny2_bot",
        )
        self.assertTrue(ok_cap)
        self.assertIn("https://hidden.link/x", snip_cap)

        # Spammy @channel mention blocked, @bot mention allowed
        ok_spam_m, _ = detect_link_in_message(
            _group_msg(
                text="Join @free_movies_channel",
                entities=[SimpleNamespace(type="mention", offset=5, length=20)],
            ),
            bot_username="tonny2_bot",
        )
        self.assertTrue(ok_spam_m)

        ok_bot_m, _ = detect_link_in_message(
            _group_msg(
                text="@tonny2_bot Leo",
                entities=[SimpleNamespace(type="mention", offset=0, length=11)],
            ),
            bot_username="tonny2_bot",
        )
        self.assertFalse(ok_bot_m)

        # Normal movie names & private chats must NOT trigger
        for safe in ("Leo 2023", "Mr.India", "2.0 Hindi", "Drishyam 2"):
            ok_safe, _ = detect_link_in_message(_group_msg(text=safe), bot_username="tonny2_bot")
            self.assertFalse(ok_safe, f"False positive on movie query: {safe}")

        ok_pm, _ = detect_link_in_message(_group_msg(text="https://example.com", chat_type="private"))
        self.assertFalse(ok_pm)

    def test_normal_user_link_deleted_warned_and_logged_escaped(self) -> None:
        async def _run() -> None:
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="member"))
            bot.delete_message = AsyncMock()
            bot.send_message = AsyncMock(return_value=MagicMock(message_id=999))
            log_ch = LogChannelService(log_channel_id=-100555444)

            msg = _group_msg(text="Watch free <script> https://evil.test/x", user_id=9001)
            blocked = await enforce_group_anti_link(
                bot,
                msg,
                settings=_make_settings(),
                log_channel=log_ch,
                is_edited=False,
                warning_delete_seconds=0.01,
            )
            self.assertTrue(blocked)
            bot.delete_message.assert_any_await(chat_id=-100777888, message_id=55)
            # First send_message is warning in group, second is alert in LOG_CHANNEL_ID
            self.assertEqual(bot.send_message.await_count, 2)
            warn_call = bot.send_message.call_args_list[0].kwargs
            self.assertEqual(warn_call["chat_id"], -100777888)
            self.assertEqual(warn_call["text"], ANTI_LINK_WARNING_TEXT)
            log_call = bot.send_message.call_args_list[1].kwargs
            self.assertEqual(log_call["chat_id"], -100555444)
            log_text = log_call["text"]
            self.assertIn("Anti-Link Deleted", log_text)
            self.assertIn("Test &lt;Group&gt;", log_text)
            self.assertIn("@spam_user", log_text)
            self.assertIn("9001", log_text)
            self.assertIn("&lt;script&gt;", log_text)

            # Allow warning auto-delete task to finish
            await asyncio.sleep(0.05)
            bot.delete_message.assert_any_await(chat_id=-100777888, message_id=999)

        asyncio.run(_run())

    def test_edited_message_logged_as_edited(self) -> None:
        async def _run() -> None:
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="member"))
            bot.delete_message = AsyncMock()
            bot.send_message = AsyncMock(return_value=MagicMock(message_id=1000))
            log_ch = LogChannelService(log_channel_id=-100555444)

            blocked = await enforce_group_anti_link(
                bot,
                _group_msg(text="Edited t.me/spam_ch", user_id=9002),
                settings=_make_settings(),
                log_channel=log_ch,
                is_edited=True,
                warning_delete_seconds=0,
            )
            self.assertTrue(blocked)
            self.assertIn("Edited", bot.send_message.call_args_list[1].kwargs["text"])

        asyncio.run(_run())

    def test_owner_admin_group_admin_and_anonymous_admin_bypassed(self) -> None:
        async def _run() -> None:
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot.delete_message = AsyncMock()
            bot.send_message = AsyncMock()
            log_ch = LogChannelService(log_channel_id=-100555444)

            # Owner
            self.assertFalse(
                await enforce_group_anti_link(
                    bot,
                    _group_msg(text="https://owner.link", user_id=100),
                    settings=_make_settings(owner_id=100, anti_link_exempt_admins=True),
                    log_channel=log_ch,
                )
            )
            # Bot Admin
            self.assertFalse(
                await enforce_group_anti_link(
                    bot,
                    _group_msg(text="https://admin.link", user_id=200),
                    settings=_make_settings(admin_ids=(200,), anti_link_exempt_admins=True),
                    log_channel=log_ch,
                )
            )
            # Anonymous group admin (sender_chat)
            self.assertFalse(
                await enforce_group_anti_link(
                    bot,
                    _group_msg(text="https://anon.link", user_id=9999, sender_chat=SimpleNamespace(id=-100777888)),
                    settings=_make_settings(anti_link_exempt_admins=True),
                    log_channel=log_ch,
                )
            )
            # Telegram group administrator
            bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="administrator"))
            self.assertFalse(
                await enforce_group_anti_link(
                    bot,
                    _group_msg(text="https://grpadmin.link", user_id=300),
                    settings=_make_settings(anti_link_exempt_admins=True),
                    log_channel=log_ch,
                )
            )
            # Telegram group creator
            bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="creator"))
            self.assertFalse(
                await enforce_group_anti_link(
                    bot,
                    _group_msg(text="https://creator.link", user_id=301),
                    settings=_make_settings(anti_link_exempt_admins=True),
                    log_channel=log_ch,
                )
            )
            bot.delete_message.assert_not_awaited()
            bot.send_message.assert_not_awaited()

        asyncio.run(_run())

    def test_missing_delete_permission_never_crashes(self) -> None:
        async def _run() -> None:
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="member"))
            bot.delete_message = AsyncMock(side_effect=TelegramForbiddenError("not enough rights to delete"))
            bot.send_message = AsyncMock()
            with self.assertLogs("services.anti_link", level="WARNING") as logs:
                blocked = await enforce_group_anti_link(
                    bot,
                    _group_msg(text="https://spam.link", user_id=9003),
                    settings=_make_settings(),
                )
            self.assertTrue(blocked)
            self.assertTrue(any("Delete Messages" in line for line in logs.output))
            bot.send_message.assert_not_awaited()

        asyncio.run(_run())

    def test_bot_wires_message_and_edited_message_middleware(self) -> None:
        bot_py = (Path(__file__).resolve().parent.parent / "bot.py").read_text(encoding="utf-8")
        self.assertIn("dp.message.outer_middleware(anti_link_mw)", bot_py)
        self.assertIn("dp.edited_message.outer_middleware(anti_link_edited_mw)", bot_py)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
