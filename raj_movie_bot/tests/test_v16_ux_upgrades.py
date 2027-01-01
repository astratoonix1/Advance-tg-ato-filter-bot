# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for v16 UX upgrades: local asset priority, quiet Force-Sub verify + 5s delete, /start 15s auto-delete."""

from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import branding
from handlers.user.search import _enforce_force_sub_guard, handle_unknown_pm_command
from handlers.user.start import cb_verify_force_sub, cmd_start
from services.auto_delete import (
    FSUB_PROMPT_AUTO_DELETE_SECONDS,
    FSUB_VERIFY_DELETE_SECONDS,
    START_WELCOME_AUTO_DELETE_SECONDS,
    TEMP_ALERT_AUTO_DELETE_SECONDS,
    schedule_object_delete,
)
from utils.welcome_media import (
    WELCOME_ASSET_FILE_ID_CACHE,
    clear_welcome_asset_cache,
    send_local_welcome_asset,
)


def _dummy_t(key: str, default: str = "", **kwargs):
    templates = {
        "force_sub_title": "<b>Join Required Channels</b>\nPlease join below.",
        "force_sub_missing": "Please join all required channels.",
        "force_sub_verified": "Verification successful. Welcome back!",
        "btn_verify_join": "🔄 Verify / Try Again",
        "btn_join_channel": "Join {title}",
        "unknown_command_alert": "⚠️ Invalid command.",
    }
    text = templates.get(key, default or key)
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


class _MemCache:
    def __init__(self) -> None:
        self._store: dict[str, object] = {}

    async def get_json(self, key: str):
        return self._store.get(key)

    async def set_json(self, key: str, value: object, ttl: int = 0) -> None:
        self._store[key] = value

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)


class TestLocalWelcomeAssetPriority(unittest.TestCase):
    def setUp(self) -> None:
        clear_welcome_asset_cache()

    def test_gif_takes_priority_over_png_and_banner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gif = root / "welcome.gif"
            png = root / "welcome.png"
            jpg = root / "banner.jpg"
            gif.write_bytes(b"GIF89a123456")
            png.write_bytes(b"\x89PNG123456")
            jpg.write_bytes(b"\xff\xd8\xff123456")

            with patch.object(branding, "WELCOME_FALLBACK_PATHS", (gif, png, jpg)):
                self.assertEqual(branding.resolve_welcome_intro_path(), gif)
                gif.unlink()
                self.assertEqual(branding.resolve_welcome_intro_path(), png)
                png.unlink()
                self.assertEqual(branding.resolve_welcome_intro_path(), jpg)
                jpg.unlink()
                self.assertIsNone(branding.resolve_welcome_intro_path())

    def test_stale_file_id_reuploads_local_fsinputfile(self) -> None:
        async def _run() -> None:
            with tempfile.TemporaryDirectory() as tmp:
                gif = Path(tmp) / "welcome.gif"
                gif.write_bytes(b"GIF89a123456")
                cache_key = str(gif.resolve())
                WELCOME_ASSET_FILE_ID_CACHE[cache_key] = "stale_token_id"

                fresh_msg = SimpleNamespace(animation=SimpleNamespace(file_id="new_id_ok"))
                target = SimpleNamespace(
                    answer_animation=AsyncMock(side_effect=[RuntimeError("bad file_id"), fresh_msg]),
                    answer_photo=AsyncMock(),
                    answer=AsyncMock(),
                )
                sent = await send_local_welcome_asset(
                    target,
                    asset_path=gif,
                    caption="<b>Join</b>",
                    fallback_to_text=True,
                )
                self.assertIs(sent, fresh_msg)
                self.assertEqual(target.answer_animation.await_count, 2)
                second_media = target.answer_animation.call_args_list[1].kwargs["animation"]
                self.assertIn("FSInputFile", type(second_media).__name__)
                self.assertEqual(WELCOME_ASSET_FILE_ID_CACHE[cache_key], "new_id_ok")

        asyncio.run(_run())

    def test_png_fallback_uses_answer_photo(self) -> None:
        async def _run() -> None:
            with tempfile.TemporaryDirectory() as tmp:
                png = Path(tmp) / "welcome.png"
                png.write_bytes(b"\x89PNG123456")
                photo_msg = SimpleNamespace(photo=[SimpleNamespace(file_id="png_fid_1")])
                target = SimpleNamespace(
                    answer_animation=AsyncMock(),
                    answer_photo=AsyncMock(return_value=photo_msg),
                    answer=AsyncMock(),
                )
                sent = await send_local_welcome_asset(
                    target,
                    asset_path=png,
                    caption="Join Required Channels",
                    fallback_to_text=True,
                )
                self.assertIs(sent, photo_msg)
                target.answer_animation.assert_not_awaited()
                target.answer_photo.assert_awaited_once()
                self.assertIn("FSInputFile", type(target.answer_photo.call_args.kwargs["photo"]).__name__)

        asyncio.run(_run())

    def test_bundled_welcome_gif_is_compact(self) -> None:
        gif_path = branding.WELCOME_GIF_PATH
        self.assertTrue(gif_path.is_file())
        self.assertLess(gif_path.stat().st_size, 2_500_000)

    def test_welcome_media_url_uses_small_preview_and_falls_back(self) -> None:
        async def _run() -> None:
            sent_preview = SimpleNamespace(message_id=301)
            target_ok = SimpleNamespace(
                answer=AsyncMock(return_value=sent_preview),
                answer_animation=AsyncMock(),
                answer_photo=AsyncMock(),
            )
            fake_preview_cls = MagicMock(side_effect=lambda **kw: SimpleNamespace(**kw))
            with patch("utils.welcome_media.LinkPreviewOptions", fake_preview_cls):
                sent = await send_local_welcome_asset(
                    target_ok,
                    caption="<b>Join</b>",
                    welcome_media_url="https://example.com/slim_banner.gif",
                )
            self.assertIs(sent, sent_preview)
            target_ok.answer.assert_awaited_once()
            preview_opt = target_ok.answer.call_args.kwargs["link_preview_options"]
            self.assertTrue(preview_opt.prefer_small_media)
            self.assertFalse(preview_opt.is_disabled)
            target_ok.answer_animation.assert_not_awaited()

            # Fallback to local welcome.gif when preview URL send fails
            fallback_msg = SimpleNamespace(animation=SimpleNamespace(file_id="fb_gif"))
            target_fail = SimpleNamespace(
                answer=AsyncMock(side_effect=RuntimeError("preview failed")),
                answer_animation=AsyncMock(return_value=fallback_msg),
                answer_photo=AsyncMock(),
            )
            with patch("utils.welcome_media.LinkPreviewOptions", fake_preview_cls):
                sent_fb = await send_local_welcome_asset(
                    target_fail,
                    caption="<b>Join</b>",
                    welcome_media_url="https://example.com/broken.gif",
                )
            self.assertIs(sent_fb, fallback_msg)
            target_fail.answer_animation.assert_awaited_once()

        asyncio.run(_run())


class TestForceSubMediaQuietVerifyAndDelete(unittest.TestCase):
    def test_force_sub_guard_sends_gif_quiet_toast_and_schedules_delete(self) -> None:
        async def _run() -> None:
            clear_welcome_asset_cache()
            sent_prompt = SimpleNamespace(message_id=91, chat=SimpleNamespace(id=-1001), delete=AsyncMock())
            msg_obj = SimpleNamespace(
                chat=SimpleNamespace(id=-1001, type="supergroup"),
                answer_animation=AsyncMock(return_value=sent_prompt),
                answer_photo=AsyncMock(),
                answer=AsyncMock(),
            )
            cb = SimpleNamespace(
                data="file:fp1:tok1",
                from_user=SimpleNamespace(id=5001),
                message=msg_obj,
                answer=AsyncMock(),
            )
            force_sub = SimpleNamespace(
                inspect_status=AsyncMock(return_value=(True, [-100999])),
                missing_channels=AsyncMock(
                    return_value=[{"channel_id": -100999, "title": "Updates", "resolved_link": "https://t.me/upd"}]
                ),
            )
            with patch("handlers.user.search.schedule_object_delete") as mock_del:
                allowed = await _enforce_force_sub_guard(
                    cb,
                    bot=MagicMock(),
                    force_sub=force_sub,
                    user_id=5001,
                    is_admin=False,
                    t=_dummy_t,
                    source="test",
                )
            self.assertFalse(allowed)
            cb.answer.assert_awaited_once()
            self.assertIs(cb.answer.call_args.kwargs.get("show_alert"), False)
            msg_obj.answer_animation.assert_awaited_once()
            mock_del.assert_called_once()
            self.assertIs(mock_del.call_args.args[0], sent_prompt)
            self.assertEqual(mock_del.call_args.kwargs["delay_seconds"], FSUB_PROMPT_AUTO_DELETE_SECONDS)

        asyncio.run(_run())

    def test_verify_callback_uses_show_alert_false_and_5s_delete_on_prompt_and_success(self) -> None:
        async def _run() -> None:
            # 1) Still missing -> show_alert=False, no delete scheduled
            fsub_missing = SimpleNamespace(
                missing_channels=AsyncMock(return_value=[{"channel_id": -100999}]),
            )
            prompt_msg = SimpleNamespace(message_id=70, chat=SimpleNamespace(id=5002), answer=AsyncMock(), delete=AsyncMock())
            cb_miss = SimpleNamespace(
                data="fsub:verify",
                from_user=SimpleNamespace(id=5002, first_name="A"),
                message=prompt_msg,
                answer=AsyncMock(),
            )
            with patch("handlers.user.start.schedule_object_delete") as mock_del:
                await cb_verify_force_sub(
                    callback=cb_miss,
                    bot=MagicMock(),
                    force_sub=fsub_missing,
                    settings=_make_settings(),
                    repos=SimpleNamespace(get_setting=AsyncMock(return_value={})),
                    db_manager=MagicMock(),
                    t=_dummy_t,
                )
            self.assertIs(cb_miss.answer.call_args.kwargs.get("show_alert"), False)
            mock_del.assert_not_called()

            # 2) Verified -> show_alert=False, 5s delete on BOTH prompt & success msg, 15s on welcome banner
            success_msg = SimpleNamespace(message_id=71, chat=SimpleNamespace(id=5002), delete=AsyncMock())
            welcome_msg = SimpleNamespace(message_id=72, chat=SimpleNamespace(id=5002), delete=AsyncMock())
            prompt_msg2 = SimpleNamespace(
                message_id=70,
                chat=SimpleNamespace(id=5002),
                answer=AsyncMock(return_value=success_msg),
                answer_photo=AsyncMock(return_value=welcome_msg),
                delete=AsyncMock(),
            )
            cb_ok = SimpleNamespace(
                data="fsub:verify",
                from_user=SimpleNamespace(id=5002, first_name="Raj"),
                message=prompt_msg2,
                answer=AsyncMock(),
            )
            fsub_ok = SimpleNamespace(missing_channels=AsyncMock(return_value=[]))
            with patch("handlers.user.start.schedule_object_delete") as mock_del:
                await cb_verify_force_sub(
                    callback=cb_ok,
                    bot=MagicMock(),
                    force_sub=fsub_ok,
                    settings=_make_settings(),
                    repos=SimpleNamespace(get_setting=AsyncMock(return_value={})),
                    db_manager=MagicMock(),
                    t=_dummy_t,
                )
            self.assertIs(cb_ok.answer.call_args.kwargs.get("show_alert"), False)
            self.assertEqual(FSUB_VERIFY_DELETE_SECONDS, 5)
            scheduled = [(c.args[0], c.kwargs["delay_seconds"]) for c in mock_del.call_args_list]
            self.assertIn((prompt_msg2, 5), scheduled)
            self.assertIn((success_msg, 5), scheduled)
            self.assertIn((welcome_msg, START_WELCOME_AUTO_DELETE_SECONDS), scheduled)

        asyncio.run(_run())

    def test_middleware_source_uses_welcome_asset_quiet_alert_and_delete(self) -> None:
        src = (Path(__file__).resolve().parent.parent / "middlewares" / "force_sub.py").read_text(encoding="utf-8")
        self.assertIn("send_local_welcome_asset", src)
        self.assertIn("show_alert=False", src)
        self.assertNotIn("show_alert=True", src)
        self.assertIn("schedule_object_delete", src)


class TestStartAndTempAutoDelete(unittest.TestCase):
    def setUp(self) -> None:
        clear_welcome_asset_cache()

    def test_normal_start_5s_intro_delete_then_15s_auto_delete_on_welcome_and_user_msg(self) -> None:
        async def _run() -> None:
            events: list[str] = []
            intro_msg = SimpleNamespace(
                animation=SimpleNamespace(file_id="gif_ok_1"),
                delete=AsyncMock(side_effect=lambda: events.append("intro_delete")),
            )
            welcome_msg = SimpleNamespace(
                message_id=200,
                chat=SimpleNamespace(id=300),
                delete=AsyncMock(),
            )

            async def _fake_anim(**kwargs):
                events.append("intro_send")
                return intro_msg

            async def _fake_photo(**kwargs):
                events.append("welcome_send")
                return welcome_msg

            async def _fake_sleep(secs: float):
                events.append(f"sleep:{secs}")

            user_msg = SimpleNamespace(
                text="/start",
                message_id=199,
                chat=SimpleNamespace(id=300, type="private"),
                from_user=SimpleNamespace(id=300, first_name="Raj"),
                answer_animation=AsyncMock(side_effect=_fake_anim),
                answer_photo=AsyncMock(side_effect=_fake_photo),
                answer=AsyncMock(side_effect=_fake_photo),
                delete=AsyncMock(),
            )
            with patch("handlers.user.start.asyncio.sleep", side_effect=_fake_sleep), patch(
                "handlers.user.start.schedule_object_delete"
            ) as mock_del:
                await cmd_start(
                    message=user_msg,
                    bot=MagicMock(),
                    settings=_make_settings(),
                    repos=SimpleNamespace(get_setting=AsyncMock(return_value={})),
                    db_manager=MagicMock(),
                    cache=_MemCache(),
                    premium=SimpleNamespace(),
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                )
            self.assertEqual(events, ["welcome_send"])
            user_msg.answer_animation.assert_not_awaited()
            self.assertEqual(START_WELCOME_AUTO_DELETE_SECONDS, 180)
            scheduled = [(c.args[0], c.kwargs["delay_seconds"]) for c in mock_del.call_args_list]
            self.assertIn((welcome_msg, 180), scheduled)
            self.assertIn((user_msg, 180), scheduled)

        asyncio.run(_run())

    def test_deeplinks_skip_intro_and_welcome_auto_delete(self) -> None:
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
                ), patch("handlers.user.start.schedule_object_delete") as mock_del:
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
                mock_del.assert_not_called()

        asyncio.run(_run())

    def test_unknown_pm_command_auto_deletes_and_group_stays_silent(self) -> None:
        async def _run() -> None:
            alert_msg = SimpleNamespace(message_id=12, chat=SimpleNamespace(id=444), delete=AsyncMock())
            pm_msg = SimpleNamespace(
                text="/wrongcmd",
                message_id=11,
                chat=SimpleNamespace(id=444, type="private"),
                from_user=SimpleNamespace(id=444, is_bot=False),
                answer=AsyncMock(return_value=alert_msg),
                delete=AsyncMock(),
            )
            with patch("handlers.user.search.schedule_object_delete") as mock_del:
                await handle_unknown_pm_command(pm_msg, bot=MagicMock(), t=_dummy_t)
            pm_msg.answer.assert_awaited_once()
            scheduled = [(c.args[0], c.kwargs["delay_seconds"]) for c in mock_del.call_args_list]
            self.assertIn((alert_msg, TEMP_ALERT_AUTO_DELETE_SECONDS), scheduled)
            self.assertIn((pm_msg, TEMP_ALERT_AUTO_DELETE_SECONDS), scheduled)

            grp_msg = SimpleNamespace(
                text="/otherbotcmd",
                chat=SimpleNamespace(id=-1001, type="supergroup"),
                from_user=SimpleNamespace(id=444, is_bot=False),
                answer=AsyncMock(),
            )
            await handle_unknown_pm_command(grp_msg, bot=MagicMock(), t=_dummy_t)
            grp_msg.answer.assert_not_awaited()

        asyncio.run(_run())

    def test_schedule_object_delete_executes_and_ignores_errors(self) -> None:
        async def _run() -> None:
            ok_msg = SimpleNamespace(
                message_id=901,
                chat=SimpleNamespace(id=801),
                delete=AsyncMock(),
            )
            task = schedule_object_delete(ok_msg, delay_seconds=0.01)
            self.assertIsNotNone(task)
            await task
            ok_msg.delete.assert_awaited_once()

            err_msg = SimpleNamespace(
                message_id=902,
                chat=SimpleNamespace(id=801),
                delete=AsyncMock(side_effect=RuntimeError("already deleted")),
            )
            task2 = schedule_object_delete(err_msg, delay_seconds=0.01)
            self.assertIsNotNone(task2)
            await task2
            err_msg.delete.assert_awaited_once()

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
