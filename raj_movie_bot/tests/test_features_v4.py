# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for Request Admin, Gemini friendly messages, render_screen, TMDB banner toggle, and Update Channel auto-post."""

from __future__ import annotations

import asyncio
import pathlib
import sys
import types
import unittest
from unittest.mock import AsyncMock, MagicMock

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _install_aiogram_stubs() -> None:
    """Install lightweight stdlib stubs so modules importing aiogram load cleanly without pip deps."""
    if "aiogram" in sys.modules:
        return

    aiogram = types.ModuleType("aiogram")
    aiogram.Bot = object
    aiogram.F = MagicMock()

    class _FakeRouter:
        def __init__(self, name: str = "") -> None:
            self.name = name

        def message(self, *args, **kwargs):
            return lambda fn: fn

        def callback_query(self, *args, **kwargs):
            return lambda fn: fn

        def channel_post(self, *args, **kwargs):
            return lambda fn: fn

    aiogram.Router = _FakeRouter

    exceptions = types.ModuleType("aiogram.exceptions")

    class _TelegramAPIError(Exception):
        pass

    class _TelegramBadRequest(_TelegramAPIError):
        pass

    exceptions.TelegramAPIError = _TelegramAPIError
    exceptions.TelegramBadRequest = _TelegramBadRequest

    filters = types.ModuleType("aiogram.filters")
    filters.Command = lambda *a, **kw: None

    types_mod = types.ModuleType("aiogram.types")

    class _Dummy:
        def __init__(self, **kwargs) -> None:
            for k, v in kwargs.items():
                setattr(self, k, v)

    class _InlineKeyboardButton(_Dummy):
        pass

    class _InlineKeyboardMarkup(_Dummy):
        pass

    class _InputMediaPhoto(_Dummy):
        pass

    class _LinkPreviewOptions(_Dummy):
        pass

    class _FSInputFile(_Dummy):
        def __init__(self, path: str, filename: str | None = None) -> None:
            self.path = path
            self.filename = filename

    class _CallbackQuery(_Dummy):
        pass

    class _Message(_Dummy):
        pass

    types_mod.InlineKeyboardButton = _InlineKeyboardButton
    types_mod.InlineKeyboardMarkup = _InlineKeyboardMarkup
    types_mod.InputMediaPhoto = _InputMediaPhoto
    types_mod.LinkPreviewOptions = _LinkPreviewOptions
    types_mod.FSInputFile = _FSInputFile
    types_mod.CallbackQuery = _CallbackQuery
    types_mod.Message = _Message

    sys.modules["aiogram"] = aiogram
    sys.modules["aiogram.exceptions"] = exceptions
    sys.modules["aiogram.filters"] = filters
    sys.modules["aiogram.types"] = types_mod

    if "motor" not in sys.modules:
        motor_mod = types.ModuleType("motor")
        motor_asyncio = types.ModuleType("motor.motor_asyncio")
        motor_asyncio.AsyncIOMotorDatabase = object
        motor_asyncio.AsyncIOMotorClient = object
        motor_mod.motor_asyncio = motor_asyncio
        sys.modules["motor"] = motor_mod
        sys.modules["motor.motor_asyncio"] = motor_asyncio

    if "pymongo" not in sys.modules:
        pymongo_mod = types.ModuleType("pymongo")
        pymongo_mod.DESCENDING = -1
        pymongo_mod.ASCENDING = 1
        pymongo_mod.ReturnDocument = types.SimpleNamespace(AFTER="after", BEFORE="before")
        pymongo_errors = types.ModuleType("pymongo.errors")
        pymongo_errors.DuplicateKeyError = type("DuplicateKeyError", (Exception,), {})
        pymongo_errors.PyMongoError = type("PyMongoError", (Exception,), {})
        sys.modules["pymongo"] = pymongo_mod
        sys.modules["pymongo.errors"] = pymongo_errors

    if "httpx" not in sys.modules:
        httpx_mod = types.ModuleType("httpx")
        httpx_mod.AsyncClient = object
        httpx_mod.Timeout = lambda *a, **kw: None
        httpx_mod.HTTPStatusError = type("HTTPStatusError", (Exception,), {})
        httpx_mod.RequestError = type("RequestError", (Exception,), {})
        sys.modules["httpx"] = httpx_mod


_install_aiogram_stubs()

from aiogram.exceptions import TelegramBadRequest  # noqa: E402
from aiogram.types import CallbackQuery, Message  # noqa: E402

from services.ai_messages import GeminiMessageService, sanitize_ai_text  # noqa: E402
from services.movie_requests import (  # noqa: E402
    format_movie_not_found_text,
    normalize_request_query,
    submit_movie_request,
)
from services.update_channel import (  # noqa: E402
    build_update_channel_keyboard,
    build_update_post_token,
    format_update_channel_caption,
    publish_new_upload_to_update_channel,
)
from utils.ui import render_screen  # noqa: E402


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict | None = None) -> None:
        self.status_code = status_code
        self._payload = payload or {}

    def json(self) -> dict:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class _FakeHttpClient:
    def __init__(self, response=None, error: Exception | None = None) -> None:
        self._response = response
        self._error = error
        self.calls: list[dict] = []

    async def post(self, url: str, headers: dict, json: dict):
        self.calls.append({"url": url, "headers": headers, "json": json})
        if self._error is not None:
            raise self._error
        return self._response


class _FakeRepos:
    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.activities: list[tuple] = []
        self.update_posts: dict[str, dict] = {}
        self.settings_map: dict[str, dict] = {
            "runtime_flags": {"update_channel_autopost": True, "tmdb_banner_enabled": True},
            "bot_profile": {},
        }

    async def get_setting(self, key: str, default=None):
        return self.settings_map.get(key, default)

    async def find_recent_movie_request(self, *, user_id: int, normalized_query: str, within_hours: int = 24):
        del within_hours
        for r in self.requests:
            if r["user_id"] == user_id and r["normalized_query"] == normalized_query:
                return r
        return None

    async def create_movie_request(
        self,
        *,
        user_id: int,
        full_name: str,
        username: str,
        query: str,
        normalized_query: str,
        tmdb_id: int | None = None,
    ):
        doc = {
            "request_id": f"mr_{len(self.requests) + 1}",
            "user_id": user_id,
            "full_name": full_name,
            "username": username,
            "query": query,
            "normalized_query": normalized_query,
            "tmdb_id": tmdb_id,
            "status": "pending",
        }
        self.requests.append(doc)
        return doc

    async def log_activity(self, event: str, detail: str, *, actor_id: int = 0, metadata: dict | None = None):
        self.activities.append((event, detail, actor_id, metadata or {}))

    async def has_recent_update_post(self, normalized_title: str, *, within_hours: int = 24) -> bool:
        return any(p["normalized_title"] == normalized_title for p in self.update_posts.values())

    async def record_update_post(
        self,
        *,
        normalized_title: str,
        query_token: str,
        title: str,
        query: str,
        channel_message_id: int = 0,
    ):
        doc = {
            "normalized_title": normalized_title,
            "query_token": query_token,
            "title": title,
            "query": query,
            "channel_message_id": channel_message_id,
        }
        self.update_posts[query_token] = doc
        return doc


class _FakeSettings:
    def __init__(self, *, log_channel_id: int = -100111, owner_id: int = 999, update_channel_id: str = "-100222"):
        self.log_channel_id = log_channel_id
        self.owner_id = owner_id
        self.update_channel_id = update_channel_id
        self.movie_group = "https://t.me/sample_movie_group"
        self.update_channel = "https://t.me/sample_update_channel"
        self.support_group = ""
        self.owner_name = "Operator"
        self.owner_username = "operator_bot"


class TestFeaturesV4(unittest.TestCase):
    def test_movie_not_found_text_and_request_callback_length(self) -> None:
        text = format_movie_not_found_text("Pushpa 2 <script>")
        self.assertIn("Sorry, I couldn't find", text)
        self.assertIn("Pushpa 2 &lt;script&gt;", text)
        self.assertIn("submit a request below", text)

        from keyboards.user_kb import request_admin_keyboard

        kb = request_admin_keyboard("a1b2c3d4e5", suggestion="Pushpa The Rule")
        req_btn = kb.inline_keyboard[0][0]
        self.assertEqual(req_btn.text, "📩 Request Admin")
        self.assertLessEqual(len(req_btn.callback_data.encode("utf-8")), 64)
        self.assertEqual(req_btn.style, "success")

    def test_submit_movie_request_persists_alerts_and_deduplicates(self) -> None:
        async def _run():
            repos = _FakeRepos()
            bot = MagicMock()
            bot.send_message = AsyncMock(return_value=MagicMock(message_id=10))
            settings = _FakeSettings(log_channel_id=-100999999, owner_id=42)

            first = await submit_movie_request(
                bot=bot,
                settings=settings,
                repos=repos,
                log_channel=None,
                user_id=7,
                full_name="Aarav",
                username="aarav_k",
                query="Kalki 2898 AD",
            )
            self.assertEqual(first["status"], "submitted")
            self.assertTrue(first["notified"])
            self.assertEqual(len(repos.requests), 1)
            self.assertEqual(bot.send_message.call_args.kwargs["chat_id"], -100999999)

            second = await submit_movie_request(
                bot=bot,
                settings=settings,
                repos=repos,
                log_channel=None,
                user_id=7,
                full_name="Aarav",
                username="aarav_k",
                query="kalki 2898 ad!",
            )
            self.assertEqual(second["status"], "duplicate")
            self.assertEqual(len(repos.requests), 1)

        asyncio.run(_run())

    def test_submit_movie_request_handles_missing_log_channel_silently(self) -> None:
        async def _run():
            repos = _FakeRepos()
            bot = MagicMock()
            bot.send_message = AsyncMock(side_effect=RuntimeError("forbidden"))
            settings = _FakeSettings(log_channel_id=0, owner_id=42)

            res = await submit_movie_request(
                bot=bot,
                settings=settings,
                repos=repos,
                log_channel=None,
                user_id=9,
                full_name="Maya",
                username="",
                query="Dune Part Three",
            )
            self.assertEqual(res["status"], "submitted")
            self.assertFalse(res["notified"])
            self.assertEqual(len(repos.requests), 1)

        asyncio.run(_run())

    def test_ai_messages_sanitization_and_silent_fallbacks(self) -> None:
        self.assertEqual(
            sanitize_ai_text("Hey, Gemini couldn't find Inception right now.", required_substring="Inception"),
            "",
        )
        self.assertEqual(
            sanitize_ai_text("Sorry, we don't have Inception yet — tap below to request it!", required_substring="Inception"),
            "Sorry, we don't have Inception yet — tap below to request it!",
        )
        self.assertEqual(
            sanitize_ai_text("Wrong title entirely here, tap below!", required_substring="Inception"),
            "",
        )

        async def _run():
            default = "Sorry, I couldn't find Interstellar right now."
            # Missing key -> default without HTTP call
            no_key = GeminiMessageService(api_key="", http_client=_FakeHttpClient())
            self.assertEqual(await no_key.get_friendly_message("movie_not_found", default, query="Interstellar"), default)

            # Valid 200 response -> sanitized rephrasing
            ok_client = _FakeHttpClient(
                response=_FakeResponse(
                    200,
                    {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {
                                            "text": "Oops, Interstellar isn't uploaded yet! Tap below to ask our admin."
                                        }
                                    ]
                                }
                            }
                        ]
                    },
                )
            )
            ok_svc = GeminiMessageService(api_key="test-key", http_client=ok_client)
            got = await ok_svc.get_friendly_message("movie_not_found", default, query="Interstellar")
            self.assertIn("Interstellar", got)
            self.assertEqual(ok_client.calls[0]["headers"]["x-goog-api-key"], "test-key")

            # HTTP 429 -> silent fallback
            rl_svc = GeminiMessageService(
                api_key="test-key",
                http_client=_FakeHttpClient(response=_FakeResponse(429, {})),
            )
            self.assertEqual(await rl_svc.get_friendly_message("movie_not_found", default, query="Interstellar"), default)

            # Timeout exception -> silent fallback
            to_svc = GeminiMessageService(
                api_key="test-key",
                http_client=_FakeHttpClient(error=TimeoutError("timed out")),
            )
            self.assertEqual(await to_svc.get_friendly_message("movie_not_found", default, query="Interstellar"), default)

        asyncio.run(_run())

    def test_render_screen_transitions(self) -> None:
        async def _run():
            # 1. Text -> Text uses edit_text
            txt_msg = MagicMock()
            txt_msg.photo = None
            txt_msg.video = None
            txt_msg.document = None
            txt_msg.animation = None
            txt_msg.audio = None
            txt_msg.edit_text = AsyncMock(return_value="edited_text")
            txt_msg.answer = AsyncMock()
            txt_msg.delete = AsyncMock()
            cb_txt = CallbackQuery(message=txt_msg)
            await render_screen(cb_txt, text="Hello", reply_markup=None)
            txt_msg.edit_text.assert_awaited_once()
            txt_msg.delete.assert_not_awaited()

            # 2. Photo -> Photo uses edit_media
            ph_msg = MagicMock()
            ph_msg.photo = [object()]
            ph_msg.video = None
            ph_msg.document = None
            ph_msg.animation = None
            ph_msg.audio = None
            ph_msg.edit_media = AsyncMock(return_value="edited_media")
            ph_msg.answer_photo = AsyncMock()
            ph_msg.delete = AsyncMock()
            cb_ph = CallbackQuery(message=ph_msg)
            await render_screen(cb_ph, text="Caption", reply_markup=None, photo="https://example.com/p.jpg")
            ph_msg.edit_media.assert_awaited_once()
            ph_msg.delete.assert_not_awaited()

            # 3. Photo -> short Text uses edit_caption
            ph_msg.edit_caption = AsyncMock(return_value="edited_caption")
            await render_screen(cb_ph, text="Short text", reply_markup=None, photo=None)
            ph_msg.edit_caption.assert_awaited_once()

            # 4. Text -> Photo sends replacement first then deletes old
            order: list[str] = []
            tp_msg = MagicMock()
            tp_msg.photo = None
            tp_msg.video = None
            tp_msg.document = None
            tp_msg.animation = None
            tp_msg.audio = None

            async def _send_photo(**kw):
                order.append("send")
                return "sent"

            async def _del():
                order.append("delete")

            tp_msg.answer_photo = _send_photo
            tp_msg.delete = _del
            await render_screen(CallbackQuery(message=tp_msg), text="Photo card", reply_markup=None, photo="file.jpg")
            self.assertEqual(order, ["send", "delete"])

            # 5. Photo -> Long Text (>1024) sends replacement then deletes old
            order.clear()
            lt_msg = MagicMock()
            lt_msg.photo = [object()]
            lt_msg.video = None
            lt_msg.document = None
            lt_msg.animation = None
            lt_msg.audio = None

            async def _send_text(*a, **kw):
                order.append("send_text")
                return "sent"

            lt_msg.answer = _send_text
            lt_msg.delete = _del
            await render_screen(CallbackQuery(message=lt_msg), text="x" * 1200, reply_markup=None, photo=None)
            self.assertEqual(order, ["send_text", "delete"])

            # 6. Delivered video/document preserved when preserve_media=True
            vid_msg = MagicMock()
            vid_msg.photo = None
            vid_msg.video = object()
            vid_msg.document = None
            vid_msg.animation = None
            vid_msg.audio = None
            vid_msg.answer = AsyncMock(return_value="info_card")
            vid_msg.edit_text = AsyncMock()
            vid_msg.delete = AsyncMock()
            await render_screen(CallbackQuery(message=vid_msg), text="Info card", reply_markup=None, preserve_media=True)
            vid_msg.answer.assert_awaited_once()
            vid_msg.edit_text.assert_not_awaited()
            vid_msg.delete.assert_not_awaited()

            # 7. 'message is not modified' ignored cleanly
            nm_msg = MagicMock()
            nm_msg.photo = None
            nm_msg.video = None
            nm_msg.document = None
            nm_msg.animation = None
            nm_msg.audio = None
            nm_msg.edit_text = AsyncMock(side_effect=TelegramBadRequest("Bad Request: message is not modified"))
            res = await render_screen(CallbackQuery(message=nm_msg), text="Same", reply_markup=None)
            self.assertIs(res, nm_msg)

        asyncio.run(_run())

    def test_update_channel_autopost_keyboard_dedup_and_fallback(self) -> None:
        token = build_update_post_token("inception", 2010)
        kb = build_update_channel_keyboard(
            movie_group_url="https://t.me/sample_movie_group",
            bot_username="my_movie_bot",
            query_token=token,
        )
        self.assertEqual(kb.inline_keyboard[0][0].text, "🎬 Join Group")
        self.assertEqual(kb.inline_keyboard[1][0].text, "🔍 Search Here")
        self.assertIn(f"start=mv_{token}", kb.inline_keyboard[1][0].url)

        caption = format_update_channel_caption(
            {"title": "Inception", "year": 2010, "quality": "1080p", "languages": ["hindi", "english"], "file_size": 1500 * 1024 * 1024},
            tmdb_details={"vote_average": 8.8, "genres": [{"name": "Sci-Fi"}, {"name": "Action"}]},
        )
        self.assertIn("𝗡𝗘𝗪 𝗥𝗘𝗟𝗘𝗔𝗦𝗘 𝗨𝗣𝗟𝗢𝗔𝗗𝗘𝗗", caption)
        self.assertIn("Inception", caption)
        self.assertIn("8.8/10", caption)
        self.assertLessEqual(len(caption), 1024)

        async def _run():
            repos = _FakeRepos()
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=MagicMock(username="my_movie_bot"))
            bot.send_photo = AsyncMock(return_value=MagicMock(message_id=55))
            bot.send_message = AsyncMock(return_value=MagicMock(message_id=56))
            tmdb = MagicMock()
            tmdb.is_configured = False
            settings = _FakeSettings(update_channel_id="-100888777")

            doc = {
                "title": "Inception",
                "normalized_title": "inception",
                "year": 2010,
                "quality": "1080p",
                "file_size": 1000 * 1024 * 1024,
            }
            posted = await publish_new_upload_to_update_channel(
                bot,
                settings=settings,
                repos=repos,
                tmdb=tmdb,
                file_doc=doc,
            )
            self.assertTrue(posted)
            self.assertEqual(len(repos.update_posts), 1)
            self.assertTrue(bot.send_photo.await_count >= 1)

            # Duplicate within 24h is skipped
            dup = await publish_new_upload_to_update_channel(
                bot,
                settings=settings,
                repos=repos,
                tmdb=tmdb,
                file_doc=doc,
            )
            self.assertFalse(dup)

        asyncio.run(_run())

    def test_wiring_checks_for_tmdb_toggle_and_bulk_skip(self) -> None:
        settings_py = (ROOT / "handlers" / "admin" / "settings.py").read_text(encoding="utf-8")
        self.assertIn('"tmdb_banner_enabled": True', settings_py)
        self.assertIn('"update_channel_autopost": True', settings_py)
        self.assertIn('F.data.startswith("reqst:")', settings_py)

        indexing_py = (ROOT / "handlers" / "admin" / "indexing.py").read_text(encoding="utf-8")
        auto_block = indexing_py.split("async def handle_authorized_channel_post", 1)[1].split("\n@router.", 1)[0]
        self.assertIn("publish_new_upload_to_update_channel(", auto_block)

        worker_py = (ROOT / "indexing" / "worker.py").read_text(encoding="utf-8")
        self.assertNotIn("publish_new_upload_to_update_channel", worker_py)

        discovery_py = (ROOT / "handlers" / "user" / "discovery.py").read_text(encoding="utf-8")
        self.assertIn("tmdb.search_movie(", discovery_py)
        self.assertNotIn("tmdb.search_movies(", discovery_py)

        start_py = (ROOT / "handlers" / "user" / "start.py").read_text(encoding="utf-8")
        self.assertIn('payload.startswith("mv_")', start_py)
        self.assertIn("get_update_post_by_token(", start_py)

        search_py = (ROOT / "handlers" / "user" / "search.py").read_text(encoding="utf-8")
        self.assertIn("tmdb_banner_enabled", search_py)
        self.assertIn("request_admin_keyboard(", search_py)
        self.assertIn("get_friendly_message(", search_py)

        bot_py = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn("dp.errors.register(", bot_py)
        self.assertIn("GeminiMessageService(", bot_py)

        # Ensure normalization works cleanly
        self.assertEqual(normalize_request_query("  Dune: Part Two!!  "), "dune part two")

    def test_popular_movie_request_admin_forwarding_and_blocked_dm(self) -> None:
        from aiogram.exceptions import TelegramForbiddenError
        from handlers.user.discovery import cb_request_movie
        from localization.manager import LocalizationManager

        async def _run() -> None:
            i18n = LocalizationManager("en")
            hi_t = lambda key, **kw: i18n.translate("hi", key, **kw)

            repos = _FakeRepos()
            # No log channel: must fall back to owner_id and all_admin_ids with Name, @username, User ID, Movie Name
            settings = _FakeSettings(log_channel_id=0, owner_id=999)
            settings.all_admin_ids = (999, 888)
            bot = MagicMock()
            bot.send_message = AsyncMock()
            cache = MagicMock()
            cache.get_json = AsyncMock(return_value={"title": "Avatar 3", "tmdb_id": 12345})
            log_channel = MagicMock(enabled=False, channel_id=0)

            user = MagicMock(id=555, first_name="Aarav", last_name="Sharma", username="aarav_s")
            msg = MagicMock()
            msg.photo = None
            msg.caption = None
            msg.animation = None
            msg.audio = None
            msg.answer = AsyncMock()
            msg.edit_text = AsyncMock()
            cb = MagicMock(data="reqmv:12345", from_user=user, message=msg)
            cb.answer = AsyncMock()

            await cb_request_movie(
                cb,
                bot=bot,
                settings=settings,
                repos=repos,
                cache=cache,
                log_channel=log_channel,
                t=hi_t,
            )

            self.assertEqual(len(repos.requests), 1)
            self.assertEqual(repos.requests[0]["query"], "Avatar 3")
            # Forwarded to both owner (999) and admin (888)
            self.assertEqual(bot.send_message.await_count, 2)
            sent_text = bot.send_message.call_args_list[0].kwargs["text"]
            self.assertIn("Avatar 3", sent_text)
            self.assertIn("Aarav Sharma", sent_text)
            self.assertIn("@aarav_s", sent_text)
            self.assertIn("555", sent_text)
            # Confirmation shown in user's selected language (Hindi)
            confirm_text = msg.answer.call_args.args[0] if msg.answer.await_count else msg.edit_text.call_args.args[0]
            self.assertIn("Avatar 3", confirm_text)
            self.assertIn("रिक्वेस्ट", confirm_text)

            # Duplicate request returns clean localized duplicate message without re-forwarding
            bot.send_message.reset_mock()
            cb.answer.reset_mock()
            await cb_request_movie(
                cb,
                bot=bot,
                settings=settings,
                repos=repos,
                cache=cache,
                log_channel=log_channel,
                t=hi_t,
            )
            self.assertEqual(bot.send_message.await_count, 0)
            dup_text = msg.answer.call_args.args[0] if msg.answer.await_count else msg.edit_text.call_args.args[0]
            self.assertIn("पहले ही", dup_text)

            # Blocked admin DMs must NOT crash or show generic error to user
            bot_blocked = MagicMock()
            bot_blocked.send_message = AsyncMock(side_effect=TelegramForbiddenError("bot was blocked by the user"))
            cache.get_json = AsyncMock(return_value={"title": "Dune 3", "tmdb_id": 54321})
            cb2 = MagicMock(data="reqmv:54321", from_user=user, message=msg)
            cb2.answer = AsyncMock()
            await cb_request_movie(
                cb2,
                bot=bot_blocked,
                settings=settings,
                repos=repos,
                cache=cache,
                log_channel=log_channel,
                t=hi_t,
            )
            self.assertEqual(len(repos.requests), 2)
            blocked_confirm = cb2.answer.call_args.args[0]
            self.assertNotIn("Something went wrong", blocked_confirm)

            # Database failure inside submit_movie_request returns localized req_error_text instead of crashing
            repos_fail = _FakeRepos()
            repos_fail.create_movie_request = AsyncMock(side_effect=RuntimeError("db down"))
            cache.get_json = AsyncMock(return_value={"title": "Matrix 5", "tmdb_id": 777})
            cb3 = MagicMock(data="reqmv:777", from_user=user, message=msg)
            cb3.answer = AsyncMock()
            msg.answer.reset_mock()
            msg.edit_text.reset_mock()
            await cb_request_movie(
                cb3,
                bot=bot_blocked,
                settings=settings,
                repos=repos_fail,
                cache=cache,
                log_channel=log_channel,
                t=hi_t,
            )
            err_text = msg.answer.call_args.args[0] if msg.answer.await_count else msg.edit_text.call_args.args[0]
            self.assertIn("Matrix 5", err_text)
            self.assertNotIn("Something went wrong", err_text)

        asyncio.run(_run())



if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
