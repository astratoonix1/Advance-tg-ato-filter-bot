# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for grouped Update Channel auto-poster (1 post per movie+year, edit on new qualities, /start movie_)."""

from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from handlers.user.start import cmd_start
from services.update_channel import (
    TelegramBadRequest,
    build_movie_key,
    publish_new_upload_to_update_channel,
)


class _MemCache:
    def __init__(self) -> None:
        self._store: dict[str, dict] = {}

    async def get_json(self, key: str):
        return self._store.get(key)

    async def set_json(self, key: str, value: dict, ttl: int = 0) -> None:
        self._store[key] = dict(value)

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)


class _GroupedFakeRepos:
    def __init__(self) -> None:
        self.posts: dict[str, dict] = {}
        self.files: list[dict] = []

    async def get_setting(self, key: str, default=None):
        if key == "runtime_flags":
            return {"update_channel_autopost": True}
        return default if default is not None else {}

    async def get_update_post_by_movie_key(self, movie_key: str):
        return self.posts.get(movie_key.strip().lower())

    async def get_update_post_by_token(self, query_token: str):
        for p in self.posts.values():
            if p.get("query_token") == query_token:
                return p
        return None

    async def upsert_update_channel_post(self, **kwargs):
        doc = dict(kwargs)
        doc["channel_message_id"] = int(kwargs.get("message_id") or 0)
        self.posts[doc["movie_key"]] = doc
        return doc

    async def search_files(self, *, tokens, quality=None, language=None, year=None, limit=60):
        return list(self.files)

    async def list_all_file_titles(self, limit: int = 2500):
        return []

    async def record_search(self, *args, **kwargs):
        return None


def _make_settings() -> SimpleNamespace:
    return SimpleNamespace(
        update_channel_id="-1001234567890",
        owner_id=100,
        owner_name="Owner",
        owner_username="owner_bot",
        movie_group="https://t.me/movie_grp",
        update_channel="https://t.me/update_ch",
        support_group="https://t.me/support_grp",
        results_per_page=8,
        search_cache_ttl_seconds=60,
        funny_dubed="",
        daily_free_limit=3,
        auto_delete_minutes=0,
    )


def _dummy_t(key: str, default: str = "", **kwargs):
    templates = {
        "search_results_header": "Results for {query}: {count} ({page}/{total_pages})",
        "search_filters_label": "Filters: {filters}",
        "search_group_tap_hint": "Tap a button.",
        "start_mv_fallback": "Type movie name.",
    }
    text = templates.get(key, default or key)
    try:
        return text.format(**kwargs)
    except Exception:
        return text


class TestGroupedAutoPoster(unittest.TestCase):
    def test_build_movie_key_format_and_length_cap(self) -> None:
        self.assertEqual(build_movie_key("1947 Earth", 1998), "1947_earth_1998")
        long_key = build_movie_key("Very Long Movie Title " * 8, 2026)
        self.assertLessEqual(len(long_key), 58)
        self.assertLessEqual(len(f"movie_{long_key}"), 64)
        self.assertTrue(long_key.endswith("_2026"))

    def test_two_qualities_create_one_post_then_edit_existing(self) -> None:
        async def _run() -> None:
            repos = _GroupedFakeRepos()
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot.send_photo = AsyncMock(return_value=MagicMock(message_id=501))
            bot.edit_message_caption = AsyncMock(return_value=MagicMock(message_id=501))
            bot.edit_message_text = AsyncMock()
            tmdb = SimpleNamespace(
                is_configured=True,
                get_movie_details=AsyncMock(return_value={}),
                find_best_match=AsyncMock(
                    return_value={"poster_path": "/earth.jpg", "vote_average": 7.7, "genres": [{"name": "Drama"}]}
                ),
            )
            doc_480 = {
                "fingerprint": "fp480",
                "title": "1947 Earth",
                "normalized_title": "1947 earth",
                "year": 1998,
                "quality": "480p",
                "languages": ["hindi"],
                "file_size": 400 * 1024 * 1024,
            }
            doc_720 = {
                "fingerprint": "fp720",
                "title": "1947 Earth",
                "normalized_title": "1947 earth",
                "year": 1998,
                "quality": "720p",
                "languages": ["hindi", "english"],
                "file_size": 900 * 1024 * 1024,
            }

            ok1 = await publish_new_upload_to_update_channel(
                bot, settings=_make_settings(), repos=repos, tmdb=tmdb, file_doc=doc_480
            )
            self.assertTrue(ok1)
            self.assertEqual(bot.send_photo.await_count, 1)
            self.assertEqual(bot.edit_message_caption.await_count, 0)
            btn1 = bot.send_photo.call_args.kwargs["reply_markup"].inline_keyboard[-1][0]
            self.assertEqual(btn1.text, "🎬 Get File")
            self.assertEqual(btn1.url, "https://t.me/tonny2_bot?start=movie_1947_earth_1998")

            # Second quality MUST edit existing post (no duplicate send_photo)
            ok2 = await publish_new_upload_to_update_channel(
                bot, settings=_make_settings(), repos=repos, tmdb=tmdb, file_doc=doc_720
            )
            self.assertTrue(ok2)
            self.assertEqual(bot.send_photo.await_count, 1)
            self.assertEqual(bot.edit_message_caption.await_count, 1)
            edited_caption = bot.edit_message_caption.call_args.kwargs["caption"]
            self.assertIn("480p | 720p", edited_caption)
            self.assertIn("Hindi, English", edited_caption)
            self.assertIn("7.7/10", edited_caption)
            self.assertLessEqual(len(edited_caption), 1024)
            self.assertEqual(bot.edit_message_caption.call_args.kwargs["message_id"], 501)

            # Exact same quality + language again -> skipped cleanly (no spam edit)
            ok_dup = await publish_new_upload_to_update_channel(
                bot, settings=_make_settings(), repos=repos, tmdb=tmdb, file_doc=doc_720
            )
            self.assertFalse(ok_dup)
            self.assertEqual(bot.edit_message_caption.await_count, 1)

        asyncio.run(_run())

    def test_deleted_post_falls_back_to_fresh_post(self) -> None:
        async def _run() -> None:
            repos = _GroupedFakeRepos()
            repos.posts["1947_earth_1998"] = {
                "movie_key": "1947_earth_1998",
                "channel_id": -1001234567890,
                "message_id": 999,
                "channel_message_id": 999,
                "title": "1947 Earth",
                "normalized_title": "1947 earth",
                "query": "1947 Earth",
                "query_token": "tok123",
                "available_qualities": ["480p"],
                "available_languages": ["Hindi"],
                "is_photo": True,
                "rating": 7.7,
                "genres": ["Drama"],
            }
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot.edit_message_caption = AsyncMock(side_effect=TelegramBadRequest("Bad Request: message to edit not found"))
            bot.edit_message_text = AsyncMock(side_effect=TelegramBadRequest("Bad Request: message to edit not found"))
            bot.send_photo = AsyncMock(return_value=MagicMock(message_id=1001))

            ok = await publish_new_upload_to_update_channel(
                bot,
                settings=_make_settings(),
                repos=repos,
                tmdb=SimpleNamespace(is_configured=False),
                file_doc={
                    "title": "1947 Earth",
                    "normalized_title": "1947 earth",
                    "year": 1998,
                    "quality": "1080p",
                    "languages": ["hindi"],
                },
            )
            self.assertTrue(ok)
            self.assertEqual(bot.send_photo.await_count, 1)
            self.assertEqual(repos.posts["1947_earth_1998"]["message_id"], 1001)
            self.assertEqual(repos.posts["1947_earth_1998"]["available_qualities"], ["480p", "1080p"])

        asyncio.run(_run())

    def test_text_post_edits_via_edit_message_text(self) -> None:
        async def _run() -> None:
            repos = _GroupedFakeRepos()
            repos.posts["dune_2021"] = {
                "movie_key": "dune_2021",
                "channel_id": -1001234567890,
                "message_id": 444,
                "title": "Dune",
                "normalized_title": "dune",
                "query": "Dune",
                "query_token": "dtok",
                "available_qualities": ["720p"],
                "available_languages": ["English"],
                "is_photo": False,
                "rating": 8.0,
                "genres": ["Sci-Fi"],
            }
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=MagicMock(username="tonny2_bot"))
            bot.edit_message_text = AsyncMock(return_value=MagicMock(message_id=444))
            bot.edit_message_caption = AsyncMock()
            ok = await publish_new_upload_to_update_channel(
                bot,
                settings=_make_settings(),
                repos=repos,
                tmdb=SimpleNamespace(is_configured=False),
                file_doc={
                    "title": "Dune",
                    "normalized_title": "dune",
                    "year": 2021,
                    "quality": "1080p",
                    "languages": ["hindi"],
                },
            )
            self.assertTrue(ok)
            bot.edit_message_text.assert_awaited_once()
            self.assertIn("720p | 1080p", bot.edit_message_text.call_args.kwargs["text"])

        asyncio.run(_run())

    def test_start_movie_deeplink_opens_full_list_without_charging_credit(self) -> None:
        async def _run() -> None:
            repos = _GroupedFakeRepos()
            repos.posts["1947_earth_1998"] = {
                "movie_key": "1947_earth_1998",
                "title": "1947 Earth",
                "query": "1947 Earth",
                "query_token": "earth1998",
                "year": 1998,
            }
            repos.files = [
                {
                    "fingerprint": "fp480",
                    "title": "1947 Earth",
                    "normalized_title": "1947 earth",
                    "file_name": "1947.Earth.1998.480p.mkv",
                    "quality": "480p",
                    "year": 1998,
                    "languages": ["hindi"],
                    "file_size": 400 * 1024 * 1024,
                },
                {
                    "fingerprint": "fp720",
                    "title": "1947 Earth",
                    "normalized_title": "1947 earth",
                    "file_name": "1947.Earth.1998.720p.mkv",
                    "quality": "720p",
                    "year": 1998,
                    "languages": ["hindi"],
                    "file_size": 900 * 1024 * 1024,
                },
            ]
            premium = SimpleNamespace(
                consume_request=AsyncMock(return_value=(True, {"daily_limit": 3})),
                get_user_tier_info=AsyncMock(return_value={"is_premium": False}),
            )
            cache = _MemCache()
            msg = SimpleNamespace(
                text="/start movie_1947_earth_1998",
                from_user=SimpleNamespace(id=12345, first_name="User"),
                answer=AsyncMock(),
            )
            with patch("handlers.user.start.render_screen", new_callable=AsyncMock) as mock_render:
                await cmd_start(
                    message=msg,
                    bot=MagicMock(),
                    settings=_make_settings(),
                    repos=repos,
                    db_manager=MagicMock(),
                    cache=cache,
                    premium=premium,
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                )
                # Opening the list must NOT consume a credit yet
                premium.consume_request.assert_not_awaited()
                mock_render.assert_awaited_once()
                rendered_text = mock_render.call_args.kwargs["text"]
                rendered_kb = mock_render.call_args.kwargs["reply_markup"]
                self.assertIn("Results for 1947 Earth: 2", rendered_text)
                btn_texts = [b.text for r in rendered_kb.inline_keyboard for b in r]
                self.assertTrue(any("480p" in t for t in btn_texts))
                self.assertTrue(any("720p" in t for t in btn_texts))
                self.assertIn("🌐 Language", btn_texts)
                self.assertIn("📅 1998", btn_texts)

            # Confirm ForceSubMiddleware does NOT bypass /start movie_
            fsub_src = (Path(__file__).resolve().parent.parent / "middlewares" / "force_sub.py").read_text(encoding="utf-8")
            self.assertNotIn('"movie_"', fsub_src)
            self.assertNotIn('"/start"', fsub_src)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
