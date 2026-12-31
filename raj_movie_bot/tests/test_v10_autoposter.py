# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for Update Channel auto-poster (numeric ID, Get Movie button, FloodWait & error safety)."""

from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from services.update_channel import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
    _parse_channel_target,
    format_update_channel_caption,
    publish_new_upload_to_update_channel,
)


def _make_settings(*, update_channel_id: str = "-1001234567890") -> SimpleNamespace:
    return SimpleNamespace(
        update_channel_id=update_channel_id,
        owner_id=100,
        owner_name="Owner",
        owner_username="owner_bot",
        movie_group="https://t.me/movie_grp",
        update_channel="https://t.me/update_ch",
        support_group="https://t.me/support_grp",
    )


def _make_repos() -> SimpleNamespace:
    return SimpleNamespace(
        get_setting=AsyncMock(return_value={"update_channel_autopost": True}),
        has_recent_update_post=AsyncMock(return_value=False),
        record_update_post=AsyncMock(),
    )


def _make_doc() -> dict:
    return {
        "fingerprint": "abcdef0123456789abcdef0123456789",
        "title": "Kalki 2898 AD",
        "normalized_title": "kalki 2898 ad",
        "year": 2024,
        "quality": "1080p",
        "languages": ["hindi", "telugu"],
        "file_size": 2400 * 1024 * 1024,
    }


class TestAutoPoster(unittest.TestCase):
    def test_numeric_channel_id_parsing_and_disable_values(self) -> None:
        self.assertEqual(_parse_channel_target("-1001234567890"), -1001234567890)
        self.assertIsNone(_parse_channel_target("0"))
        self.assertIsNone(_parse_channel_target(""))
        self.assertIsNone(_parse_channel_target("   "))

    def test_caption_stays_under_1024_chars(self) -> None:
        long_doc = {
            "title": "A" * 1500,
            "normalized_title": "a" * 100,
            "year": 2026,
            "quality": "4K",
            "languages": ["hindi"],
        }
        caption = format_update_channel_caption(long_doc)
        self.assertLessEqual(len(caption), 1024)

    def test_disabled_when_channel_id_zero_or_empty(self) -> None:
        async def _run() -> None:
            bot = MagicMock()
            bot.send_photo = AsyncMock()
            bot.send_message = AsyncMock()
            tmdb = SimpleNamespace(is_configured=False)

            for val in ("", "0"):
                ok = await publish_new_upload_to_update_channel(
                    bot,
                    settings=_make_settings(update_channel_id=val),
                    repos=_make_repos(),
                    tmdb=tmdb,
                    file_doc=_make_doc(),
                )
                self.assertFalse(ok)
            bot.send_photo.assert_not_awaited()
            bot.send_message.assert_not_awaited()

        asyncio.run(_run())

    def test_get_movie_button_tmdb_poster_and_text_fallback(self) -> None:
        async def _run() -> None:
            repos = _make_repos()
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot.send_photo = AsyncMock(return_value=MagicMock(message_id=77))
            bot.send_message = AsyncMock(return_value=MagicMock(message_id=78))
            tmdb = SimpleNamespace(
                is_configured=True,
                get_movie_details=AsyncMock(return_value={}),
                find_best_match=AsyncMock(
                    return_value={
                        "poster_path": "/kalki.jpg",
                        "vote_average": 8.4,
                        "genres": [{"name": "Sci-Fi"}],
                    }
                ),
            )
            ok = await publish_new_upload_to_update_channel(
                bot,
                settings=_make_settings(),
                repos=repos,
                tmdb=tmdb,
                file_doc=_make_doc(),
            )
            self.assertTrue(ok)
            self.assertEqual(bot.send_photo.call_args.kwargs["chat_id"], -1001234567890)
            self.assertIn("/kalki.jpg", bot.send_photo.call_args.kwargs["photo"])
            caption = bot.send_photo.call_args.kwargs["caption"]
            self.assertIn("8.4/10", caption)
            self.assertIn("Hindi, Telugu", caption)
            self.assertIn("1080p", caption)
            self.assertLessEqual(len(caption), 1024)
            kb = bot.send_photo.call_args.kwargs["reply_markup"]
            action_btn = kb.inline_keyboard[-1][0]
            self.assertEqual(action_btn.text, "🎬 Get File")
            self.assertEqual(
                action_btn.url,
                "https://t.me/tonny2_bot?start=file_abcdef0123456789abcdef0123456789",
            )

            # When all photo candidates fail with BadRequest, falls back to clean text message
            bot.send_photo = AsyncMock(side_effect=TelegramBadRequest("photo invalid"))
            ok_txt = await publish_new_upload_to_update_channel(
                bot,
                settings=_make_settings(),
                repos=_make_repos(),
                tmdb=SimpleNamespace(is_configured=False),
                file_doc=_make_doc(),
            )
            self.assertTrue(ok_txt)
            bot.send_message.assert_awaited_once()
            self.assertEqual(bot.send_message.call_args.kwargs["chat_id"], -1001234567890)

        asyncio.run(_run())

    def test_retry_after_and_forbidden_never_crash(self) -> None:
        async def _run() -> None:
            exc_retry = TelegramRetryAfter("flood")
            exc_retry.retry_after = 0.01

            bot_retry = MagicMock()
            bot_retry.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot_retry.send_photo = AsyncMock(side_effect=[exc_retry, MagicMock(message_id=88)])
            ok_retry = await publish_new_upload_to_update_channel(
                bot_retry,
                settings=_make_settings(),
                repos=_make_repos(),
                tmdb=SimpleNamespace(is_configured=False),
                file_doc=_make_doc(),
            )
            self.assertTrue(ok_retry)
            self.assertEqual(bot_retry.send_photo.await_count, 2)

            # Bot not admin -> returns False silently without raising
            bot_forbidden = MagicMock()
            bot_forbidden.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot_forbidden.send_photo = AsyncMock(side_effect=TelegramForbiddenError("not admin"))
            bot_forbidden.send_message = AsyncMock(side_effect=TelegramForbiddenError("not admin"))
            ok_forb = await publish_new_upload_to_update_channel(
                bot_forbidden,
                settings=_make_settings(),
                repos=_make_repos(),
                tmdb=SimpleNamespace(is_configured=False),
                file_doc=_make_doc(),
            )
            self.assertFalse(ok_forb)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
