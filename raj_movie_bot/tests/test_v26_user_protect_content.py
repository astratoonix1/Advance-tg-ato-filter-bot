# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Tests for per-user protect_content toggle in Admin Panel and file delivery."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from database.repositories import DatabaseRepositories
from handlers.admin.users import _render_user_detail, cb_user_toggle_protect_content
from keyboards.admin_kb import user_detail_keyboard
from services.file_delivery import send_file_to_pm
from utils.content_protect import resolve_user_protect_content, set_protect_content_enabled


class _MemCache:
    def __init__(self) -> None:
        self.store: dict[str, object] = {}
        self.deleted: list[str] = []

    async def get_json(self, key: str):
        return self.store.get(key)

    async def set_json(self, key: str, value: object, ttl: int = 0) -> None:
        self.store[key] = value

    async def delete(self, key: str) -> None:
        self.deleted.append(key)
        self.store.pop(key, None)


def _make_settings() -> SimpleNamespace:
    return SimpleNamespace(
        owner_id=1,
        all_admin_ids=(1,),
        admin_ids=(),
        bot_username="testmoviebot",
        movie_group_link="https://t.me/moviegroup",
        update_channel_link="https://t.me/updatechannel",
        support_group_link="",
        creator_name="Raj Dev",
        creator_username="raj_dev_01",
        creator_url="https://t.me/raj_dev_01",
        creator_movie_group="",
        creator_update_channel="",
        creator_support_group="",
        auto_delete_minutes=0,
        premium_auto_delete_minutes=0,
        stream_base_url="",
        app_url="",
    )


def _make_callback(user_id: int, data: str) -> SimpleNamespace:
    msg = SimpleNamespace(
        chat=SimpleNamespace(id=user_id, type="private"),
        message_id=10,
        text="card",
        caption=None,
        photo=None,
        video=None,
        animation=None,
        document=None,
        reply_markup=None,
        edit_text=AsyncMock(),
        edit_reply_markup=AsyncMock(),
        answer=AsyncMock(),
    )
    return SimpleNamespace(
        data=data,
        from_user=SimpleNamespace(id=user_id, first_name="Admin", username="admin", is_bot=False),
        message=msg,
        answer=AsyncMock(),
    )


class TestPerUserProtectContent(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        set_protect_content_enabled(False)

    def tearDown(self) -> None:
        set_protect_content_enabled(False)

    async def test_upsert_user_defaults_protect_content_false(self) -> None:
        captured: dict[str, object] = {}
        users_col = MagicMock()

        async def _find_one_and_update(filt, update, upsert=False, return_document=None):
            captured["update"] = update
            return {"user_id": 200, "first_name": "Fresh"}

        users_col.find_one_and_update = AsyncMock(side_effect=_find_one_and_update)
        users_col.find_one = AsyncMock(return_value={"user_id": 200, "first_name": "Legacy"})
        repos = DatabaseRepositories({"users": users_col})  # type: ignore[arg-type]

        await repos.upsert_user(user_id=200, first_name="Fresh")
        self.assertIs(captured["update"]["$setOnInsert"].get("protect_content"), False)  # type: ignore[index]
        self.assertFalse(await repos.get_user_protect_content(200))

    async def test_user_detail_card_and_toggle_affect_only_selected_user(self) -> None:
        users = {
            101: {
                "user_id": 101,
                "first_name": "ProtectedUser",
                "username": "prot",
                "language": "en",
                "is_blocked": False,
                "is_banned": False,
                "is_vip": False,
                "protect_content": False,
                "extra_searches": 0,
                "daily_searches": 0,
                "total_searches": 0,
                "joined_at": datetime.now(timezone.utc),
                "last_active_at": datetime.now(timezone.utc),
            },
            202: {
                "user_id": 202,
                "first_name": "NormalUser",
                "username": "norm",
                "language": "en",
                "is_blocked": False,
                "is_banned": False,
                "is_vip": False,
                "protect_content": False,
                "extra_searches": 0,
                "daily_searches": 0,
                "total_searches": 0,
                "joined_at": datetime.now(timezone.utc),
                "last_active_at": datetime.now(timezone.utc),
            },
        }
        repos = MagicMock()
        repos.get_user = AsyncMock(side_effect=lambda u: dict(users[u]) if u in users else None)
        repos.get_premium = AsyncMock(return_value=None)
        repos.get_user_trial = AsyncMock(return_value=None)
        repos.is_admin = AsyncMock(return_value=False)
        repos.log_activity = AsyncMock()
        repos.get_setting = AsyncMock(return_value={})
        repos.increment_file_access = AsyncMock()

        async def _set_prot(u: int, val: bool) -> bool:
            users[u]["protect_content"] = bool(val)
            return True

        repos.set_user_protect_content = AsyncMock(side_effect=_set_prot)
        settings = _make_settings()
        cache = _MemCache()
        bot = MagicMock()
        bot.copy_message = AsyncMock(return_value=SimpleNamespace(message_id=77))

        # Initial UI defaults OFF
        text_off, kb_off = await _render_user_detail(101, repos, settings)
        self.assertIn("▸ Protect Content: <b>🔓 OFF</b>", text_off)
        btn_map_off = {b.callback_data: b.text for r in kb_off.inline_keyboard for b in r if b.callback_data}
        self.assertEqual(btn_map_off.get("users:protect:101"), "🔓 Protect: OFF")

        # Toggle ON for user 101 only
        cb = _make_callback(1, "users:protect:101")
        await cb_user_toggle_protect_content(cb, bot, repos, settings, cache=cache, log_channel=None)
        self.assertTrue(users[101]["protect_content"])
        self.assertFalse(users[202]["protect_content"])
        self.assertIn("usrprot:101", cache.deleted)
        self.assertIn("user_cache:101", cache.deleted)
        self.assertNotIn("usrprot:202", cache.deleted)

        text_on, kb_on = await _render_user_detail(101, repos, settings)
        self.assertIn("▸ Protect Content: <b>🔒 ON</b>", text_on)
        btn_map_on = {b.callback_data: b.text for r in kb_on.inline_keyboard for b in r if b.callback_data}
        self.assertEqual(btn_map_on.get("users:protect:101"), "🔒 Protect: ON")

        # File delivery protects ONLY user 101, NOT user 202
        doc = {
            "fingerprint": "fp_prot_test",
            "title": "Demo",
            "file_name": "Demo.mkv",
            "channel_id": -100111,
            "message_id": 5,
            "file_id": "fid",
            "media_type": "video",
        }
        await send_file_to_pm(bot, user_id=101, doc=doc, settings=settings, repos=repos, cache=cache)
        self.assertTrue(bot.copy_message.call_args.kwargs.get("protect_content"))

        bot.copy_message.reset_mock()
        await send_file_to_pm(bot, user_id=202, doc=doc, settings=settings, repos=repos, cache=cache)
        self.assertNotIn("protect_content", bot.copy_message.call_args.kwargs)

        # Toggle back OFF for user 101
        await cb_user_toggle_protect_content(cb, bot, repos, settings, cache=cache, log_channel=None)
        self.assertFalse(users[101]["protect_content"])
        bot.copy_message.reset_mock()
        await send_file_to_pm(bot, user_id=101, doc=doc, settings=settings, repos=repos, cache=cache)
        self.assertNotIn("protect_content", bot.copy_message.call_args.kwargs)

    async def test_resolve_user_protect_content_ors_global_flag(self) -> None:
        repos = MagicMock()
        repos.get_user = AsyncMock(return_value={"user_id": 303, "protect_content": False})
        cache = _MemCache()

        self.assertFalse(await resolve_user_protect_content(repos, 303, cache=cache))
        set_protect_content_enabled(True)
        self.assertTrue(await resolve_user_protect_content(repos, 303, cache=cache))
        set_protect_content_enabled(False)
        self.assertFalse(await resolve_user_protect_content(repos, 303, cache=cache))

    async def test_keyboard_renders_protect_button_for_protected_role_too(self) -> None:
        kb = user_detail_keyboard(1, is_blocked=False, protected=True, protect_content=True)
        btn_map = {b.callback_data: b.text for r in kb.inline_keyboard for b in r if b.callback_data}
        self.assertEqual(btn_map.get("users:protect:1"), "🔒 Protect: ON")


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
