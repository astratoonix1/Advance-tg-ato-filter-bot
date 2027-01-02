# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Tests for Admin Panel User More Options sub-menu, DB fields, stream lock, mute, and activity tracking."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from aiogram.exceptions import TelegramForbiddenError

from database.repositories import DatabaseRepositories
from handlers.admin.users import (
    _render_user_detail,
    cb_user_adjust_bonus_credits,
    cb_user_adjust_premium_days,
    cb_user_more_options,
    cb_user_mute_search,
    cb_user_note_clear,
    cb_user_reset_warnings,
    cb_user_toggle_stream_online,
    cb_user_warn,
    handle_admin_note_input,
    handle_bonus_credits_input,
    handle_user_dm_input,
)
from handlers.user.search import execute_search_screen
from handlers.user.stream import cb_stream_online
from services.file_delivery import send_file_to_pm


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


class _FakeState:
    def __init__(self, data: dict | None = None) -> None:
        self.data = dict(data or {})
        self.cleared = False

    async def get_data(self) -> dict:
        return dict(self.data)

    async def update_data(self, **kwargs) -> None:
        self.data.update(kwargs)

    async def clear(self) -> None:
        self.cleared = True
        self.data.clear()


def _dummy_t(key: str, default: str | None = None, **kwargs) -> str:
    if default is not None:
        try:
            return default.format(**kwargs)
        except Exception:
            return default
    return key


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
        stream_base_url="https://stream.example.com",
        stream_secret="s" * 24,
        app_url="https://stream.example.com",
        results_per_page=8,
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


class TestUserMoreOptions(unittest.IsolatedAsyncioTestCase):
    async def test_upsert_user_initializes_new_optional_fields(self) -> None:
        captured: dict[str, object] = {}
        users_col = MagicMock()

        async def _foau(filt, update, upsert=False, return_document=None):
            captured["update"] = update
            return {"user_id": 10}

        users_col.find_one_and_update = AsyncMock(side_effect=_foau)
        repos = DatabaseRepositories({"users": users_col})  # type: ignore[arg-type]
        await repos.upsert_user(user_id=10, first_name="Alice")
        ins = captured["update"]["$setOnInsert"]  # type: ignore[index]
        self.assertIs(ins["stream_online_enabled"], True)
        self.assertIsNone(ins["search_mute_until"])
        self.assertEqual(ins["admin_note"], "")
        self.assertEqual(ins["warnings"], 0)
        self.assertEqual(ins["last_searches"], [])
        self.assertEqual(ins["total_files_received"], 0)

    async def test_more_options_controls_update_db_and_invalidate_caches(self) -> None:
        uid = 707
        now = datetime.now(timezone.utc)
        user_state = {
            "user_id": uid,
            "first_name": "Karan",
            "username": "karan",
            "language": "en",
            "is_blocked": False,
            "is_banned": False,
            "is_vip": False,
            "protect_content": False,
            "stream_online_enabled": True,
            "search_mute_until": None,
            "admin_note": "",
            "warnings": 0,
            "last_searches": ["Dunki", "Jawan"],
            "total_files_received": 4,
            "bonus_credits": 2,
            "extra_searches": 3,
            "daily_searches": 1,
            "total_searches": 5,
            "joined_at": now,
            "last_active_at": now,
        }
        prem_state = {"user_id": uid, "active": True, "expires_at": now + timedelta(days=5)}

        repos = MagicMock()
        repos.get_user = AsyncMock(side_effect=lambda _u: dict(user_state))
        repos.get_premium = AsyncMock(side_effect=lambda _u: dict(prem_state) if prem_state["active"] else None)
        repos.get_user_trial = AsyncMock(return_value=None)
        repos.is_admin = AsyncMock(return_value=False)
        repos.log_activity = AsyncMock()
        repos.get_setting = AsyncMock(return_value={})
        repos.increment_file_access = AsyncMock()

        async def _adj_bonus(_u: int, delta: int) -> int:
            user_state["bonus_credits"] = max(0, int(user_state["bonus_credits"]) + int(delta))
            return int(user_state["bonus_credits"])

        async def _adj_days(_u: int, days: int):
            if not prem_state["active"]:
                return None
            prem_state["expires_at"] = prem_state["expires_at"] + timedelta(days=days)
            return dict(prem_state)

        async def _set_stream(_u: int, val: bool) -> bool:
            user_state["stream_online_enabled"] = bool(val)
            return True

        async def _set_mute(_u: int, dt) -> bool:
            user_state["search_mute_until"] = dt
            return True

        async def _inc_warn(_u: int, max_warnings: int = 3) -> int:
            user_state["warnings"] = min(max_warnings, int(user_state["warnings"]) + 1)
            return int(user_state["warnings"])

        async def _reset_warn(_u: int) -> bool:
            user_state["warnings"] = 0
            return True

        async def _block(_u: int, reason: str = "", blocked_by: int = 0) -> bool:
            user_state["is_blocked"] = True
            user_state["is_banned"] = True
            return True

        async def _set_note(_u: int, note: str) -> bool:
            user_state["admin_note"] = note
            return True

        async def _inc_files(_u: int) -> None:
            user_state["total_files_received"] = int(user_state["total_files_received"]) + 1

        repos.adjust_user_bonus_credits = AsyncMock(side_effect=_adj_bonus)
        repos.adjust_premium_days = AsyncMock(side_effect=_adj_days)
        repos.set_user_stream_online = AsyncMock(side_effect=_set_stream)
        repos.set_user_search_mute = AsyncMock(side_effect=_set_mute)
        repos.increment_user_warnings = AsyncMock(side_effect=_inc_warn)
        repos.reset_user_warnings = AsyncMock(side_effect=_reset_warn)
        repos.block_user = AsyncMock(side_effect=_block)
        repos.set_user_admin_note = AsyncMock(side_effect=_set_note)
        repos.increment_user_files_received = AsyncMock(side_effect=_inc_files)

        settings = _make_settings()
        bot = MagicMock()
        bot.send_message = AsyncMock()
        bot.copy_message = AsyncMock(return_value=SimpleNamespace(message_id=99))

        # Main card stays clean with More Options button & activity info
        main_text, main_kb = await _render_user_detail(uid, repos, settings)
        main_cbs = [b.callback_data for r in main_kb.inline_keyboard for b in r if b.callback_data]
        self.assertIn(f"users:more:{uid}", main_cbs)
        self.assertIn("Stream Online", main_text)
        self.assertIn("Search Mute", main_text)
        self.assertIn("Warnings: <b>0/3</b>", main_text)
        self.assertIn("Total Files Sent: <b>4</b>", main_text)
        self.assertIn("Last 5 Searches: Dunki, Jawan", main_text)
        self.assertIn("Admin Note: None", main_text)

        # Open More Options sub-menu
        cb_more = _make_callback(1, f"users:more:{uid}")
        await cb_user_more_options(cb_more, repos, settings)
        sub_kb = cb_more.message.edit_text.call_args.kwargs["reply_markup"]
        sub_cbs = [b.callback_data for r in sub_kb.inline_keyboard for b in r if b.callback_data]
        self.assertIn(f"users:view:{uid}", sub_cbs)  # « Back to User
        self.assertIn(f"users:bcred:{uid}:5", sub_cbs)
        self.assertIn(f"users:pday:{uid}:7", sub_cbs)
        self.assertIn(f"users:dm:{uid}", sub_cbs)
        self.assertIn(f"users:stream:{uid}", sub_cbs)
        self.assertIn(f"users:mute:{uid}:1", sub_cbs)
        self.assertIn(f"users:warn:{uid}", sub_cbs)
        self.assertIn(f"users:note:{uid}", sub_cbs)

        # 1. Bonus credits (+5, -10 floors at 0, custom FSM +12)
        cache = _MemCache()
        await cb_user_adjust_bonus_credits(_make_callback(1, f"users:bcred:{uid}:5"), repos, settings, cache=cache)
        self.assertEqual(user_state["bonus_credits"], 7)
        self.assertIn(f"user_cache:{uid}", cache.deleted)
        await cb_user_adjust_bonus_credits(_make_callback(1, f"users:bcred:{uid}:-50"), repos, settings, cache=cache)
        self.assertEqual(user_state["bonus_credits"], 0)
        msg_fsm = SimpleNamespace(text="+12", answer=AsyncMock())
        await handle_bonus_credits_input(msg_fsm, _FakeState({"target_uid": uid}), repos, settings, cache=cache)
        self.assertEqual(user_state["bonus_credits"], 12)

        # 2. Premium days (+7d)
        old_exp = prem_state["expires_at"]
        await cb_user_adjust_premium_days(_make_callback(1, f"users:pday:{uid}:7"), repos, settings, cache=cache)
        self.assertEqual((prem_state["expires_at"] - old_exp).days, 7)

        # 3. Direct Message (DM) + blocked error safety
        dm_msg = SimpleNamespace(text="Hello Karan!", answer=AsyncMock())
        await handle_user_dm_input(dm_msg, _FakeState({"target_uid": uid}), bot, repos, settings)
        self.assertIn("DM delivered", dm_msg.answer.call_args.args[0])
        bot.send_message = AsyncMock(side_effect=TelegramForbiddenError("blocked"))
        dm_msg2 = SimpleNamespace(text="Retry", answer=AsyncMock())
        await handle_user_dm_input(dm_msg2, _FakeState({"target_uid": uid}), bot, repos, settings)
        self.assertIn("blocked the bot", dm_msg2.answer.call_args.args[0])

        # 4. Stream Online OFF -> hides Watch Online button AND blocks cb_stream_online
        cache = _MemCache()
        await cb_user_toggle_stream_online(_make_callback(1, f"users:stream:{uid}"), repos, settings, cache=cache)
        self.assertFalse(user_state["stream_online_enabled"])
        self.assertIn(f"usrstream:{uid}", cache.deleted)

        doc = {
            "fingerprint": "fp_stream_lock",
            "title": "Demo",
            "file_name": "Demo.mkv",
            "channel_id": -100111,
            "message_id": 5,
            "file_id": "fid",
            "media_type": "video",
        }
        await send_file_to_pm(bot, user_id=uid, doc=doc, settings=settings, repos=repos, cache=cache)
        sent_kb = bot.copy_message.call_args.kwargs["reply_markup"]
        sent_texts = [b.text for r in sent_kb.inline_keyboard for b in r]
        self.assertFalse(any("Watch Online" in t for t in sent_texts))
        self.assertEqual(user_state["total_files_received"], 5)

        cb_stream = _make_callback(uid, "stream:fp_stream_lock")
        await cb_stream_online(cb_stream, repos, settings, is_admin=False)
        cb_stream.answer.assert_awaited_once_with("🔒 Online streaming is disabled for your account.", show_alert=False)

        # 5. Mute search (1h) blocks execute_search_screen, Unmute clears
        cache = _MemCache()
        await cb_user_mute_search(_make_callback(1, f"users:mute:{uid}:1"), repos, settings, cache=cache)
        self.assertIsNotNone(user_state["search_mute_until"])
        self.assertIn(f"usrmute:{uid}", cache.deleted)
        m_text, m_kb, _ = await execute_search_screen(
            user_id=uid,
            raw_query="Inception",
            repos=repos,
            cache=cache,
            premium=MagicMock(),
            settings=settings,
            t=_dummy_t,
            is_admin=False,
        )
        self.assertIn("Search Temporarily Muted", m_text)
        self.assertIsNone(m_kb)
        await cb_user_mute_search(_make_callback(1, f"users:mute:{uid}:0"), repos, settings, cache=cache)
        self.assertIsNone(user_state["search_mute_until"])

        # 6. Warnings 1/3 -> 2/3 -> 3/3 auto-block, then Reset Warns
        bot.send_message = AsyncMock()
        await cb_user_warn(_make_callback(1, f"users:warn:{uid}"), bot, repos, settings, cache=cache)
        self.assertEqual(user_state["warnings"], 1)
        self.assertFalse(user_state["is_blocked"])
        await cb_user_warn(_make_callback(1, f"users:warn:{uid}"), bot, repos, settings, cache=cache)
        await cb_user_warn(_make_callback(1, f"users:warn:{uid}"), bot, repos, settings, cache=cache)
        self.assertEqual(user_state["warnings"], 3)
        self.assertTrue(user_state["is_blocked"])
        await cb_user_reset_warnings(_make_callback(1, f"users:unwarn:{uid}"), repos, settings, cache=cache)
        self.assertEqual(user_state["warnings"], 0)

        # 7. Admin Note save + clear
        note_msg = SimpleNamespace(text="VIP reseller lead", answer=AsyncMock())
        await handle_admin_note_input(note_msg, _FakeState({"target_uid": uid}), repos, settings, cache=cache)
        self.assertEqual(user_state["admin_note"], "VIP reseller lead")
        await cb_user_note_clear(_make_callback(1, f"users:noteclear:{uid}"), repos, settings, cache=cache)
        self.assertEqual(user_state["admin_note"], "")


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
