# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for strict Force-Sub enforcement across groups, file callbacks, and API error fail-closed."""

from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from handlers.user.search import cb_send_file, handle_plain_text_search
from services.force_sub import ForceSubscribeService, TelegramAPIError


class _MemCache:
    def __init__(self) -> None:
        self._store: dict[str, object] = {}

    async def get_json(self, key: str):
        return self._store.get(key)

    async def set_json(self, key: str, value: object, ttl: int = 0) -> None:
        self._store[key] = value

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)


def _dummy_t(key: str, default: str = "", **kwargs):
    templates = {
        "force_sub_title": "Join Required Channels first.",
        "force_sub_missing": "Please join all required channels before verifying.",
        "btn_verify_join": "🔄 Verify / Try Again",
        "btn_join_channel": "Join {title}",
        "search_results_header": "Results for {query}: {count} ({page}/{total_pages})",
        "search_filters_label": "Filters: {filters}",
        "search_group_tap_hint": "Tap a button.",
        "file_not_found": "File not found.",
    }
    text = templates.get(key, default or key)
    try:
        return text.format(**kwargs)
    except Exception:
        return text


def _make_settings(*, fsub_channels: tuple[int, ...] = (-100555666,)) -> SimpleNamespace:
    return SimpleNamespace(
        default_force_sub_channels=fsub_channels,
        results_per_page=8,
        search_cache_ttl_seconds=60,
        funny_dubed="",
        daily_free_limit=3,
        auto_delete_minutes=0,
    )


class TestForceSubscribeService(unittest.TestCase):
    def test_left_member_blocked_and_joined_member_allowed(self) -> None:
        async def _run() -> None:
            repos = SimpleNamespace(
                get_setting=AsyncMock(return_value={"force_sub_enabled": True}),
                list_channels=AsyncMock(
                    return_value=[
                        {
                            "channel_id": -100555666,
                            "title": "Main Updates",
                            "username": "main_updates",
                            "invite_link": "https://t.me/main_updates",
                            "channel_type": "force_sub",
                            "enabled": True,
                        }
                    ]
                ),
            )
            cache = _MemCache()
            svc = ForceSubscribeService(repos, cache, settings=_make_settings())

            bot_left = MagicMock()
            bot_left.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="left"))
            missing = await svc.missing_channels(bot_left, 42)
            self.assertEqual(len(missing), 1)
            self.assertEqual(missing[0]["resolved_link"], "https://t.me/main_updates")
            self.assertIsNone(await cache.get_json("fsub:ok:42"))

            bot_member = MagicMock()
            bot_member.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="member"))
            missing_ok = await svc.missing_channels(bot_member, 42)
            self.assertEqual(missing_ok, [])
            self.assertTrue(await cache.get_json("fsub:ok:42"))

        asyncio.run(_run())

    def test_api_error_and_timeout_fail_closed_with_warning(self) -> None:
        async def _run() -> None:
            repos = SimpleNamespace(
                get_setting=AsyncMock(return_value={"force_sub_enabled": True}),
                list_channels=AsyncMock(
                    return_value=[
                        {
                            "channel_id": -100555666,
                            "title": "Main Updates",
                            "invite_link": "https://t.me/main_updates",
                            "channel_type": "force_sub",
                            "enabled": True,
                        }
                    ]
                ),
            )
            cache = _MemCache()
            svc = ForceSubscribeService(repos, cache)

            bot_err = MagicMock()
            bot_err.get_chat_member = AsyncMock(side_effect=TelegramAPIError("bot is not an admin"))
            with self.assertLogs("services.force_sub", level="WARNING") as logs:
                missing_err = await svc.missing_channels(bot_err, 99)
            self.assertEqual(len(missing_err), 1)
            self.assertIsNone(await cache.get_json("fsub:ok:99"))
            self.assertTrue(any("-100555666" in line and "fail-closed" in line for line in logs.output))

            bot_timeout = MagicMock()
            bot_timeout.get_chat_member = AsyncMock(side_effect=TimeoutError("network timeout"))
            with self.assertLogs("services.force_sub", level="WARNING"):
                missing_to = await svc.missing_channels(bot_timeout, 100)
            self.assertEqual(len(missing_to), 1)
            self.assertIsNone(await cache.get_json("fsub:ok:100"))

        asyncio.run(_run())

    def test_env_force_sub_channels_merged_when_db_empty(self) -> None:
        async def _run() -> None:
            repos = SimpleNamespace(
                get_setting=AsyncMock(return_value={}),
                list_channels=AsyncMock(return_value=[]),
            )
            svc = ForceSubscribeService(repos, _MemCache(), settings=_make_settings(fsub_channels=(-100777888,)))
            self.assertTrue(await svc.is_enabled())
            chans = await svc.get_required_channels()
            self.assertEqual([c["channel_id"] for c in chans], [-100777888])

        asyncio.run(_run())

    def test_db_false_does_not_override_env_channels_unless_manual_off(self) -> None:
        async def _run() -> None:
            # Regression: Migration 001 seeds force_sub_enabled=False on first boot
            repos_seeded_false = SimpleNamespace(
                get_setting=AsyncMock(return_value={"force_sub_enabled": False}),
                list_channels=AsyncMock(return_value=[]),
            )
            svc = ForceSubscribeService(
                repos_seeded_false,
                _MemCache(),
                settings=_make_settings(fsub_channels=(-100777888,)),
            )
            self.assertTrue(await svc.is_enabled())
            enabled, ch_ids = await svc.inspect_status()
            self.assertTrue(enabled)
            self.assertEqual(ch_ids, [-100777888])

            # Group plain-text search MUST block non-joined user and log [FSUB_TRACE]
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="left"))
            msg = SimpleNamespace(
                text="Pushpa",
                chat=SimpleNamespace(type="supergroup", id=-100999),
                from_user=SimpleNamespace(id=4444, is_bot=False),
                message_id=22,
                reply_to_message=None,
                answer=AsyncMock(),
            )
            repos_seeded_false.search_files = AsyncMock(return_value=[])
            with self.assertLogs("handlers.user.search", level="INFO") as logs:
                await handle_plain_text_search(
                    message=msg,
                    bot=bot,
                    repos=repos_seeded_false,
                    cache=_MemCache(),
                    premium=SimpleNamespace(),
                    settings=_make_settings(fsub_channels=(-100777888,)),
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                    force_sub=svc,
                )
            repos_seeded_false.search_files.assert_not_awaited()
            msg.answer.assert_awaited_once()
            self.assertTrue(any("[FSUB_TRACE]" in line and "BLOCK_MISSING" in line for line in logs.output))

            # Explicit Admin Panel OFF toggle (force_sub_manual_off=True) pauses Force-Sub
            repos_manual_off = SimpleNamespace(
                get_setting=AsyncMock(return_value={"force_sub_enabled": False, "force_sub_manual_off": True}),
                list_channels=AsyncMock(return_value=[]),
            )
            svc_off = ForceSubscribeService(
                repos_manual_off,
                _MemCache(),
                settings=_make_settings(fsub_channels=(-100777888,)),
            )
            self.assertFalse(await svc_off.is_enabled())

        asyncio.run(_run())

    def test_parse_int_tuple_strips_quotes_and_spaces(self) -> None:
        from config import _parse_int_tuple

        self.assertEqual(_parse_int_tuple('"-100111, -100222"'), (-100111, -100222))
        self.assertEqual(_parse_int_tuple("'-100333'; -100444"), (-100333, -100444))
        self.assertEqual(_parse_int_tuple('  -100555  -100666 '), (-100555, -100666))


class TestGroupSearchAndFileCallbackForceSub(unittest.TestCase):
    def _make_fsub_repos(self) -> SimpleNamespace:
        return SimpleNamespace(
            get_setting=AsyncMock(return_value={"force_sub_enabled": True}),
            list_channels=AsyncMock(
                return_value=[
                    {
                        "channel_id": -100555666,
                        "title": "Main Updates",
                        "invite_link": "https://t.me/main_updates",
                        "channel_type": "force_sub",
                        "enabled": True,
                    }
                ]
            ),
            search_files=AsyncMock(
                return_value=[
                    {
                        "fingerprint": "fp1234567890",
                        "title": "KGF",
                        "normalized_title": "kgf",
                        "file_name": "KGF.2018.1080p.mkv",
                        "quality": "1080p",
                        "year": 2018,
                        "languages": ["hindi"],
                        "file_size": 1000 * 1024 * 1024,
                    }
                ]
            ),
            get_file_by_fingerprint=AsyncMock(
                return_value={"fingerprint": "fp1234567890", "title": "KGF", "channel_id": -1001, "message_id": 5}
            ),
            list_all_file_titles=AsyncMock(return_value=[]),
            record_search=AsyncMock(),
        )

    def test_group_search_blocks_non_joined_and_allows_joined_or_admin(self) -> None:
        async def _run() -> None:
            repos = self._make_fsub_repos()
            fsub_cache = _MemCache()
            force_sub = ForceSubscribeService(repos, fsub_cache)
            premium = SimpleNamespace(
                consume_request=AsyncMock(return_value=(True, {"daily_limit": 3})),
                get_user_tier_info=AsyncMock(return_value={"is_premium": False}),
            )

            # 1) Non-joined normal user in group -> BLOCKED with Join + Verify buttons
            msg = SimpleNamespace(
                text="KGF",
                chat=SimpleNamespace(type="supergroup", id=-100999),
                from_user=SimpleNamespace(id=2001, is_bot=False),
                message_id=10,
                reply_to_message=None,
                answer=AsyncMock(),
            )
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="left"))

            await handle_plain_text_search(
                message=msg,
                bot=bot,
                repos=repos,
                cache=_MemCache(),
                premium=premium,
                settings=_make_settings(),
                tmdb=None,
                t=_dummy_t,
                is_admin=False,
                force_sub=force_sub,
            )
            repos.search_files.assert_not_awaited()
            msg.answer.assert_awaited_once()
            kb = msg.answer.call_args.kwargs["reply_markup"]
            btn_texts = [b.text for r in kb.inline_keyboard for b in r]
            self.assertIn("Join Main Updates", btn_texts)
            self.assertIn("🔄 Verify / Try Again", btn_texts)

            # 2) Same user AFTER joining -> movie results delivered
            bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="member"))
            msg2 = SimpleNamespace(
                text="KGF",
                chat=SimpleNamespace(type="supergroup", id=-100999),
                from_user=SimpleNamespace(id=2001, is_bot=False),
                message_id=11,
                reply_to_message=None,
                answer=AsyncMock(),
            )
            with patch("handlers.user.search._send_search_output", new_callable=AsyncMock) as mock_out:
                await handle_plain_text_search(
                    message=msg2,
                    bot=bot,
                    repos=repos,
                    cache=_MemCache(),
                    premium=premium,
                    settings=_make_settings(),
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                    force_sub=force_sub,
                )
                repos.search_files.assert_awaited_once()
                mock_out.assert_awaited_once()
                self.assertIn("Results for KGF: 1", mock_out.call_args.kwargs["text"])

            # 3) Admin bypasses even when status='left'
            bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="left"))
            msg3 = SimpleNamespace(
                text="KGF",
                chat=SimpleNamespace(type="supergroup", id=-100999),
                from_user=SimpleNamespace(id=1, is_bot=False),
                message_id=12,
                reply_to_message=None,
                answer=AsyncMock(),
            )
            with patch("handlers.user.search._send_search_output", new_callable=AsyncMock) as mock_out:
                await handle_plain_text_search(
                    message=msg3,
                    bot=bot,
                    repos=repos,
                    cache=_MemCache(),
                    premium=premium,
                    settings=_make_settings(),
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=True,
                    force_sub=force_sub,
                )
                mock_out.assert_awaited_once()

        asyncio.run(_run())

    def test_file_callback_blocks_non_joined_and_allows_joined(self) -> None:
        async def _run() -> None:
            repos = self._make_fsub_repos()
            fsub_cache = _MemCache()
            force_sub = ForceSubscribeService(repos, fsub_cache)
            premium = SimpleNamespace(
                consume_request=AsyncMock(return_value=(True, {"daily_limit": 3})),
                refund_request=AsyncMock(),
            )
            bot = MagicMock()
            bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="left"))

            cb = SimpleNamespace(
                data="file:fp1234567890:tok1",
                from_user=SimpleNamespace(id=3001),
                message=SimpleNamespace(
                    chat=SimpleNamespace(type="supergroup", id=-100999),
                    message_id=50,
                    answer=AsyncMock(),
                ),
                answer=AsyncMock(),
            )
            with patch("handlers.user.search.send_file_to_pm", new_callable=AsyncMock) as mock_send:
                await cb_send_file(
                    callback=cb,
                    bot=bot,
                    settings=_make_settings(),
                    repos=repos,
                    cache=_MemCache(),
                    premium=premium,
                    t=_dummy_t,
                    is_admin=False,
                    force_sub=force_sub,
                )
                mock_send.assert_not_awaited()
                premium.consume_request.assert_not_awaited()
                cb.answer.assert_awaited_once()
                cb.message.answer.assert_awaited_once()
                kb = cb.message.answer.call_args.kwargs["reply_markup"]
                btn_texts = [b.text for r in kb.inline_keyboard for b in r]
                self.assertIn("Join Main Updates", btn_texts)
                self.assertIn("🔄 Verify / Try Again", btn_texts)

            # After user joins -> file is delivered
            bot.get_chat_member = AsyncMock(return_value=SimpleNamespace(status="member"))
            cb2 = SimpleNamespace(
                data="file:fp1234567890:tok1",
                from_user=SimpleNamespace(id=3001),
                message=SimpleNamespace(
                    chat=SimpleNamespace(type="private", id=3001),
                    message_id=51,
                    answer=AsyncMock(),
                ),
                answer=AsyncMock(),
            )
            with patch("handlers.user.search.send_file_to_pm", new_callable=AsyncMock, return_value={"ok": True}) as mock_send:
                await cb_send_file(
                    callback=cb2,
                    bot=bot,
                    settings=_make_settings(),
                    repos=repos,
                    cache=_MemCache(),
                    premium=premium,
                    t=_dummy_t,
                    is_admin=False,
                    force_sub=force_sub,
                )
                premium.consume_request.assert_awaited_once()
                mock_send.assert_awaited_once()

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
