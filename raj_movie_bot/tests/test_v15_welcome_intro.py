# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for local-file 5-second Welcome Intro on normal /start (skipped on deep-links)."""

from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from branding import WELCOME_GIF_PATH, resolve_welcome_intro_path
from handlers.user.start import (
    WELCOME_INTRO_SECONDS,
    _WELCOME_INTRO_FILE_ID_CACHE,
    clear_welcome_intro_cache,
    cmd_start,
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


def _make_settings() -> SimpleNamespace:
    return SimpleNamespace(
        bot_name="Advance Auto-Filter Bot",
        banner_urls=(),
        banner_url="",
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


class TestWelcomeIntro(unittest.TestCase):
    def setUp(self) -> None:
        clear_welcome_intro_cache()

    def test_bundled_welcome_gif_exists_and_resolves_first(self) -> None:
        self.assertTrue(WELCOME_GIF_PATH.is_file())
        self.assertGreater(WELCOME_GIF_PATH.stat().st_size, 0)
        resolved = resolve_welcome_intro_path()
        self.assertEqual(resolved, WELCOME_GIF_PATH)
        self.assertEqual(WELCOME_INTRO_SECONDS, 5.0)

    def test_normal_start_sends_local_gif_waits_5s_deletes_then_menu(self) -> None:
        async def _run() -> None:
            events: list[str] = []
            intro_msg = SimpleNamespace(
                animation=SimpleNamespace(file_id="cached_gif_id_1"),
                delete=AsyncMock(side_effect=lambda: events.append("delete")),
            )

            async def _fake_answer_anim(**kwargs):
                events.append(f"send_anim:{type(kwargs['animation']).__name__}")
                return intro_msg

            async def _fake_sleep(secs: float):
                events.append(f"sleep:{secs}")

            repos = SimpleNamespace(get_setting=AsyncMock(return_value={}))
            msg = SimpleNamespace(
                text="/start",
                from_user=SimpleNamespace(id=111, first_name="Raj"),
                answer_animation=AsyncMock(side_effect=_fake_answer_anim),
                answer_photo=AsyncMock(side_effect=lambda **kw: events.append("menu")),
                answer=AsyncMock(side_effect=lambda *a, **kw: events.append("menu")),
            )

            with patch("handlers.user.start.asyncio.sleep", side_effect=_fake_sleep):
                await cmd_start(
                    message=msg,
                    bot=MagicMock(),
                    settings=_make_settings(),
                    repos=repos,
                    db_manager=MagicMock(),
                    cache=_MemCache(),
                    premium=SimpleNamespace(),
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                )

            self.assertIn("FSInputFile", events[0])
            self.assertEqual(events[1:4], ["sleep:5.0", "delete", "menu"])
            self.assertEqual(_WELCOME_INTRO_FILE_ID_CACHE[str(WELCOME_GIF_PATH.resolve())], "cached_gif_id_1")

        asyncio.run(_run())

    def test_stale_cached_file_id_reuploads_local_file_and_ignores_delete_error(self) -> None:
        async def _run() -> None:
            cache_key = str(WELCOME_GIF_PATH.resolve())
            _WELCOME_INTRO_FILE_ID_CACHE[cache_key] = "stale_old_bot_token_id"

            intro_msg = SimpleNamespace(
                animation=SimpleNamespace(file_id="fresh_gif_id_2"),
                delete=AsyncMock(side_effect=RuntimeError("message already deleted")),
            )
            msg = SimpleNamespace(
                text="/start",
                from_user=SimpleNamespace(id=222, first_name="Test"),
                answer_animation=AsyncMock(side_effect=[RuntimeError("wrong file identifier"), intro_msg]),
                answer_photo=AsyncMock(),
                answer=AsyncMock(),
            )
            repos = SimpleNamespace(get_setting=AsyncMock(return_value={}))
            with patch("handlers.user.start.asyncio.sleep", new_callable=AsyncMock):
                await cmd_start(
                    message=msg,
                    bot=MagicMock(),
                    settings=_make_settings(),
                    repos=repos,
                    db_manager=MagicMock(),
                    cache=_MemCache(),
                    premium=SimpleNamespace(),
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                )
            self.assertEqual(msg.answer_animation.await_count, 2)
            # Second call fell back to local FSInputFile
            second_arg = msg.answer_animation.call_args_list[1].kwargs["animation"]
            self.assertIn("FSInputFile", type(second_arg).__name__)
            self.assertEqual(_WELCOME_INTRO_FILE_ID_CACHE[cache_key], "fresh_gif_id_2")
            # Menu still sent even though delete raised
            self.assertTrue(msg.answer_photo.await_count >= 1 or msg.answer.await_count >= 1)

        asyncio.run(_run())

    def test_deeplinks_skip_welcome_intro(self) -> None:
        async def _run() -> None:
            doc = {"fingerprint": "abc123", "title": "Dune", "channel_id": -1001, "message_id": 5}
            repos = SimpleNamespace(
                get_setting=AsyncMock(return_value={}),
                get_file_by_fingerprint=AsyncMock(return_value=doc),
                get_update_post_by_movie_key=AsyncMock(return_value=None),
                get_update_post_by_token=AsyncMock(return_value=None),
                search_files=AsyncMock(return_value=[]),
                list_all_file_titles=AsyncMock(return_value=[]),
                record_search=AsyncMock(),
                db={"files": SimpleNamespace(find_one=AsyncMock(return_value=doc))},
            )
            premium = SimpleNamespace(
                consume_request=AsyncMock(return_value=(True, {"daily_limit": 3})),
                get_user_tier_info=AsyncMock(return_value={"is_premium": False}),
            )
            for payload in ("/start file_abc123", "/start movie_dune_2021"):
                msg = SimpleNamespace(
                    text=payload,
                    from_user=SimpleNamespace(id=333, first_name="Fast"),
                    answer_animation=AsyncMock(),
                    answer_photo=AsyncMock(),
                    answer=AsyncMock(),
                )
                with patch("handlers.user.start.send_file_to_pm", new_callable=AsyncMock, return_value={"ok": True}), patch(
                    "handlers.user.start.render_screen", new_callable=AsyncMock
                ):
                    await cmd_start(
                        message=msg,
                        bot=MagicMock(),
                        settings=_make_settings(),
                        repos=repos,
                        db_manager=MagicMock(),
                        cache=_MemCache(),
                        premium=premium,
                        tmdb=None,
                        t=_dummy_t,
                        is_admin=False,
                    )
                msg.answer_animation.assert_not_awaited()

        asyncio.run(_run())

    def test_png_fallback_uses_answer_photo(self) -> None:
        async def _run() -> None:
            fake_png = Path(__file__).resolve()
            intro_msg = SimpleNamespace(photo=[SimpleNamespace(file_id="png_fid")], delete=AsyncMock())
            msg = SimpleNamespace(
                text="/start",
                from_user=SimpleNamespace(id=444, first_name="Png"),
                answer_animation=AsyncMock(),
                answer_photo=AsyncMock(side_effect=[intro_msg, None]),
                answer=AsyncMock(),
            )
            repos = SimpleNamespace(get_setting=AsyncMock(return_value={}))
            with patch("handlers.user.start.resolve_welcome_intro_path", return_value=fake_png.with_suffix(".png")), patch(
                "handlers.user.start.asyncio.sleep", new_callable=AsyncMock
            ):
                # Override suffix check by using a real existing Path mock
                mock_path = MagicMock(spec=Path)
                mock_path.suffix = ".png"
                mock_path.resolve.return_value = Path("/tmp/welcome.png")
                with patch("handlers.user.start.resolve_welcome_intro_path", return_value=mock_path):
                    await cmd_start(
                        message=msg,
                        bot=MagicMock(),
                        settings=_make_settings(),
                        repos=repos,
                        db_manager=MagicMock(),
                        cache=_MemCache(),
                        premium=SimpleNamespace(),
                        tmdb=None,
                        t=_dummy_t,
                        is_admin=False,
                    )
            msg.answer_animation.assert_not_awaited()
            intro_msg.delete.assert_awaited_once()
            self.assertGreaterEqual(msg.answer_photo.await_count, 1)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
