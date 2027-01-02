# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for compact /start + More submenu, group search -> PM delivery, and strict IST 3/day quota."""

from __future__ import annotations

import asyncio
import datetime as dt
import os
import pathlib
import sys
import types
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _install_stubs() -> None:
    """Install lightweight stdlib stubs when pip runtime dependencies are absent."""
    if "aiogram" not in sys.modules:
        aiogram = types.ModuleType("aiogram")
        aiogram.Bot = object
        aiogram.F = MagicMock()
        sys.modules["aiogram"] = aiogram
    aiogram_mod = sys.modules["aiogram"]
    if not hasattr(aiogram_mod, "BaseMiddleware"):
        aiogram_mod.BaseMiddleware = object

    class _FakeHandlerRegistry:
        def __call__(self, *args, **kwargs):
            return lambda fn: fn

        def filter(self, *args, **kwargs) -> None:
            return None

        def outer_middleware(self, *args, **kwargs) -> None:
            return None

        def middleware(self, *args, **kwargs) -> None:
            return None

    class _FakeRouter:
        def __init__(self, name: str = "") -> None:
            self.name = name
            self.message = _FakeHandlerRegistry()
            self.callback_query = _FakeHandlerRegistry()
            self.channel_post = _FakeHandlerRegistry()
            self.edited_channel_post = _FakeHandlerRegistry()
            self.my_chat_member = _FakeHandlerRegistry()
            self.errors = _FakeHandlerRegistry()

        def include_router(self, router) -> None:
            del router

    existing_router = getattr(aiogram_mod, "Router", None)
    if existing_router is None:
        aiogram_mod.Router = _FakeRouter
    elif not hasattr(existing_router, "include_router"):
        aiogram_mod.Router = _FakeRouter

    exc_mod = sys.modules.get("aiogram.exceptions")
    if exc_mod is None:
        exc_mod = types.ModuleType("aiogram.exceptions")
        sys.modules["aiogram.exceptions"] = exc_mod
    if not hasattr(exc_mod, "TelegramAPIError"):
        exc_mod.TelegramAPIError = type("TelegramAPIError", (Exception,), {})
    base_exc = exc_mod.TelegramAPIError
    for exc_name in (
        "TelegramBadRequest",
        "TelegramForbiddenError",
        "TelegramRetryAfter",
        "TelegramNetworkError",
        "TelegramNotFound",
        "TelegramServerError",
        "TelegramMigrateToChat",
    ):
        if not hasattr(exc_mod, exc_name):
            setattr(exc_mod, exc_name, type(exc_name, (base_exc,), {}))

    if "aiogram.filters" not in sys.modules:
        filters = types.ModuleType("aiogram.filters")
        filters.Command = lambda *a, **kw: None
        filters.BaseFilter = type("BaseFilter", (), {})
        filters.CommandObject = type("CommandObject", (), {})
        filters.StateFilter = lambda *a, **kw: None
        sys.modules["aiogram.filters"] = filters
    else:
        flt = sys.modules["aiogram.filters"]
        if not hasattr(flt, "BaseFilter"):
            flt.BaseFilter = type("BaseFilter", (), {})
        if not hasattr(flt, "CommandObject"):
            flt.CommandObject = type("CommandObject", (), {})
        if not hasattr(flt, "StateFilter"):
            flt.StateFilter = lambda *a, **kw: None

    if "aiogram.fsm" not in sys.modules:
        fsm_mod = types.ModuleType("aiogram.fsm")
        fsm_ctx = types.ModuleType("aiogram.fsm.context")
        fsm_ctx.FSMContext = type("FSMContext", (), {})
        fsm_state = types.ModuleType("aiogram.fsm.state")
        fsm_state.State = type("State", (), {})
        fsm_state.StatesGroup = type("StatesGroup", (), {})
        sys.modules["aiogram.fsm"] = fsm_mod
        sys.modules["aiogram.fsm.context"] = fsm_ctx
        sys.modules["aiogram.fsm.state"] = fsm_state

    if "aiogram.enums" not in sys.modules:
        enums_mod = types.ModuleType("aiogram.enums")
        enums_mod.ParseMode = types.SimpleNamespace(HTML="HTML", MARKDOWN="Markdown")
        enums_mod.ChatAction = types.SimpleNamespace(TYPING="typing", UPLOAD_DOCUMENT="upload_document")
        enums_mod.ChatType = types.SimpleNamespace(PRIVATE="private", GROUP="group", SUPERGROUP="supergroup", CHANNEL="channel")
        sys.modules["aiogram.enums"] = enums_mod

    types_mod = sys.modules.get("aiogram.types")
    if types_mod is None:
        types_mod = types.ModuleType("aiogram.types")
        sys.modules["aiogram.types"] = types_mod

    class _Dummy:
        def __init__(self, **kwargs) -> None:
            for k, v in kwargs.items():
                setattr(self, k, v)

    for name in (
        "InlineKeyboardButton",
        "InlineKeyboardMarkup",
        "InputMediaPhoto",
        "LinkPreviewOptions",
        "FSInputFile",
        "BufferedInputFile",
        "CallbackQuery",
        "Message",
        "TelegramObject",
        "MessageOriginChannel",
        "ChatMemberUpdated",
        "BotCommand",
        "BotCommandScopeDefault",
        "BotCommandScopeChat",
        "BotCommandScopeAllPrivateChats",
        "BotCommandScopeAllGroupChats",
    ):
        if not hasattr(types_mod, name):
            setattr(types_mod, name, type(name, (_Dummy,), {}))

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
        pymongo_mod.IndexModel = lambda *a, **kw: ("index", a, kw)
        pymongo_errors = types.ModuleType("pymongo.errors")
        pymongo_errors.DuplicateKeyError = type("DuplicateKeyError", (Exception,), {})
        pymongo_errors.PyMongoError = type("PyMongoError", (Exception,), {})
        sys.modules["pymongo"] = pymongo_mod
        sys.modules["pymongo.errors"] = pymongo_errors
    elif not hasattr(sys.modules["pymongo"], "IndexModel"):
        sys.modules["pymongo"].IndexModel = lambda *a, **kw: ("index", a, kw)

    if "httpx" not in sys.modules:
        httpx_mod = types.ModuleType("httpx")
        httpx_mod.AsyncClient = object
        httpx_mod.Timeout = lambda *a, **kw: None
        httpx_mod.HTTPStatusError = type("HTTPStatusError", (Exception,), {})
        httpx_mod.RequestError = type("RequestError", (Exception,), {})
        sys.modules["httpx"] = httpx_mod

    if "bson" not in sys.modules:
        bson_mod = types.ModuleType("bson")
        bson_mod.json_util = types.SimpleNamespace(dumps=lambda *a, **kw: "{}", loads=lambda s, **kw: {})
        bson_mod.ObjectId = type("ObjectId", (str,), {})
        sys.modules["bson"] = bson_mod


_install_stubs()

from aiogram.exceptions import TelegramForbiddenError  # noqa: E402
from config import load_settings  # noqa: E402
from database.collections import Collections  # noqa: E402
from database.migrations import MIGRATIONS, run_migrations  # noqa: E402
from database.repositories import DatabaseRepositories  # noqa: E402
from handlers.user.search import (  # noqa: E402
    _strip_bot_mention,
    execute_search_screen,
    handle_file_delivery_callback,
    handle_plain_text_search,
)
from handlers.user.start import cmd_start  # noqa: E402
from keyboards.user_kb import main_menu_keyboard, more_menu_keyboard  # noqa: E402
from services.premium import PremiumService, format_quota_exceeded_text  # noqa: E402
from utils.time_utils import today_key  # noqa: E402


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---


class _FakeCache:
    def __init__(self) -> None:
        self._store: dict[str, object] = {}

    async def get_json(self, key: str):
        return self._store.get(key)

    async def set_json(self, key: str, value: object, ttl: int = 0) -> None:
        self._store[key] = value

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)


class _InMemoryCollection:
    """Minimal async Mongo-like collection supporting atomic $lt/$gt/$inc/$setOnInsert."""

    def __init__(self) -> None:
        self.docs: list[dict] = []
        self.indexes: list = []

    def _matches(self, doc: dict, filt: dict) -> bool:
        for key, cond in filt.items():
            val = doc.get(key)
            if isinstance(cond, dict):
                for op, target in cond.items():
                    if op == "$lt" and not (val is not None and val < target):
                        return False
                    if op == "$gte" and not (val is not None and val >= target):
                        return False
                    if op == "$gt" and not (val is not None and val > target):
                        return False
                    if op == "$exists" and (key in doc) != bool(target):
                        return False
            elif val != cond:
                return False
        return True

    def _apply(self, doc: dict, update: dict, *, is_insert: bool) -> None:
        if is_insert and "$setOnInsert" in update:
            for k, v in update["$setOnInsert"].items():
                doc.setdefault(k, v)
        if "$set" in update:
            for k, v in update["$set"].items():
                if "." in k:
                    top, sub = k.split(".", 1)
                    doc.setdefault(top, {})
                    if isinstance(doc[top], dict):
                        doc[top][sub] = v
                else:
                    doc[k] = v
        if "$inc" in update:
            for k, v in update["$inc"].items():
                doc[k] = int(doc.get(k, 0)) + int(v)

    async def find_one(self, filt: dict, projection: dict | None = None):
        del projection
        for doc in self.docs:
            if self._matches(doc, filt):
                return dict(doc)
        return None

    async def update_one(self, filt: dict, update: dict, upsert: bool = False):
        for doc in self.docs:
            if self._matches(doc, filt):
                self._apply(doc, update, is_insert=False)
                return types.SimpleNamespace(matched_count=1, modified_count=1)
        if upsert:
            new_doc = {k: v for k, v in filt.items() if not isinstance(v, dict)}
            self._apply(new_doc, update, is_insert=True)
            self.docs.append(new_doc)
            return types.SimpleNamespace(matched_count=0, modified_count=0)
        return types.SimpleNamespace(matched_count=0, modified_count=0)

    async def find_one_and_update(self, filt: dict, update: dict, upsert: bool = False, return_document=None):
        del return_document
        for doc in self.docs:
            if self._matches(doc, filt):
                self._apply(doc, update, is_insert=False)
                return dict(doc)
        if upsert:
            new_doc = {k: v for k, v in filt.items() if not isinstance(v, dict)}
            self._apply(new_doc, update, is_insert=True)
            self.docs.append(new_doc)
            return dict(new_doc)
        return None

    async def update_many(self, filt: dict, update: dict):
        matched = 0
        for doc in self.docs:
            if self._matches(doc, filt):
                self._apply(doc, update, is_insert=False)
                matched += 1
        return types.SimpleNamespace(matched_count=matched, modified_count=matched)

    async def create_indexes(self, indexes: list) -> None:
        self.indexes.extend(indexes)


class _InMemoryDB:
    def __init__(self) -> None:
        self._cols: dict[str, _InMemoryCollection] = {}

    def __getitem__(self, name: str) -> _InMemoryCollection:
        if name not in self._cols:
            self._cols[name] = _InMemoryCollection()
        return self._cols[name]


class _QuotaRepos(DatabaseRepositories):
    """Uses real atomic daily_usage repository methods over an in-memory DB."""

    def __init__(self, db: _InMemoryDB, *, files: list[dict] | None = None, premium_ids: set[int] | None = None) -> None:
        super().__init__(db)  # type: ignore[arg-type]
        self._files = list(files or [])
        self._premium_ids = set(premium_ids or set())
        self.searches: list[tuple[int, str, int]] = []

    async def get_setting(self, key: str, default=None):
        doc = await self.db[Collections.BOT_SETTINGS].find_one({"key": key})
        if not doc:
            return default
        return doc.get("value", default)

    async def get_premium(self, user_id: int):
        if int(user_id) in self._premium_ids:
            return {"user_id": int(user_id), "plan_id": "plan_30d", "daily_search_limit": 250}
        return None

    async def search_files(self, *, tokens, quality=None, language=None, year=None, limit=80):
        del tokens, quality, language, year, limit
        return list(self._files)

    async def list_all_file_titles(self, limit: int = 2500):
        del limit
        return [str(f.get("title", "")) for f in self._files]

    async def record_search(self, user_id: int, query: str, result_count: int) -> None:
        self.searches.append((int(user_id), query, int(result_count)))

    async def get_file_by_fingerprint(self, fingerprint: str):
        for f in self._files:
            if f.get("fingerprint") == fingerprint:
                return dict(f)
        return None

    async def increment_file_access(self, fingerprint: str) -> None:
        del fingerprint


def _fake_t(key: str, **kwargs) -> str:
    templates = {
        "search_prompt": "Send a movie name.",
        "search_results_header": "Results for {query} ({count}) p{page}/{total_pages}",
        "search_did_you_mean": "Did you mean {suggestion}?",
        "file_not_found": "File not found.",
        "btn_back": "Back",
        "btn_home": "Home",
        "maintenance_notice": "Maintenance",
    }
    tpl = templates.get(key, key)
    return tpl.format(**kwargs) if kwargs else tpl


def _make_settings(**overrides):
    env = {
        "BOT_TOKEN": "123456:TESTTOKEN",
        "OWNER_ID": "999",
        "ADMIN_IDS": "888",
        "MONGO_URI": "mongodb://localhost:27017",
        "AUTO_DELETE_MINUTES": "10",
    }
    env.update({k.upper(): str(v) for k, v in overrides.items()})
    with patch.dict(os.environ, env, clear=True):
        return load_settings(validate=True)


class TestFeaturesV5(unittest.TestCase):
    def test_compact_start_and_more_submenu_keyboards(self) -> None:
        user_kb = main_menu_keyboard(
            _fake_t,
            is_admin=False,
            movie_group="https://t.me/sample_movie_group",
            update_channel="https://t.me/sample_update_channel",
        )
        labels = [btn.text for row in user_kb.inline_keyboard for btn in row]
        callbacks = [btn.callback_data for row in user_kb.inline_keyboard for btn in row if getattr(btn, "callback_data", None)]

        self.assertEqual(
            labels,
            ["🎬 Movie Group", "📢 Update Channel", "💎 Premium Plans", "👤 My Profile", "➕ More"],
        )
        self.assertNotIn("🛡 Admin Panel", labels)
        self.assertIn("menu:more", callbacks)

        admin_kb = main_menu_keyboard(
            _fake_t,
            is_admin=True,
            movie_group="https://t.me/sample_movie_group",
            update_channel="https://t.me/sample_update_channel",
        )
        admin_labels = [btn.text for row in admin_kb.inline_keyboard for btn in row]
        self.assertEqual(admin_labels[-1], "🛡 Admin Panel")

        more_kb = more_menu_keyboard(_fake_t)
        more_labels = [btn.text for row in more_kb.inline_keyboard for btn in row]
        self.assertEqual(
            more_labels,
            [
                "🔍 Search Movies",
                "🔥 Top Searches",
                "📂 Available Movies",
                "ℹ️ Info",
                "🕒 Search History",
                "🔤 Font Style",
                "❓ Help",
                "⬅️ Back to Menu",
            ],
        )

    def test_free_limit_default_is_3_and_ist_date_rollover(self) -> None:
        settings = _make_settings()
        self.assertEqual(settings.free_daily_search_limit, 3)

        env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn('FREE_DAILY_SEARCH_LIMIT="3"', env_example)

        # 2026-12-29 18:29 UTC == 2026-12-29 23:59 IST
        before_midnight_ist = dt.datetime(2026, 12, 29, 18, 29, tzinfo=dt.timezone.utc)
        # 2026-12-29 18:30 UTC == 2026-12-30 00:00 IST
        at_midnight_ist = dt.datetime(2026, 12, 29, 18, 30, tzinfo=dt.timezone.utc)
        self.assertEqual(today_key(before_midnight_ist), "2026-12-29")
        self.assertEqual(today_key(at_midnight_ist), "2026-12-30")

    def test_migration_005_updates_legacy_limit_20_to_3(self) -> None:
        async def _run() -> None:
            db = _InMemoryDB()
            await db[Collections.BOT_SETTINGS].update_one(
                {"key": "schema_version"},
                {"$set": {"key": "schema_version", "value": {"version": 4, "last_migration": "requests_and_autopost"}}},
                upsert=True,
            )
            await db[Collections.BOT_SETTINGS].update_one(
                {"key": "runtime_flags"},
                {"$set": {"key": "runtime_flags", "value": {"free_daily_search_limit": 20}}},
                upsert=True,
            )
            self.assertEqual(MIGRATIONS[4][0], 5)
            self.assertEqual(MIGRATIONS[4][1], "daily_quota_ist_and_limit_3")
            self.assertEqual(MIGRATIONS[5][0], 6)
            self.assertEqual(MIGRATIONS[5][1], "update_plan_tiers_and_quotas")
            self.assertEqual(MIGRATIONS[-1][0], 7)
            self.assertEqual(MIGRATIONS[-1][1], "button_style_mode_default")

            await db[Collections.PREMIUM_USERS].update_one(
                {"user_id": 901},
                {"$set": {"user_id": 901, "plan_id": "plan_7d", "daily_search_limit": 250, "active": True}},
                upsert=True,
            )
            applied = await run_migrations(db, _make_settings(free_daily_search_limit=20))
            self.assertEqual(applied, 3)
            flags_doc = await db[Collections.BOT_SETTINGS].find_one({"key": "runtime_flags"})
            self.assertEqual(flags_doc["value"]["free_daily_search_limit"], 3)
            self.assertEqual(flags_doc["value"]["button_style_mode"], "colorful")
            self.assertGreaterEqual(len(db[Collections.DAILY_USAGE].indexes), 2)
            prem_doc = await db[Collections.PREMIUM_USERS].find_one({"user_id": 901})
            self.assertEqual(prem_doc["daily_search_limit"], 15)

        asyncio.run(_run())

    def test_group_search_strip_mention_ignore_bots_and_pm_only_delivery_with_deeplink_refund(self) -> None:
        self.assertEqual(_strip_bot_mention("Inception @MyMovieBot", "MyMovieBot"), "Inception")

        sample_file = {
            "fingerprint": "abcdef1234567890",
            "title": "Inception",
            "file_name": "Inception.2010.1080p.mkv",
            "quality": "1080p",
            "year": 2010,
            "file_id": "FILE_ID_1",
            "channel_id": -1001234,
            "message_id": 42,
            "media_type": "video",
            "languages": ["english"],
            "file_size": 1000,
        }

        async def _run() -> None:
            db = _InMemoryDB()
            repos = _QuotaRepos(db, files=[sample_file])
            cache = _FakeCache()
            settings = _make_settings()
            premium = PremiumService(repos, settings)

            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=types.SimpleNamespace(username="MyMovieBot"))
            bot.copy_message = AsyncMock(side_effect=TelegramForbiddenError("bot can't initiate conversation"))
            bot.send_video = AsyncMock(side_effect=TelegramForbiddenError("bot can't initiate conversation"))

            # Channel and bot messages are ignored
            ch_msg = MagicMock(chat=types.SimpleNamespace(type="channel", id=-100555), from_user=types.SimpleNamespace(id=1, is_bot=False), text="Inception")
            ch_msg.answer = AsyncMock()
            await handle_plain_text_search(ch_msg, bot, repos, cache, premium, settings, None, _fake_t)
            ch_msg.answer.assert_not_awaited()

            bot_msg = MagicMock(chat=types.SimpleNamespace(type="supergroup", id=-100555), from_user=types.SimpleNamespace(id=2, is_bot=True), text="Inception")
            bot_msg.answer = AsyncMock()
            await handle_plain_text_search(bot_msg, bot, repos, cache, premium, settings, None, _fake_t)
            bot_msg.answer.assert_not_awaited()

            # Group direct file click where user hasn't started bot in PM -> refunds quota + auto-jumps via callback.answer(url=...)
            cb_msg = MagicMock(chat=types.SimpleNamespace(type="supergroup", id=-100555), message_id=400)
            cb_msg.answer = AsyncMock()
            cb = MagicMock(from_user=types.SimpleNamespace(id=101), message=cb_msg)
            cb.answer = AsyncMock()
            bot.delete_message = AsyncMock()

            await handle_file_delivery_callback(
                cb,
                bot=bot,
                settings=settings,
                repos=repos,
                cache=cache,
                premium=premium,
                doc=sample_file,
                t=_fake_t,
                q_token="",
                is_admin=False,
            )
            # Refunded because PM forbidden
            self.assertEqual(await repos.get_daily_usage(101), 0)
            # Group never received the video/document; auto-jumped via callback.answer(url=...)
            cb_msg.answer.assert_not_awaited()
            dl_url = cb.answer.call_args.kwargs["url"]
            self.assertNotIn("show_alert", cb.answer.call_args.kwargs)
            self.assertTrue(dl_url.startswith("https://t.me/MyMovieBot?start=file_"))

            # Clean up any scheduled background sleep task spawned by this test
            from handlers.user.search import _CLEANUP_IN_PROGRESS, _bg_tasks

            for task in list(_bg_tasks):
                task.cancel()
            _bg_tasks.clear()
            _CLEANUP_IN_PROGRESS.clear()

            # Once user opens bot in PM, file sends strictly to user_id=101 and consumes 1 quota unit
            bot.copy_message = AsyncMock(return_value=types.SimpleNamespace(message_id=900))
            dl_token = dl_url.split("start=file_", 1)[1]
            pm_start = MagicMock(text=f"/start file_{dl_token}", from_user=types.SimpleNamespace(id=101))
            pm_start.answer = AsyncMock()
            await cmd_start(pm_start, bot, settings, repos, MagicMock(), cache, premium, None, _fake_t, is_admin=False)
            self.assertEqual(bot.copy_message.call_args.kwargs["chat_id"], 101)
            self.assertEqual(await repos.get_daily_usage(101), 1)

        asyncio.run(_run())

    def test_strict_3_request_quota_anti_double_charge_and_exemptions(self) -> None:
        sample_file = {
            "fingerprint": "112233445566",
            "title": "Interstellar",
            "file_name": "Interstellar.2014.1080p.mkv",
            "quality": "1080p",
            "year": 2014,
            "file_id": "FILE_ID_2",
            "channel_id": -1001234,
            "message_id": 99,
            "media_type": "video",
            "languages": ["english"],
            "file_size": 2000,
        }

        async def _run() -> None:
            db = _InMemoryDB()
            repos = _QuotaRepos(db, files=[sample_file], premium_ids={777})
            cache = _FakeCache()
            settings = _make_settings()
            premium = PremiumService(repos, settings)

            # Free user 501: requests 1, 2, 3 succeed
            text1, kb1, _ = await execute_search_screen(
                user_id=501,
                raw_query="Interstellar",
                repos=repos,
                cache=cache,
                premium=premium,
                settings=settings,
                t=_fake_t,
            )
            self.assertIn("Interstellar", text1)
            self.assertEqual(await repos.get_daily_usage(501), 1)

            # Clicking the file from that exact search session does NOT double-charge
            file_cb_data = kb1.inline_keyboard[0][0].callback_data
            q_token = file_cb_data.split(":", 2)[2]
            bot = MagicMock()
            bot.copy_message = AsyncMock(return_value=types.SimpleNamespace(message_id=701))
            cb_msg = MagicMock(chat=types.SimpleNamespace(type="private", id=501))
            cb_msg.answer = AsyncMock()
            cb = MagicMock(from_user=types.SimpleNamespace(id=501), message=cb_msg)
            cb.answer = AsyncMock()
            await handle_file_delivery_callback(
                cb,
                bot=bot,
                settings=settings,
                repos=repos,
                cache=cache,
                premium=premium,
                doc=sample_file,
                t=_fake_t,
                q_token=q_token,
                is_admin=False,
            )
            self.assertEqual(await repos.get_daily_usage(501), 1)
            cb.answer.assert_awaited_with("📩 File sent to your Private Chat!", show_alert=False)

            # Consume requests 2 and 3
            await execute_search_screen(user_id=501, raw_query="Interstellar", repos=repos, cache=cache, premium=premium, settings=settings, t=_fake_t)
            await execute_search_screen(user_id=501, raw_query="Interstellar", repos=repos, cache=cache, premium=premium, settings=settings, t=_fake_t)
            self.assertEqual(await repos.get_daily_usage(501), 3)

            # Request 4 MUST be blocked with exact quota-expired message + View Premium Plans button
            text4, kb4, _ = await execute_search_screen(
                user_id=501,
                raw_query="Interstellar",
                repos=repos,
                cache=cache,
                premium=premium,
                settings=settings,
                t=_fake_t,
            )
            self.assertEqual(text4, format_quota_exceeded_text(3))
            self.assertIn("Your free quota has expired.", text4)
            self.assertIn("3/3", text4)
            self.assertEqual(kb4.inline_keyboard[0][0].text, "💎 View Premium Plans")
            self.assertEqual(kb4.inline_keyboard[0][0].callback_data, "menu:premium")

            # Direct /start file_{fp} also blocked after 3/3
            pm_blocked = MagicMock(text="/start file_112233445566", from_user=types.SimpleNamespace(id=501))
            pm_blocked.answer = AsyncMock()
            await cmd_start(pm_blocked, bot, settings, repos, MagicMock(), cache, premium, None, _fake_t, is_admin=False)
            self.assertIn("Your free quota has expired.", pm_blocked.answer.call_args.args[0])

            # Bare /start remains allowed when quota exhausted
            pm_home = MagicMock(text="/start", from_user=types.SimpleNamespace(id=501))
            pm_home.answer_photo = AsyncMock()
            pm_home.answer = AsyncMock()
            await cmd_start(pm_home, bot, settings, repos, MagicMock(), cache, premium, None, _fake_t, is_admin=False)
            self.assertTrue(pm_home.answer_photo.await_count >= 1 or pm_home.answer.await_count >= 1)

            # Atomic concurrent guard check: 5 parallel calls from user 502 allow exactly 3
            results = await asyncio.gather(
                *[premium.consume_request(502) for _ in range(5)]
            )
            self.assertEqual(sum(1 for ok, _ in results if ok), 3)
            self.assertEqual(await repos.get_daily_usage(502), 3)

            # OWNER_ID (999), ADMIN_IDS (888), and active Premium (777) bypass the 3-request cap
            for uid in (999, 888, 777):
                for _ in range(5):
                    ok, _ = await premium.consume_request(uid)
                    self.assertTrue(ok, f"Exempt user {uid} should never be blocked at 3")

        asyncio.run(_run())

    def test_requests_4_5_6_telegram_premium_duplicate_key_and_fail_closed(self) -> None:
        from pymongo.errors import DuplicateKeyError

        sample_file = {
            "fingerprint": "998877665544",
            "title": "Dune",
            "file_name": "Dune.2021.1080p.mkv",
            "quality": "1080p",
            "year": 2021,
            "file_id": "FILE_ID_3",
            "channel_id": -1001234,
            "message_id": 77,
            "media_type": "video",
            "languages": ["english"],
            "file_size": 1500,
        }

        async def _run() -> None:
            db = _InMemoryDB()
            repos = _QuotaRepos(db, files=[sample_file])
            cache = _FakeCache()
            settings = _make_settings()
            premium = PremiumService(repos, settings)
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=types.SimpleNamespace(username="MyMovieBot"))
            bot.copy_message = AsyncMock(return_value=types.SimpleNamespace(message_id=808))

            from aiogram.types import Message as StubMessage

            # User 601 has Telegram built-in is_premium=True, NO bot MongoDB premium_until
            tg_prem_user = types.SimpleNamespace(id=601, is_bot=False, is_premium=True)
            for idx in range(3):
                msg = StubMessage(chat=types.SimpleNamespace(type="private", id=601), from_user=tg_prem_user, text="Dune")
                msg.answer = AsyncMock()
                await handle_plain_text_search(msg, bot, repos, cache, premium, settings, None, _fake_t)
                self.assertIn("Dune", msg.answer.call_args.args[0], f"Request #{idx+1} should succeed")
            self.assertEqual(await repos.get_daily_usage(601), 3)

            # Request #4 (PM text) blocked
            with self.assertLogs("services.premium", level="INFO") as log_ctx:
                msg4 = StubMessage(chat=types.SimpleNamespace(type="private", id=601), from_user=tg_prem_user, text="Dune")
                msg4.answer = AsyncMock()
                await handle_plain_text_search(msg4, bot, repos, cache, premium, settings, None, _fake_t)
            self.assertIn("Your free quota has expired.", msg4.answer.call_args.args[0])
            self.assertTrue(
                any(
                    "[QUOTA] user_id=601 is_owner_or_admin=False bot_premium=False used=3/3" in line
                    and "handler=pm_text_search decision=BLOCK" in line
                    for line in log_ctx.output
                ),
                f"Expected exact [QUOTA] BLOCK log, got: {log_ctx.output}",
            )

            # Request #5 (group text) blocked
            msg5 = StubMessage(chat=types.SimpleNamespace(type="supergroup", id=-100555), from_user=tg_prem_user, text="Dune @MyMovieBot")
            msg5.answer = AsyncMock()
            await handle_plain_text_search(msg5, bot, repos, cache, premium, settings, None, _fake_t)
            self.assertIn("Your free quota has expired.", msg5.answer.call_args.args[0])

            # Request #6 (direct file callback + /start file_ + /start mv_ + /start get_) all blocked, NO file sent
            bot.copy_message.reset_mock()
            cb_msg = MagicMock(chat=types.SimpleNamespace(type="supergroup", id=-100555))
            cb_msg.answer = AsyncMock()
            cb6 = MagicMock(from_user=tg_prem_user, message=cb_msg)
            cb6.answer = AsyncMock()
            await handle_file_delivery_callback(
                cb6,
                bot=bot,
                settings=settings,
                repos=repos,
                cache=cache,
                premium=premium,
                doc=sample_file,
                t=_fake_t,
                q_token="stale_or_new_token",
                is_admin=False,
            )
            bot.copy_message.assert_not_awaited()
            self.assertIn("Your free quota has expired.", cb_msg.answer.call_args.args[0])

            for payload in ("/start file_998877665544", "/start get_998877665544", "/start mv_abc123"):
                dl_msg = MagicMock(text=payload, from_user=tg_prem_user)
                dl_msg.answer = AsyncMock()
                await cmd_start(dl_msg, bot, settings, repos, MagicMock(), cache, premium, None, _fake_t, is_admin=False)
                bot.copy_message.assert_not_awaited()
                self.assertIn("Your free quota has expired.", dl_msg.answer.call_args.args[0])

            # Single-use qcnt: second different file click from same search session must consume quota
            _, kb_s, _ = await execute_search_screen(user_id=602, raw_query="Dune", repos=repos, cache=cache, premium=premium, settings=settings, t=_fake_t)
            qtok = kb_s.inline_keyboard[0][0].callback_data.split(":", 2)[2]
            cb_a = MagicMock(from_user=types.SimpleNamespace(id=602), message=MagicMock(chat=types.SimpleNamespace(type="private", id=602), answer=AsyncMock()), answer=AsyncMock())
            await handle_file_delivery_callback(cb_a, bot=bot, settings=settings, repos=repos, cache=cache, premium=premium, doc=sample_file, t=_fake_t, q_token=qtok)
            self.assertEqual(await repos.get_daily_usage(602), 1)
            # Re-clicking with the same qtok after first delivery MUST charge #2
            cb_b = MagicMock(from_user=types.SimpleNamespace(id=602), message=MagicMock(chat=types.SimpleNamespace(type="private", id=602), answer=AsyncMock()), answer=AsyncMock())
            await handle_file_delivery_callback(cb_b, bot=bot, settings=settings, repos=repos, cache=cache, premium=premium, doc=sample_file, t=_fake_t, q_token=qtok)
            self.assertEqual(await repos.get_daily_usage(602), 2)

            # DuplicateKeyError on find_one_and_update at limit MUST return (False, >= limit)
            dup_db = _InMemoryDB()
            await dup_db[Collections.DAILY_USAGE].update_one(
                {"user_id": 603, "date_key": today_key()},
                {"$set": {"count": 3}},
                upsert=True,
            )
            orig_fau = dup_db[Collections.DAILY_USAGE].find_one_and_update
            dup_db[Collections.DAILY_USAGE].find_one_and_update = AsyncMock(side_effect=DuplicateKeyError("dup key"))
            dup_repos = DatabaseRepositories(dup_db)  # type: ignore[arg-type]
            ok_dup, cnt_dup = await dup_repos.try_consume_daily_usage(603, 3, date_key=today_key())
            self.assertFalse(ok_dup)
            self.assertGreaterEqual(cnt_dup, 3)
            dup_db[Collections.DAILY_USAGE].find_one_and_update = orig_fau

            # Missing expires_at on premium_users doc MUST NOT grant permanent Premium
            corrupt_db = _InMemoryDB()
            await corrupt_db[Collections.PREMIUM_USERS].update_one(
                {"user_id": 604},
                {"$set": {"user_id": 604, "active": True, "expires_at": None}},
                upsert=True,
            )
            corrupt_repos = DatabaseRepositories(corrupt_db)  # type: ignore[arg-type]
            self.assertIsNone(await corrupt_repos.get_premium(604))

            # Fail-closed when DB raises unexpected exception
            broken_repos = MagicMock()
            broken_repos.get_setting = AsyncMock(side_effect=RuntimeError("db down"))
            broken_prem = PremiumService(broken_repos, settings)
            ok_err, info_err = await broken_prem.consume_request(605, handler="test_fail_closed")
            self.assertFalse(ok_err)
            self.assertTrue(info_err.get("error"))

        asyncio.run(_run())

    def test_group_auto_jump_redirect_and_5s_session_cleanup(self) -> None:
        from aiogram.exceptions import TelegramBadRequest
        from handlers.user.search import (
            GROUP_CLICK_DELETE_SECONDS,
            _CLEANUP_IN_PROGRESS,
            _bg_tasks,
            _record_group_search_msg_id,
            _schedule_group_click_cleanup,
        )

        self.assertEqual(GROUP_CLICK_DELETE_SECONDS, 5)
        sample_file = {
            "fingerprint": "aabbccddeeff",
            "title": "Avatar",
            "file_name": "Avatar.2009.1080p.mkv",
            "quality": "1080p",
            "year": 2009,
            "file_id": "FILE_ID_AVATAR",
            "channel_id": -1001234,
            "message_id": 55,
            "media_type": "video",
            "languages": ["english"],
            "file_size": 1200,
        }

        async def _run() -> None:
            _bg_tasks.clear()
            _CLEANUP_IN_PROGRESS.clear()
            db = _InMemoryDB()
            repos = _QuotaRepos(db, files=[sample_file])
            pending_scheduled: list[tuple[int, int]] = []
            pending_removed: list[tuple[int, int]] = []

            async def _sched(*, chat_id: int, message_id: int, delete_at) -> None:
                del delete_at
                pending_scheduled.append((int(chat_id), int(message_id)))

            async def _rem(chat_id: int, message_id: int) -> None:
                pending_removed.append((int(chat_id), int(message_id)))

            repos.schedule_pending_delete = _sched  # type: ignore[method-assign]
            repos.remove_pending_delete = _rem  # type: ignore[method-assign]

            cache = _FakeCache()
            settings = _make_settings()
            premium = PremiumService(repos, settings)
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=types.SimpleNamespace(username="MyMovieBot"))
            bot.copy_message = AsyncMock(return_value=types.SimpleNamespace(message_id=950))
            deleted: list[tuple[int, int]] = []

            async def _del_msg(*, chat_id: int, message_id: int) -> None:
                if message_id == 202:
                    raise TelegramBadRequest("message to delete not found")
                deleted.append((int(chat_id), int(message_id)))

            bot.delete_message = AsyncMock(side_effect=_del_msg)

            # 1. Track multiple group messages belonging to the same search session
            q_tok = "sess123456"
            await _record_group_search_msg_id(cache, chat_id=-100777, q_token=q_tok, message_id=201)
            await _record_group_search_msg_id(cache, chat_id=-100777, q_token=q_tok, message_id=202)
            await _record_group_search_msg_id(cache, chat_id=-100777, q_token=q_tok, message_id=203)

            # Pre-exhaust user 701 to 2/3 so this click reaches 3/3 right after delivery
            await premium.consume_request(701)
            await premium.consume_request(701)

            # Mock sleep so the test completes instantly while asserting sleep(5) was called
            sleep_calls: list[float] = []

            async def _fake_sleep(secs: float) -> None:
                sleep_calls.append(secs)

            with patch("handlers.user.search.asyncio.sleep", side_effect=_fake_sleep):
                cb_msg = MagicMock(chat=types.SimpleNamespace(type="supergroup", id=-100777), message_id=201)
                cb_msg.answer = AsyncMock()
                cb = MagicMock(from_user=types.SimpleNamespace(id=701), message=cb_msg)
                cb.answer = AsyncMock()

                await handle_file_delivery_callback(
                    cb,
                    bot=bot,
                    settings=settings,
                    repos=repos,
                    cache=cache,
                    premium=premium,
                    doc=sample_file,
                    t=_fake_t,
                    q_token=q_tok,
                    is_admin=False,
                )

                # Redirected via callback.answer(url="https://t.me/MyMovieBot?start=done_<token>") without show_alert
                redirect_url = cb.answer.call_args.kwargs["url"]
                self.assertNotIn("show_alert", cb.answer.call_args.kwargs)
                self.assertTrue(redirect_url.startswith("https://t.me/MyMovieBot?start=done_"))
                done_payload = redirect_url.split("start=", 1)[1]
                self.assertLessEqual(len(done_payload), 64)
                self.assertRegex(done_payload, r"^[A-Za-z0-9_-]+$")

                # Strong task reference held and pending_deletes fallback persisted (PM auto-delete + all 3 group IDs)
                self.assertEqual(len(_bg_tasks), 1)
                self.assertEqual(
                    set(pending_scheduled),
                    {(701, 950), (-100777, 201), (-100777, 202), (-100777, 203)},
                )

                # Rapid double-click does NOT spawn a duplicate cleanup task
                dup_task = await _schedule_group_click_cleanup(
                    bot,
                    repos,
                    cache,
                    chat_id=-100777,
                    q_token=q_tok,
                    clicked_msg_id=201,
                )
                self.assertIsNone(dup_task)

                # Wait for background cleanup task to complete
                tasks = list(_bg_tasks)
                await asyncio.gather(*tasks)

            self.assertIn(5, sleep_calls)
            self.assertTrue(all(s in (5, 5.0, 10.0, 15.0) for s in sleep_calls))
            # 201 & 203 deleted, 202 tolerated TelegramBadRequest silently, all 3 cleared from pending_deletes
            self.assertEqual(set(deleted), {(-100777, 201), (-100777, 203)})
            self.assertEqual(set(pending_removed), {(-100777, 201), (-100777, 202), (-100777, 203)})
            self.assertEqual(len(_bg_tasks), 0)

            # 2. User is now at 3/3 — /start done_<token> MUST succeed with no re-send, no green-tick spam, and no extra quota charge
            bot.copy_message.reset_mock()
            pm_done = MagicMock(
                text=f"/start {done_payload}",
                from_user=types.SimpleNamespace(id=701),
                chat=types.SimpleNamespace(id=701, type="private"),
                message_id=999,
            )
            pm_done.answer = AsyncMock()
            await cmd_start(pm_done, bot, settings, repos, MagicMock(), cache, premium, None, _fake_t, is_admin=False)
            bot.copy_message.assert_not_awaited()
            self.assertEqual(await repos.get_daily_usage(701), 3)
            pm_done.answer.assert_not_awaited()

            # 3. Quota-blocked click (4/3) does NOT redirect via url= and does NOT schedule 5s deletion
            pending_scheduled.clear()
            cb_blocked_msg = MagicMock(chat=types.SimpleNamespace(type="supergroup", id=-100777), message_id=301)
            cb_blocked_msg.answer = AsyncMock()
            cb_blocked = MagicMock(from_user=types.SimpleNamespace(id=701), message=cb_blocked_msg)
            cb_blocked.answer = AsyncMock()
            await handle_file_delivery_callback(
                cb_blocked,
                bot=bot,
                settings=settings,
                repos=repos,
                cache=cache,
                premium=premium,
                doc=sample_file,
                t=_fake_t,
                q_token="blocked_tok",
                is_admin=False,
            )
            self.assertNotIn("url", cb_blocked.answer.call_args.kwargs)
            self.assertEqual(pending_scheduled, [])
            self.assertEqual(len(_bg_tasks), 0)

            # 4. If Telegram rejects callback.answer(url=...) with TelegramBadRequest, fall back cleanly to button
            bot.copy_message = AsyncMock(side_effect=TelegramForbiddenError("forbidden"))
            cb_fb_msg = MagicMock(chat=types.SimpleNamespace(type="supergroup", id=-100777), message_id=401)
            cb_fb_msg.answer = AsyncMock()
            cb_fb = MagicMock(from_user=types.SimpleNamespace(id=702), message=cb_fb_msg)
            cb_fb.answer = AsyncMock(side_effect=[TelegramBadRequest("BUTTON_URL_INVALID"), None])
            with patch("handlers.user.search.asyncio.sleep", side_effect=_fake_sleep):
                await handle_file_delivery_callback(
                    cb_fb,
                    bot=bot,
                    settings=settings,
                    repos=repos,
                    cache=cache,
                    premium=premium,
                    doc=sample_file,
                    t=_fake_t,
                    q_token="fb_tok",
                    is_admin=False,
                )
                await asyncio.gather(*list(_bg_tasks))
            self.assertEqual(await repos.get_daily_usage(702), 0)
            self.assertEqual(cb_fb_msg.answer.await_count, 1)
            fb_kb = cb_fb_msg.answer.call_args.kwargs["reply_markup"]
            self.assertTrue(fb_kb.inline_keyboard[0][0].url.startswith("https://t.me/MyMovieBot?start=file_"))

        asyncio.run(_run())

    def test_quota_refund_rules_concurrency_and_all_entry_points(self) -> None:
        from aiogram.exceptions import TelegramBadRequest
        from handlers.user.discovery import cb_get_file
        from handlers.user.search import (
            _CLEANUP_IN_PROGRESS,
            _bg_tasks,
            _query_token,
            cb_search_paginate,
            cb_search_suggestion,
            cmd_search,
        )

        sample_file = {
            "fingerprint": "fedcba654321",
            "title": "Tenet",
            "file_name": "Tenet.2020.1080p.mkv",
            "quality": "1080p",
            "year": 2020,
            "tmdb_id": 577922,
            "file_id": "FILE_ID_TENET",
            "channel_id": -1001234,
            "message_id": 12,
            "media_type": "video",
            "languages": ["english"],
            "file_size": 1800,
        }

        async def _run() -> None:
            _bg_tasks.clear()
            _CLEANUP_IN_PROGRESS.clear()
            db = _InMemoryDB()
            repos = _QuotaRepos(db, files=[sample_file])
            repos.get_update_post_by_token = AsyncMock(return_value=None)  # type: ignore[method-assign]
            repos.find_files_for_movie = AsyncMock(return_value=[sample_file])  # type: ignore[method-assign]
            repos.get_movie_by_tmdb_id = AsyncMock(return_value={"title": "Tenet", "year": 2020, "tmdb_id": 577922})  # type: ignore[method-assign]
            cache = _FakeCache()
            settings = _make_settings()
            premium = PremiumService(repos, settings)
            premium.refund_request = AsyncMock(wraps=premium.refund_request)  # type: ignore[method-assign]

            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=types.SimpleNamespace(username="MyMovieBot"))
            bot.delete_message = AsyncMock()

            # 1. Concurrent double-tap on same search session qcnt: only 1 gets free credit; 2nd consumes #2
            _, kb_s, _ = await execute_search_screen(
                user_id=801,
                raw_query="Tenet",
                repos=repos,
                cache=cache,
                premium=premium,
                settings=settings,
                t=_fake_t,
            )
            qtok = kb_s.inline_keyboard[0][0].callback_data.split(":", 2)[2]
            self.assertEqual(await repos.get_daily_usage(801), 1)

            async def _slow_copy(**kwargs):
                del kwargs
                await asyncio.sleep(0.02)
                return types.SimpleNamespace(message_id=901)

            bot.copy_message = AsyncMock(side_effect=_slow_copy)
            cb1 = MagicMock(from_user=types.SimpleNamespace(id=801), message=MagicMock(chat=types.SimpleNamespace(type="private", id=801), answer=AsyncMock()), answer=AsyncMock())
            cb2 = MagicMock(from_user=types.SimpleNamespace(id=801), message=MagicMock(chat=types.SimpleNamespace(type="private", id=801), answer=AsyncMock()), answer=AsyncMock())
            await asyncio.gather(
                handle_file_delivery_callback(cb1, bot=bot, settings=settings, repos=repos, cache=cache, premium=premium, doc=sample_file, t=_fake_t, q_token=qtok),
                handle_file_delivery_callback(cb2, bot=bot, settings=settings, repos=repos, cache=cache, premium=premium, doc=sample_file, t=_fake_t, q_token=qtok),
            )
            self.assertEqual(await repos.get_daily_usage(801), 2)
            premium.refund_request.assert_not_awaited()

            # 2. Missing /start mv_ post MUST NOT call refund_request
            mv_msg = MagicMock(text="/start mv_missing123", from_user=types.SimpleNamespace(id=801))
            mv_msg.answer = AsyncMock()
            await cmd_start(mv_msg, bot, settings, repos, MagicMock(), cache, premium, None, _fake_t, is_admin=False)
            self.assertEqual(await repos.get_daily_usage(801), 3)
            premium.refund_request.assert_not_awaited()

            # 3. At 3/3: bare /search, sq: pagination, sugg: suggestion, Get File ALL blocked
            bare_search = MagicMock(text="/search", chat=types.SimpleNamespace(type="private", id=801), from_user=types.SimpleNamespace(id=801))
            bare_search.answer = AsyncMock()
            await cmd_search(bare_search, bot, repos, cache, premium, settings, None, _fake_t)
            self.assertIn("Your free quota has expired.", bare_search.answer.call_args.args[0])

            await cache.set_json(f"qtok:{qtok}", {"query": "Tenet"}, ttl=900)
            await cache.set_json(f"sugg:{qtok}", {"query": "Tenet"}, ttl=900)

            from aiogram.types import Message as StubMessage

            pg_msg = StubMessage(chat=types.SimpleNamespace(type="supergroup", id=-100888), message_id=10, photo=None)
            pg_msg.answer = AsyncMock()
            pg_msg.edit_text = AsyncMock(return_value=pg_msg)
            pg_cb = MagicMock(data=f"sq:{qtok}:all:2", from_user=types.SimpleNamespace(id=801), message=pg_msg, answer=AsyncMock())
            await cb_search_paginate(pg_cb, repos, cache, premium, settings, None, _fake_t)
            self.assertIn("Free quota expired", pg_cb.answer.call_args.args[0])
            self.assertIn("Your free quota has expired.", pg_msg.edit_text.call_args.args[0])

            sg_msg = StubMessage(chat=types.SimpleNamespace(type="private", id=801), message_id=11, photo=None)
            sg_msg.answer = AsyncMock()
            sg_msg.edit_text = AsyncMock(return_value=sg_msg)
            sg_cb = MagicMock(data=f"sugg:{qtok}", from_user=types.SimpleNamespace(id=801), message=sg_msg, answer=AsyncMock())
            await cb_search_suggestion(sg_cb, repos, cache, premium, settings, None, _fake_t)
            self.assertIn("Free quota expired", sg_cb.answer.call_args.args[0])
            self.assertIn("Your free quota has expired.", sg_msg.edit_text.call_args.args[0])

            bot.copy_message.reset_mock()
            gf_msg = MagicMock(chat=types.SimpleNamespace(type="private", id=801), answer=AsyncMock())
            gf_cb = MagicMock(data="getfile:577922", from_user=types.SimpleNamespace(id=801), message=gf_msg, answer=AsyncMock())
            await cb_get_file(gf_cb, bot, settings, repos, cache, premium, _fake_t)
            bot.copy_message.assert_not_awaited()
            self.assertIn("Your free quota has expired.", gf_msg.answer.call_args.args[0])

            # 4. send_file_to_pm returning "failed" (non-forbidden) MUST NOT call refund_request (PM & group)
            premium.refund_request.reset_mock()
            bot.copy_message = AsyncMock(side_effect=TelegramBadRequest("message deleted"))
            bot.send_video = AsyncMock(side_effect=TelegramBadRequest("file_id invalid"))
            fail_cb = MagicMock(from_user=types.SimpleNamespace(id=802), message=MagicMock(chat=types.SimpleNamespace(type="supergroup", id=-100888), message_id=50, answer=AsyncMock()), answer=AsyncMock())
            await handle_file_delivery_callback(fail_cb, bot=bot, settings=settings, repos=repos, cache=cache, premium=premium, doc=sample_file, t=_fake_t, q_token="")
            self.assertEqual(await repos.get_daily_usage(802), 1)
            premium.refund_request.assert_not_awaited()

            # /start file_ returning "failed" MUST NOT call refund_request
            pm_fail = MagicMock(text="/start file_fedcba654321", from_user=types.SimpleNamespace(id=802))
            pm_fail.answer = AsyncMock()
            await cmd_start(pm_fail, bot, settings, repos, MagicMock(), cache, premium, None, _fake_t, is_admin=False)
            self.assertEqual(await repos.get_daily_usage(802), 2)
            premium.refund_request.assert_not_awaited()

            # 5. send_file_to_pm returning "sent" with group redirect TelegramBadRequest MUST NOT call refund_request
            bot.copy_message = AsyncMock(return_value=types.SimpleNamespace(message_id=999))
            redir_msg = MagicMock(chat=types.SimpleNamespace(type="supergroup", id=-100888), message_id=51, answer=AsyncMock())
            redir_cb = MagicMock(from_user=types.SimpleNamespace(id=802), message=redir_msg, answer=AsyncMock(side_effect=[TelegramBadRequest("BUTTON_URL_INVALID"), None]))
            with patch("handlers.user.search.asyncio.sleep", new=AsyncMock()):
                await handle_file_delivery_callback(redir_cb, bot=bot, settings=settings, repos=repos, cache=cache, premium=premium, doc=sample_file, t=_fake_t, q_token="")
                await asyncio.gather(*list(_bg_tasks))
            self.assertEqual(await repos.get_daily_usage(802), 3)
            premium.refund_request.assert_not_awaited()

            # 6. execute_search_screen with quota_already_counted=True uses unique session token (not deterministic hash)
            _, kb_mv, _ = await execute_search_screen(
                user_id=803,
                raw_query="Tenet",
                repos=repos,
                cache=cache,
                premium=premium,
                settings=settings,
                t=_fake_t,
                count_quota=False,
                quota_already_counted=True,
            )
            mv_tok = kb_mv.inline_keyboard[0][0].callback_data.split(":", 2)[2]
            self.assertNotEqual(mv_tok, _query_token("Tenet"))

        asyncio.run(_run())

    def test_premium_per_plan_daily_quota_enforced(self) -> None:
        async def _run() -> None:
            db = _InMemoryDB()
            repos = _QuotaRepos(db)

            async def _get_prem(uid: int):
                if uid == 910:
                    return {"user_id": 910, "plan_id": "plan_7d", "daily_search_limit": 15}
                if uid == 920:
                    return {"user_id": 920, "plan_id": "plan_30d", "daily_search_limit": 20}
                return None

            repos.get_premium = _get_prem  # type: ignore[method-assign]
            premium = PremiumService(repos, _make_settings())

            # Starter (plan_7d with stored 15) and Monthly (plan_30d with stored 20)
            # ALWAYS receive at least settings.premium_daily_search_limit (250).
            for uid_p in (910, 920):
                ok_p, info_p = await premium.consume_request(uid_p, handler="prem_min_250")
                self.assertTrue(ok_p)
                self.assertEqual(info_p["daily_limit"], 250)
                self.assertEqual(info_p["used_today"], 1)
                self.assertEqual(info_p["remaining"], 249)

            # Explicit per-env limit (e.g. 15) is enforced exactly when configured
            prem_15 = PremiumService(repos, _make_settings(premium_daily_search_limit=15))
            for i in range(14):
                ok, info = await prem_15.consume_request(910, handler="starter_test")
                self.assertTrue(ok, f"Starter request #{i + 2} should be allowed")
                self.assertEqual(info["daily_limit"], 15)
            ok16, info16 = await prem_15.consume_request(910, handler="starter_test")
            self.assertFalse(ok16)
            self.assertEqual(info16["used_today"], 15)
            self.assertEqual(info16["remaining"], 0)
            allowed_chk, _ = await prem_15.check_search_allowed(910, handler="starter_chk")
            self.assertFalse(allowed_chk)

            # Higher custom limit (>250) is preserved
            async def _get_prem_high(uid: int):
                return {"user_id": uid, "plan_id": "plan_365d", "daily_search_limit": 300}

            repos.get_premium = _get_prem_high  # type: ignore[method-assign]
            _, info_hi = await premium.check_search_allowed(930, handler="high_custom")
            self.assertEqual(info_hi["daily_limit"], 300)

        asyncio.run(_run())

    def test_search_topup_wallet_consumption_account_and_menu(self) -> None:
        from handlers.user.account import _build_account_text
        from handlers.user.payments import cb_topup_menu

        async def _run() -> None:
            db = _InMemoryDB()
            repos = _QuotaRepos(db)

            async def _get_prem(uid: int):
                if uid == 950:
                    return {"user_id": 950, "plan_id": "plan_7d", "daily_search_limit": 15}
                return None

            repos.get_premium = _get_prem  # type: ignore[method-assign]
            settings = _make_settings()
            premium = PremiumService(repos, settings)

            # Free user 940: 3 daily + 2 extra top-up searches
            await repos.add_extra_searches(940, 2)
            for i in range(3):
                ok, info = await premium.consume_request(940, handler="wallet_free")
                self.assertTrue(ok, f"Daily #{i + 1} should succeed")
                self.assertFalse(info.get("used_from_extra"))
            self.assertEqual(await repos.get_extra_searches(940), 2)

            # Exhausted daily quota -> allowed check stays True due to wallet
            allowed, info_chk = await premium.check_search_allowed(940, handler="wallet_chk")
            self.assertTrue(allowed)
            self.assertEqual(info_chk["extra_searches"], 2)

            # Concurrent requests when 2 wallet searches left -> strictly 2 allowed, 0 negative
            results = await asyncio.gather(*[premium.consume_request(940, handler="wallet_conc") for _ in range(4)])
            self.assertEqual(sum(1 for ok, _ in results if ok), 2)
            self.assertEqual(sum(1 for ok, info in results if ok and info.get("used_from_extra")), 2)
            self.assertEqual(await repos.get_extra_searches(940), 0)

            # Blocked once both daily quota AND extra_searches are exhausted
            ok_blk, info_blk = await premium.consume_request(940, handler="wallet_blk")
            self.assertFalse(ok_blk)
            self.assertEqual(info_blk["extra_searches"], 0)
            allowed_blk, _ = await premium.check_search_allowed(940, handler="wallet_chk_blk")
            self.assertFalse(allowed_blk)

            # Extra balance persists across IST midnight rollover
            await repos.add_extra_searches(941, 5)
            with patch("services.premium.today_key", return_value="2026-12-29"):
                for _ in range(4):
                    ok, _ = await premium.consume_request(941, handler="day1")
                    self.assertTrue(ok)
            self.assertEqual(await repos.get_extra_searches(941), 4)
            with patch("services.premium.today_key", return_value="2026-12-30"):
                ok_d2, info_d2 = await premium.consume_request(941, handler="day2")
                self.assertTrue(ok_d2)
                self.assertFalse(info_d2.get("used_from_extra"))
                self.assertEqual(info_d2["extra_searches"], 4)

            # Premium user 950: with premium_daily_search_limit=15, 15 daily + 1 extra top-up search
            prem_wallet = PremiumService(repos, _make_settings(premium_daily_search_limit=15))
            await repos.add_extra_searches(950, 1)
            for _ in range(15):
                ok, _ = await prem_wallet.consume_request(950, handler="prem_daily")
                self.assertTrue(ok)
            ok16, info16 = await prem_wallet.consume_request(950, handler="prem_extra")
            self.assertTrue(ok16)
            self.assertTrue(info16.get("used_from_extra"))
            self.assertEqual(info16["extra_searches"], 0)
            ok17, _ = await prem_wallet.consume_request(950, handler="prem_blk")
            self.assertFalse(ok17)

            # My Profile shows Bonus / Top-Up Credits
            acc_text = await _build_account_text(941, "Raj", "raj_user", "en", premium, is_admin=False)
            self.assertIn("Bonus / Top-Up Credits: <b>4</b>", acc_text)

            # cb_topup_menu renders single-page in place with render_screen and sends dev.mp3 voice guide
            msg = MagicMock(answer_audio=AsyncMock())
            cb = MagicMock(from_user=types.SimpleNamespace(id=941), message=msg, answer=AsyncMock())
            with patch("handlers.user.payments.render_screen", new=AsyncMock()) as mock_render:
                await cb_topup_menu(cb, settings, repos, _fake_t)
            mock_render.assert_awaited_once()
            kwargs = mock_render.call_args.kwargs
            self.assertIn("<b>Extra Top-Up Balance:</b> <code>4 searches</code>", kwargs["text"])
            self.assertIn("5 Searches", kwargs["text"])
            self.assertIn("100 Searches", kwargs["text"])
            kb_rows = kwargs["reply_markup"].inline_keyboard
            self.assertEqual(len(kb_rows), 8)
            self.assertEqual([b.callback_data for b in kb_rows[-1]], ["voice:topup", "menu:premium"])
            cb.answer.assert_awaited_once()
            msg.answer_audio.assert_awaited_once()

        asyncio.run(_run())

    def test_button_style_and_tmdb_poster_toggles(self) -> None:
        from handlers.admin.settings import _render_settings, cb_toggle_flag
        from keyboards.admin_kb import admin_settings_keyboard
        from keyboards.styles import (
            apply_button_style_mode,
            get_button_style_mode,
            set_button_style_mode,
            sync_button_style_mode,
        )

        # Verify labels and style stripping in colorful vs default mode
        try:
            kb_col = admin_settings_keyboard(
                maintenance_mode=False,
                force_sub_enabled=False,
                fuzzy_enabled=True,
                tmdb_banner_enabled=True,
                update_channel_autopost=True,
                button_style_mode="colorful",
            )
            col_labels = [btn.text for row in kb_col.inline_keyboard for btn in row]
            self.assertIn("🖼 TMDB Poster: ON", col_labels)
            self.assertIn("🎨 Buttons: Colorful", col_labels)
            self.assertTrue(all(getattr(btn, "style", None) in ("primary", "success", "danger") for row in kb_col.inline_keyboard for btn in row))

            kb_white = admin_settings_keyboard(
                maintenance_mode=False,
                force_sub_enabled=False,
                fuzzy_enabled=True,
                tmdb_banner_enabled=False,
                update_channel_autopost=True,
                button_style_mode="default",
            )
            white_labels = [btn.text for row in kb_white.inline_keyboard for btn in row]
            self.assertIn("🖼 TMDB Poster: OFF", white_labels)
            self.assertIn("⚪ Buttons: Clean White", white_labels)
            self.assertTrue(all(getattr(btn, "style", None) is None for row in kb_white.inline_keyboard for btn in row))

            # User main_menu_keyboard stripped in default mode, colored in colorful mode
            user_kb = main_menu_keyboard(
                _fake_t,
                is_admin=False,
                movie_group="https://t.me/sample_movie_group",
                update_channel="https://t.me/sample_update_channel",
            )
            self.assertTrue(all(getattr(btn, "style", None) is not None for row in user_kb.inline_keyboard for btn in row))
            stripped = apply_button_style_mode(user_kb, mode="default")
            self.assertTrue(all(getattr(btn, "style", None) is None for row in stripped.inline_keyboard for btn in row))

            async def _run() -> None:
                db = _InMemoryDB()
                repos = _QuotaRepos(db)
                cache = _FakeCache()
                await repos.set_setting(
                    "runtime_flags",
                    {"tmdb_banner_enabled": True, "button_style_mode": "colorful"},
                )
                await cache.set_json("runtime_flags", {"tmdb_banner_enabled": True, "button_style_mode": "colorful"}, ttl=60)
                repos.log_activity = AsyncMock()  # type: ignore[method-assign]

                bot = MagicMock()
                with patch("handlers.admin.settings.safe_edit_callback", new=AsyncMock()):
                    # Toggle button_style_mode -> default & cache invalidated immediately
                    cb_style = MagicMock(
                        data="admin:toggle:button_style_mode",
                        from_user=types.SimpleNamespace(id=999),
                        answer=AsyncMock(),
                    )
                    await cb_toggle_flag(cb_style, bot, repos, cache=cache)
                    self.assertEqual(get_button_style_mode(), "default")
                    self.assertIsNone(await cache.get_json("runtime_flags"))
                    saved = await repos.get_setting("runtime_flags", {})
                    self.assertEqual(saved["button_style_mode"], "default")
                    cb_style.answer.assert_awaited_with("Buttons: Clean White")

                    # Re-seed cache then toggle tmdb_banner_enabled -> OFF & cache invalidated
                    await cache.set_json("runtime_flags", saved, ttl=60)
                    cb_tmdb = MagicMock(
                        data="admin:toggle:tmdb_banner_enabled",
                        from_user=types.SimpleNamespace(id=999),
                        answer=AsyncMock(),
                    )
                    await cb_toggle_flag(cb_tmdb, bot, repos, cache=cache)
                    self.assertIsNone(await cache.get_json("runtime_flags"))
                    saved2 = await repos.get_setting("runtime_flags", {})
                    self.assertFalse(saved2["tmdb_banner_enabled"])
                    cb_tmdb.answer.assert_awaited_with("TMDB Poster: OFF")

                # sync_button_style_mode restores from DB and populates cache
                synced = await sync_button_style_mode(repos, cache)
                self.assertEqual(synced, "default")
                self.assertIsInstance(await cache.get_json("runtime_flags"), dict)

                text_rendered, kb_rendered = await _render_settings(repos)
                self.assertIn("TMDB Poster: <b>OFF</b>", text_rendered)
                self.assertIn("Button Style: <b>Clean White</b>", text_rendered)
                self.assertTrue(all(getattr(b, "style", None) is None for r in kb_rendered.inline_keyboard for b in r))

            asyncio.run(_run())
        finally:
            set_button_style_mode("colorful")


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
