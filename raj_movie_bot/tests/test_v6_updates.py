# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for 3-min audio auto-delete, Protect Content toggle, neon dev photo, and 5 rotating /start posters."""

from __future__ import annotations

import asyncio
import hashlib
import pathlib
import types
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import branding
from keyboards.admin_kb import admin_settings_keyboard
from services.auto_delete import (
    AUDIO_AUTO_DELETE_SECONDS,
    _PENDING_EPHEMERAL_KEYS,
    schedule_ephemeral_delete,
)
from utils.content_protect import (
    apply_protect_content,
    get_protect_content_enabled,
    set_protect_content_enabled,
    sync_protect_content_enabled,
)

BOT_ROOT = pathlib.Path(__file__).resolve().parent.parent
ATTACH_ROOT = BOT_ROOT.parent / "public" / "assets" / "aistudio"


def _sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---


class TestV6Updates(unittest.TestCase):
    def tearDown(self) -> None:
        set_protect_content_enabled(False)
        _PENDING_EPHEMERAL_KEYS.clear()

    def test_audio_auto_delete_180s_dedup_and_safe_errors(self) -> None:
        self.assertEqual(AUDIO_AUTO_DELETE_SECONDS, 180)

        async def _run() -> None:
            bot_ok = MagicMock(delete_message=AsyncMock())
            with patch("services.auto_delete.asyncio.sleep", new=AsyncMock()) as sleep_mock:
                t1 = schedule_ephemeral_delete(bot_ok, 1001, 55, delay_seconds=AUDIO_AUTO_DELETE_SECONDS)
                t2 = schedule_ephemeral_delete(bot_ok, 1001, 55, delay_seconds=AUDIO_AUTO_DELETE_SECONDS)
                self.assertIsNotNone(t1)
                self.assertIsNone(t2)  # deduplicated
                await t1  # type: ignore[misc]
                sleep_mock.assert_awaited_once_with(180.0)
                bot_ok.delete_message.assert_awaited_once_with(chat_id=1001, message_id=55)

            # Already-deleted / error must be safely ignored
            bot_err = MagicMock(delete_message=AsyncMock(side_effect=RuntimeError("message to delete not found")))
            with patch("services.auto_delete.asyncio.sleep", new=AsyncMock()):
                t_err = schedule_ephemeral_delete(bot_err, 1002, 77, delay_seconds=1)
                self.assertIsNotNone(t_err)
                await t_err  # type: ignore[misc]
            self.assertNotIn((1002, 77), _PENDING_EPHEMERAL_KEYS)

        asyncio.run(_run())

    def test_protect_content_helper_and_settings_toggle(self) -> None:
        from handlers.admin.settings import cb_toggle_flag

        kb_off = admin_settings_keyboard(
            maintenance_mode=False,
            force_sub_enabled=False,
            fuzzy_enabled=True,
            protect_content=False,
        )
        btns_off = {b.callback_data: b.text for row in kb_off.inline_keyboard for b in row}
        self.assertEqual(btns_off.get("admin:toggle:protect_content"), "🔓 Protect Content: OFF")

        kb_on = admin_settings_keyboard(
            maintenance_mode=False,
            force_sub_enabled=False,
            fuzzy_enabled=True,
            protect_content=True,
        )
        btns_on = {b.callback_data: b.text for row in kb_on.inline_keyboard for b in row}
        self.assertEqual(btns_on.get("admin:toggle:protect_content"), "🔒 Protect Content: ON")

        class _FakeMethod:
            model_fields = {"chat_id": None, "text": None, "protect_content": None}

            def __init__(self, protect_content=None) -> None:
                self.protect_content = protect_content

            def model_copy(self, update=None):
                return _FakeMethod(**(update or {}))

        class _UnsupportedMethod:
            model_fields = {"chat_id": None, "action": None}

        m = _FakeMethod()
        self.assertIsNone(apply_protect_content(m, enabled=False).protect_content)
        self.assertTrue(apply_protect_content(m, enabled=True).protect_content)
        u = _UnsupportedMethod()
        self.assertIs(apply_protect_content(u, enabled=True), u)

        class _FakeRepos:
            def __init__(self) -> None:
                self.flags = {"protect_content": False}

            async def get_setting(self, key: str, default=None):
                return dict(self.flags) if key == "runtime_flags" else (default or {})

            async def update_setting_field(self, key: str, field: str, val) -> None:
                if key == "runtime_flags":
                    self.flags[field] = val

            async def log_activity(self, *args, **kwargs) -> None:
                pass

        class _FakeCache:
            def __init__(self) -> None:
                self.store: dict[str, object] = {"runtime_flags": {"protect_content": False}}

            async def get_json(self, key: str):
                return self.store.get(key)

            async def set_json(self, key: str, val, ttl: int = 60) -> None:
                self.store[key] = val

            async def delete(self, key: str) -> None:
                self.store.pop(key, None)

        async def _run() -> None:
            repos = _FakeRepos()
            cache = _FakeCache()
            cb = types.SimpleNamespace(
                data="admin:toggle:protect_content",
                from_user=types.SimpleNamespace(id=1),
                answer=AsyncMock(),
            )
            with patch("handlers.admin.settings.safe_edit_callback", new=AsyncMock()):
                await cb_toggle_flag(cb, MagicMock(), repos, cache=cache)  # type: ignore[arg-type]
            self.assertTrue(get_protect_content_enabled())
            self.assertTrue(repos.flags["protect_content"])
            self.assertNotIn("runtime_flags", cache.store)

            # Simulate restart sync from MongoDB
            set_protect_content_enabled(False)
            synced = await sync_protect_content_enabled(repos, cache)
            self.assertTrue(synced)
            self.assertTrue(get_protect_content_enabled())

        asyncio.run(_run())

    def test_neon_developer_photo_and_five_rotating_start_posters(self) -> None:
        dev_path = branding.DEVELOPER_PHOTO_PATH
        self.assertTrue(dev_path.is_file())
        self.assertEqual(dev_path.read_bytes()[:3], b"\xff\xd8\xff")
        neon_src = ATTACH_ROOT / "1798728237407_2_cc21c626.jpg"
        if neon_src.is_file():
            self.assertEqual(_sha256(dev_path), _sha256(neon_src))

        banners = branding.list_local_banner_paths()
        self.assertEqual(len(banners), 5)
        seen_hashes: set[str] = set()
        for idx, banner_path in enumerate(banners, start=1):
            self.assertEqual(banner_path.name, f"banner_{idx}.jpg")
            data = banner_path.read_bytes()
            self.assertEqual(data[:3], b"\xff\xd8\xff")
            self.assertLess(len(data), 1_000_000, f"{banner_path.name} must be < 1 MB")
            digest = hashlib.sha256(data).hexdigest()
            self.assertNotIn(digest, seen_hashes, f"Duplicate banner image at {banner_path.name}")
            seen_hashes.add(digest)

        # Back-to-back rotation never repeats the previous banner index
        last_idx: int | None = None
        for _ in range(30):
            chosen_idx, _ = branding.select_rotating_banner(banners, last_idx)
            self.assertNotEqual(chosen_idx, last_idx)
            last_idx = chosen_idx


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
