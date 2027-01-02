# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Tests for Admin Panel User Management controls and the VIP User (is_vip) system."""

from __future__ import annotations

import asyncio
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from database.repositories import DatabaseRepositories
from handlers.admin.users import (
    _render_user_detail,
    cb_user_block,
    cb_user_remove_trial,
    cb_user_reset_credits,
    cb_user_toggle_vip,
    cb_user_unblock,
    cb_user_unpremium,
)
from handlers.user.account import _build_account_text
from handlers.user.search import (
    _enforce_vip_button_lock,
    _execute_search_results,
    cb_send_file,
    handle_file_delivery_callback,
)
from handlers.user.stream import cb_file_more_toggle
from keyboards.admin_kb import user_detail_keyboard
from keyboards.user_kb import file_delivery_keyboard
from services.file_delivery import build_file_caption
from utils.vip import (
    VIP_HEADER_BOX,
    VIP_LOCK_ALERT,
    VIP_WATCH_LABEL,
    is_user_vip,
    schedule_vip_group_reaction,
    wrap_vip_royal_ui,
)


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


def _dummy_t(key: str, default: str | None = None, **kwargs) -> str:
    if default is not None:
        try:
            return default.format(**kwargs)
        except Exception:
            return default
    return f"{key}:{kwargs}" if kwargs else key


def _make_settings() -> SimpleNamespace:
    return SimpleNamespace(
        owner_id=1,
        all_admin_ids=(1, 2),
        admin_ids=(2,),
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
        search_cache_ttl_seconds=60,
        results_per_page=8,
        tmdb_enabled=False,
        funny_dubed="",
    )


def _make_callback(user_id: int, data: str, chat_type: str = "private") -> SimpleNamespace:
    msg = SimpleNamespace(
        chat=SimpleNamespace(id=-100123 if chat_type != "private" else user_id, type=chat_type),
        message_id=50,
        text="details",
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
        from_user=SimpleNamespace(id=user_id, first_name="Test", username="tester", is_bot=False),
        message=msg,
        answer=AsyncMock(),
    )


class TestVipAndAdminActions(unittest.IsolatedAsyncioTestCase):
    async def test_upsert_user_defaults_is_vip_false_and_backward_compatible(self) -> None:
        captured: dict[str, object] = {}
        users_col = MagicMock()

        async def _find_one_and_update(filt, update, upsert=False, return_document=None):
            captured["update"] = update
            return {"user_id": 100, "first_name": "Old"}

        users_col.find_one_and_update = AsyncMock(side_effect=_find_one_and_update)
        db = {"users": users_col}
        repos = DatabaseRepositories(db)  # type: ignore[arg-type]

        await repos.upsert_user(user_id=100, first_name="Old")
        set_on_insert = captured["update"]["$setOnInsert"]  # type: ignore[index]
        self.assertIs(set_on_insert.get("is_vip"), False)

        # Legacy doc missing is_vip -> False
        users_col.find_one = AsyncMock(return_value={"user_id": 100, "first_name": "Legacy"})
        self.assertFalse(await repos.is_vip_user(100))
        self.assertFalse(await is_user_vip(repos, 100))

    async def test_user_detail_keyboard_has_all_five_action_buttons(self) -> None:
        kb = user_detail_keyboard(42, is_blocked=False, protected=False, is_vip=False)
        callbacks = [btn.callback_data for row in kb.inline_keyboard for btn in row if btn.callback_data]
        texts = [btn.text for row in kb.inline_keyboard for btn in row]

        self.assertIn("users:block:42", callbacks)
        self.assertIn("users:resetcred:42", callbacks)
        self.assertIn("users:unprem:42", callbacks)
        self.assertIn("users:rmtrial:42", callbacks)
        self.assertIn("users:vip:42", callbacks)
        self.assertTrue(any("Mark VIP" in t for t in texts))

        kb_vip_blocked = user_detail_keyboard(42, is_blocked=True, protected=False, is_vip=True)
        cbs2 = [btn.callback_data for row in kb_vip_blocked.inline_keyboard for btn in row if btn.callback_data]
        texts2 = [btn.text for row in kb_vip_blocked.inline_keyboard for btn in row]
        self.assertIn("users:unblock:42", cbs2)
        self.assertTrue(any("Remove VIP" in t for t in texts2))

    async def test_admin_user_actions_update_db_and_invalidate_caches(self) -> None:
        uid = 555
        state = {
            "user": {
                "user_id": uid,
                "first_name": "Rajesh",
                "username": "rajesh",
                "language": "en",
                "is_blocked": False,
                "is_banned": False,
                "is_vip": False,
                "extra_searches": 12,
                "bonus_credits": 5,
                "daily_searches": 9,
                "total_searches": 40,
                "trial_active": True,
                "trial_expires_at": datetime.now(timezone.utc) + timedelta(days=1),
                "joined_at": datetime.now(timezone.utc),
                "last_active_at": datetime.now(timezone.utc),
            },
            "prem": {"user_id": uid, "active": True, "expires_at": datetime.now(timezone.utc) + timedelta(days=7)},
        }

        repos = MagicMock()
        repos.get_user = AsyncMock(side_effect=lambda _u: dict(state["user"]))
        repos.get_premium = AsyncMock(side_effect=lambda _u: state["prem"])
        repos.get_user_trial = AsyncMock(
            side_effect=lambda _u: {
                "trial_active": state["user"]["trial_active"],
                "trial_expires_at": state["user"]["trial_expires_at"],
            }
        )
        repos.is_admin = AsyncMock(return_value=False)
        repos.log_activity = AsyncMock()

        async def _block(_u, reason="", blocked_by=0):
            state["user"]["is_blocked"] = True
            state["user"]["is_banned"] = True
            return True

        async def _unblock(_u):
            state["user"]["is_blocked"] = False
            state["user"]["is_banned"] = False
            return True

        async def _reset_cred(_u, date_key=None):
            state["user"]["extra_searches"] = 0
            state["user"]["bonus_credits"] = 0
            state["user"]["daily_searches"] = 0

        async def _revoke_prem(_u):
            had = state["prem"] is not None
            state["prem"] = None
            return had

        async def _rm_trial(_u):
            state["user"]["trial_active"] = False
            state["user"]["trial_expires_at"] = None
            return True

        async def _set_vip(_u, val):
            state["user"]["is_vip"] = bool(val)
            return True

        repos.block_user = AsyncMock(side_effect=_block)
        repos.unblock_user = AsyncMock(side_effect=_unblock)
        repos.reset_user_credits = AsyncMock(side_effect=_reset_cred)
        repos.revoke_premium = AsyncMock(side_effect=_revoke_prem)
        repos.remove_user_trial = AsyncMock(side_effect=_rm_trial)
        repos.set_user_vip = AsyncMock(side_effect=_set_vip)

        settings = _make_settings()
        bot = MagicMock()

        for fn, data, assert_fn in [
            (cb_user_block, f"users:block:{uid}", lambda: self.assertTrue(state["user"]["is_blocked"])),
            (cb_user_unblock, f"users:unblock:{uid}", lambda: self.assertFalse(state["user"]["is_blocked"])),
            (
                cb_user_reset_credits,
                f"users:resetcred:{uid}",
                lambda: (
                    self.assertEqual(state["user"]["extra_searches"], 0),
                    self.assertEqual(state["user"]["bonus_credits"], 0),
                    self.assertEqual(state["user"]["daily_searches"], 0),
                ),
            ),
            (cb_user_unpremium, f"users:unprem:{uid}", lambda: self.assertIsNone(state["prem"])),
            (cb_user_remove_trial, f"users:rmtrial:{uid}", lambda: self.assertFalse(state["user"]["trial_active"])),
            (cb_user_toggle_vip, f"users:vip:{uid}", lambda: self.assertTrue(state["user"]["is_vip"])),
            (cb_user_toggle_vip, f"users:vip:{uid}", lambda: self.assertFalse(state["user"]["is_vip"])),
        ]:
            cache = _MemCache()
            cb = _make_callback(1, data)
            await fn(cb, bot, repos, settings, cache=cache, log_channel=None)
            assert_fn()
            self.assertIn(f"usrblk:{uid}", cache.deleted)
            self.assertIn(f"user_cache:{uid}", cache.deleted)
            self.assertIn(f"quota_cache:{uid}", cache.deleted)
            self.assertIn(f"premium_status_cache:{uid}", cache.deleted)

        state["user"]["is_vip"] = True
        detail_text, _ = await _render_user_detail(uid, repos, settings)
        self.assertIn("👑 VIP USER", detail_text)
        self.assertIn("Trial Status", detail_text)
        self.assertIn("Extra / Redeem Credits", detail_text)

    async def test_vip_royal_ui_across_caption_profile_search_and_more_toggle(self) -> None:
        doc = {
            "title": "Inception",
            "year": 2010,
            "quality": "1080p",
            "languages": ["english", "hindi"],
            "file_name": "Inception.2010.1080p.mkv",
            "fingerprint": "abc123def456",
        }
        vip_cap = build_file_caption(doc, auto_delete_minutes=3, is_vip=True)
        self.assertIn(VIP_HEADER_BOX, vip_cap)
        self.assertIn("<blockquote>", vip_cap)

        normal_cap = build_file_caption(doc, auto_delete_minutes=3, is_vip=False)
        self.assertNotIn(VIP_HEADER_BOX, normal_cap)

        kb = file_delivery_keyboard(
            stream_callback="stream:abc123",
            update_channel="https://t.me/upd",
            file_token="abc123",
            is_vip=True,
        )
        self.assertEqual(kb.inline_keyboard[0][0].text, VIP_WATCH_LABEL)

        # Profile UI
        repos = MagicMock()
        repos.get_user = AsyncMock(return_value={"user_id": 77, "is_vip": True})
        repos.get_setting = AsyncMock(return_value={})
        premium = MagicMock()
        premium._repos = repos
        premium.get_user_tier_info = AsyncMock(
            return_value={
                "tier": "free",
                "is_trial": False,
                "used_today": 1,
                "daily_limit": 10,
                "remaining": 9,
                "extra_searches": 0,
                "is_premium": False,
            }
        )
        prof_text = await _build_account_text(77, "Aarav", "aarav", "en", premium, t=_dummy_t)
        self.assertIn(VIP_HEADER_BOX, prof_text)
        self.assertIn("<blockquote>", prof_text)

        # Search results header + qtok vip_owner_id binding
        repos.record_search = AsyncMock()
        repos.search_files = AsyncMock(
            return_value=[
                {
                    "fingerprint": "fp99999999",
                    "title": "Inception",
                    "file_name": "Inception.1080p.mkv",
                    "quality": "1080p",
                    "year": 2010,
                    "languages": ["english"],
                    "file_size": 1024,
                }
            ]
        )
        cache = _MemCache()
        text, _srch_kb, _poster = await _execute_search_results(
            user_id=77,
            query="Inception",
            repos=repos,
            cache=cache,
            premium=premium,
            settings=_make_settings(),
            tmdb=MagicMock(),
            t=_dummy_t,
            is_admin=False,
            is_group=True,
            quality_override="all",
            language_override=None,
            year_override=None,
            active_filter_kind="",
            page=1,
            count_quota=True,
            quota_already_counted=False,
            session_token="tokvip",
            bot=None,
            ai_support=None,
            flags={"fuzzy_search_enabled": False},
        )
        self.assertIn(VIP_HEADER_BOX, text)
        self.assertIn("<blockquote>", text)
        qtok_entries = [v for k, v in cache.store.items() if k.startswith("qtok:")]
        self.assertTrue(qtok_entries)
        self.assertTrue(qtok_entries[0]["vip_only"])  # type: ignore[index]
        self.assertEqual(qtok_entries[0]["vip_owner_id"], 77)  # type: ignore[index]

        # More/Back toggle preserves VIP Watch Online label
        cb_more = _make_callback(77, "fmore:open:abc123")
        cb_more.message.reply_markup = kb
        await cb_file_more_toggle(cb_more, repos, _make_settings(), t=_dummy_t)
        edited_kb = cb_more.message.edit_reply_markup.call_args.kwargs["reply_markup"]
        self.assertEqual(edited_kb.inline_keyboard[0][0].text, VIP_WATCH_LABEL)

        # Wrap helper sanity
        self.assertIn(VIP_HEADER_BOX, wrap_vip_royal_ui("Hello VIP"))

    async def test_vip_only_button_lock_blocks_non_owner_non_admin(self) -> None:
        cache = _MemCache()
        await cache.set_json(
            "qtok:viptok",
            {"query": "Inception", "quality": "all", "lang": "", "year": None, "vip_only": True, "vip_owner_id": 77},
        )
        repos = MagicMock()
        repos.get_file_by_fingerprint = AsyncMock(return_value={"fingerprint": "fp1", "title": "Inception"})
        bot = MagicMock()
        premium = MagicMock()
        settings = _make_settings()

        # Non-VIP / different user blocked in cb_send_file before DB lookup
        cb_other = _make_callback(999, "file:fp1:viptok", chat_type="supergroup")
        await cb_send_file(cb_other, bot, settings, repos, cache, premium, t=_dummy_t, is_admin=False)
        cb_other.answer.assert_awaited_once_with(VIP_LOCK_ALERT, show_alert=False)
        repos.get_file_by_fingerprint.assert_not_awaited()

        # Non-VIP blocked in handle_file_delivery_callback too
        cb_other2 = _make_callback(888, "file:fp1:viptok", chat_type="supergroup")
        await handle_file_delivery_callback(
            cb_other2,
            bot=bot,
            settings=settings,
            repos=repos,
            cache=cache,
            premium=premium,
            doc={"fingerprint": "fp1"},
            t=_dummy_t,
            q_token="viptok",
            is_admin=False,
        )
        cb_other2.answer.assert_awaited_once_with(VIP_LOCK_ALERT, show_alert=False)

        # Owner VIP user and Admin are allowed
        stored = await cache.get_json("qtok:viptok")
        self.assertTrue(await _enforce_vip_button_lock(_make_callback(77, "x"), stored=stored, is_admin=False))
        self.assertTrue(await _enforce_vip_button_lock(_make_callback(1, "x"), stored=stored, is_admin=True))

    async def test_vip_group_reaction_is_non_blocking_and_safe_on_error(self) -> None:
        bot = MagicMock()
        bot.set_message_reaction = AsyncMock(side_effect=[RuntimeError("bad emoji"), None])
        task = schedule_vip_group_reaction(bot, -100999, 123)
        self.assertIsNotNone(task)
        assert task is not None
        await asyncio.wait_for(task, timeout=2.0)
        self.assertEqual(bot.set_message_reaction.await_count, 2)
        first_item = bot.set_message_reaction.await_args_list[0].kwargs["reaction"][0]
        second_item = bot.set_message_reaction.await_args_list[1].kwargs["reaction"][0]
        first_emoji = first_item["emoji"] if isinstance(first_item, dict) else first_item.emoji
        second_emoji = second_item["emoji"] if isinstance(second_item, dict) else second_item.emoji
        self.assertEqual(first_emoji, "👑")
        self.assertEqual(second_emoji, "🔥")


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
