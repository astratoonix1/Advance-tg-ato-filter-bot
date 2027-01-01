# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for /start GIF toggle (rajdev.mp4), 5s intro removal & non-blocking command reactions."""

from __future__ import annotations

import asyncio
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_features_v5  # noqa: F401, E402

from branding import START_VIDEO_PATH  # noqa: E402
from config import load_settings  # noqa: E402
from handlers.user import start as start_mod  # noqa: E402
from handlers.user.start import (  # noqa: E402
    _START_VIDEO_FILE_ID_CACHE,
    clear_start_video_cache,
    cmd_start,
)
from middlewares.command_reaction import (  # noqa: E402
    COMMAND_REACTION_EMOJIS,
    CommandReactionMiddleware,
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


def _dummy_t(key: str, default: str = "", **kwargs):
    text = default or key
    try:
        return text.format(**kwargs)
    except Exception:
        return text


def _make_settings(*, gif_enabled: bool = False, start_video_url: str = "") -> SimpleNamespace:
    return SimpleNamespace(
        bot_name="Advance Auto-Filter Bot",
        banner_urls=(),
        banner_url="",
        gif_enabled=gif_enabled,
        start_video_url=start_video_url,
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


class TestStartVideoToggleAndReactions(unittest.TestCase):
    def setUp(self) -> None:
        clear_start_video_cache()

    def test_5s_temp_intro_removed_and_rajdev_video_bundled(self) -> None:
        self.assertFalse(hasattr(start_mod, "_send_and_delete_welcome_intro"))
        self.assertFalse(hasattr(start_mod, "WELCOME_INTRO_SECONDS"))
        start_src = (ROOT / "handlers" / "user" / "start.py").read_text(encoding="utf-8")
        self.assertNotIn("_send_and_delete_welcome_intro", start_src)
        self.assertNotIn("asyncio.sleep", start_src)
        self.assertEqual(START_VIDEO_PATH.name, "rajdev.mp4")
        self.assertTrue(START_VIDEO_PATH.is_file())
        self.assertGreater(START_VIDEO_PATH.stat().st_size, 0)

    def test_gif_env_var_parsing_defaults_false_and_accepts_truthy_values(self) -> None:
        base_env = {
            "BOT_TOKEN": "123456:ABCDEF_fake_token",
            "OWNER_ID": "100",
            "MONGO_URI": "mongodb://localhost:27017",
        }
        with patch.dict(os.environ, base_env, clear=False):
            os.environ.pop("GIF", None)
            os.environ.pop("START_VIDEO_URL", None)
            self.assertFalse(load_settings(validate=False).gif_enabled)

        for truthy in ("true", "TRUE", "True", "1", "yes", "YES"):
            with patch.dict(os.environ, {**base_env, "GIF": truthy, "START_VIDEO_URL": "https://cdn.example/rajdev.mp4"}, clear=False):
                s = load_settings(validate=False)
                self.assertTrue(s.gif_enabled, f"Expected GIF={truthy!r} -> True")
                self.assertEqual(s.start_video_url, "https://cdn.example/rajdev.mp4")

        for falsy in ("false", "0", "no", ""):
            with patch.dict(os.environ, {**base_env, "GIF": falsy}, clear=False):
                self.assertFalse(load_settings(validate=False).gif_enabled, f"Expected GIF={falsy!r} -> False")

    def test_gif_true_sends_video_with_caption_caches_file_id_and_refreshes_on_stale(self) -> None:
        async def _run() -> None:
            repos = SimpleNamespace(get_setting=AsyncMock(return_value={}))
            sent_1 = SimpleNamespace(
                chat=SimpleNamespace(id=111),
                message_id=501,
                animation=SimpleNamespace(file_id="cached_rajdev_vid_1"),
            )
            msg1 = SimpleNamespace(
                text="/start",
                from_user=SimpleNamespace(id=111, first_name="Raj"),
                answer_animation=AsyncMock(return_value=sent_1),
                answer_video=AsyncMock(),
                answer_photo=AsyncMock(),
                answer=AsyncMock(),
            )
            with patch("handlers.user.start.schedule_object_delete"):
                await cmd_start(
                    message=msg1,
                    bot=MagicMock(),
                    settings=_make_settings(gif_enabled=True),
                    repos=repos,
                    db_manager=MagicMock(),
                    cache=_MemCache(),
                    premium=SimpleNamespace(),
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                )
            msg1.answer_animation.assert_awaited_once()
            msg1.answer_photo.assert_not_awaited()
            first_kwargs = msg1.answer_animation.call_args.kwargs
            self.assertIn("FSInputFile", type(first_kwargs["animation"]).__name__)
            self.assertIn("𝐉𝐀𝐈 𝐒𝐇𝐑𝐈 𝐑𝐀𝐌", first_kwargs["caption"])
            self.assertIsNotNone(first_kwargs["reply_markup"])
            cache_key = str(START_VIDEO_PATH.resolve())
            self.assertEqual(_START_VIDEO_FILE_ID_CACHE[cache_key], "cached_rajdev_vid_1")

            # Second /start reuses cached Telegram file_id (no disk re-upload)
            sent_2 = SimpleNamespace(
                chat=SimpleNamespace(id=111),
                message_id=502,
                animation=SimpleNamespace(file_id="cached_rajdev_vid_1"),
            )
            msg2 = SimpleNamespace(
                text="/start",
                from_user=SimpleNamespace(id=111, first_name="Raj"),
                answer_animation=AsyncMock(return_value=sent_2),
                answer_video=AsyncMock(),
                answer_photo=AsyncMock(),
                answer=AsyncMock(),
            )
            with patch("handlers.user.start.schedule_object_delete"):
                await cmd_start(
                    message=msg2,
                    bot=MagicMock(),
                    settings=_make_settings(gif_enabled=True),
                    repos=repos,
                    db_manager=MagicMock(),
                    cache=_MemCache(),
                    premium=SimpleNamespace(),
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                )
            self.assertEqual(msg2.answer_animation.call_args.kwargs["animation"], "cached_rajdev_vid_1")

            # Expired/stale cached file_id automatically refreshes with fresh FSInputFile
            _START_VIDEO_FILE_ID_CACHE[cache_key] = "stale_expired_fid"
            sent_3 = SimpleNamespace(
                chat=SimpleNamespace(id=222),
                message_id=503,
                video=SimpleNamespace(file_id="fresh_vid_id_2"),
            )
            msg3 = SimpleNamespace(
                text="/start",
                from_user=SimpleNamespace(id=222, first_name="New"),
                answer_animation=AsyncMock(side_effect=RuntimeError("animation rejected")),
                answer_video=AsyncMock(side_effect=[RuntimeError("wrong file_id"), sent_3]),
                answer_photo=AsyncMock(),
                answer=AsyncMock(),
            )
            with patch("handlers.user.start.schedule_object_delete"):
                await cmd_start(
                    message=msg3,
                    bot=MagicMock(),
                    settings=_make_settings(gif_enabled=True),
                    repos=repos,
                    db_manager=MagicMock(),
                    cache=_MemCache(),
                    premium=SimpleNamespace(),
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                )
            self.assertEqual(_START_VIDEO_FILE_ID_CACHE[cache_key], "fresh_vid_id_2")
            self.assertIn("FSInputFile", type(msg3.answer_video.call_args_list[-1].kwargs["video"]).__name__)
            msg3.answer_photo.assert_not_awaited()

        asyncio.run(_run())

    def test_gif_false_keeps_existing_5_rotating_photos(self) -> None:
        async def _run() -> None:
            repos = SimpleNamespace(get_setting=AsyncMock(return_value={}))
            sent_photo = SimpleNamespace(chat=SimpleNamespace(id=333), message_id=601)
            msg = SimpleNamespace(
                text="/start",
                from_user=SimpleNamespace(id=333, first_name="PhotoUser"),
                answer_animation=AsyncMock(),
                answer_video=AsyncMock(),
                answer_photo=AsyncMock(return_value=sent_photo),
                answer=AsyncMock(),
            )
            with patch("handlers.user.start.schedule_object_delete"):
                await cmd_start(
                    message=msg,
                    bot=MagicMock(),
                    settings=_make_settings(gif_enabled=False),
                    repos=repos,
                    db_manager=MagicMock(),
                    cache=_MemCache(),
                    premium=SimpleNamespace(),
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                )
            msg.answer_animation.assert_not_awaited()
            msg.answer_video.assert_not_awaited()
            msg.answer_photo.assert_awaited_once()

        asyncio.run(_run())

    def test_command_reaction_middleware_is_non_blocking_and_ignores_errors(self) -> None:
        async def _run() -> None:
            mw = CommandReactionMiddleware()
            events: list[str] = []

            async def _slow_react(**kwargs):
                await asyncio.sleep(0.05)
                events.append("reacted")

            bot = MagicMock(set_message_reaction=AsyncMock(side_effect=_slow_react))
            handler = AsyncMock(side_effect=lambda e, d: events.append("handler") or "ok")

            for cmd_text in ("/start", "/search Avatar", "/plans", "/profile", "/help"):
                events.clear()
                cmd_msg = SimpleNamespace(
                    text=cmd_text,
                    chat=SimpleNamespace(id=-100555, type="supergroup"),
                    message_id=77,
                    bot=bot,
                )
                res = await mw(handler, cmd_msg, {"bot": bot})
                self.assertEqual(res, "ok")
                # Handler finishes BEFORE the slow reaction completes (non-blocking background task!)
                self.assertEqual(events[0], "handler")
                await asyncio.sleep(0.08)
                self.assertIn("reacted", events)
                chosen_reaction = bot.set_message_reaction.call_args.kwargs["reaction"][0]
                emoji = getattr(chosen_reaction, "emoji", None) or chosen_reaction.get("emoji")
                self.assertIn(emoji, COMMAND_REACTION_EMOJIS)

            # Plain text (non-command) does NOT trigger command reaction middleware
            bot_plain = MagicMock(set_message_reaction=AsyncMock())
            plain_msg = SimpleNamespace(
                text="Avatar 2009",
                chat=SimpleNamespace(id=99, type="private"),
                message_id=88,
                bot=bot_plain,
            )
            await mw(handler, plain_msg, {"bot": bot_plain})
            await asyncio.sleep(0.02)
            bot_plain.set_message_reaction.assert_not_awaited()

            # Reaction failure (e.g., disabled in group) never crashes or blocks handler
            bot_fail = MagicMock(set_message_reaction=AsyncMock(side_effect=RuntimeError("reactions disabled")))
            fail_msg = SimpleNamespace(
                text="/start",
                chat=SimpleNamespace(id=-100999, type="supergroup"),
                message_id=99,
                bot=bot_fail,
            )
            res_fail = await mw(AsyncMock(return_value="safe"), fail_msg, {"bot": bot_fail})
            self.assertEqual(res_fail, "safe")
            await asyncio.sleep(0.02)

            bot_py = (ROOT / "bot.py").read_text(encoding="utf-8")
            self.assertIn("dp.message.outer_middleware(cmd_reaction_mw)", bot_py)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
