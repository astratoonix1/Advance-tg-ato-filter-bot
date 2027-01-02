# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for universal strict Anti-Link middleware & Group/Private Chat Mode toggle."""

from __future__ import annotations

import asyncio
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_features_v5  # noqa: F401, E402

from config import load_settings  # noqa: E402
from handlers.admin.settings import _render_settings, cb_toggle_flag  # noqa: E402
from keyboards.admin_kb import admin_settings_keyboard  # noqa: E402
from middlewares.anti_link import AntiLinkMiddleware  # noqa: E402
from middlewares.chat_mode import (  # noqa: E402
    CHAT_MODE_GROUP_ONLY_ALERT,
    CHAT_MODE_GROUP_ONLY_NOTICE,
    CHAT_MODE_PRIVATE_ONLY_NOTICE,
    GROUP_ONLY_BANNER_PATH,
    ChatModeMiddleware,
    clear_chat_mode_media_cache,
    resolve_chat_mode,
)
from services.anti_link import (  # noqa: E402
    ANTI_LINK_WARNING_TEXT,
    TelegramForbiddenError,
    clear_anti_link_caches,
    detect_link_in_message,
    enforce_group_anti_link,
)
from utils.log_channel import LogChannelService  # noqa: E402


def _group_msg(
    text: str = "",
    *,
    caption: str = "",
    entities=(),
    caption_entities=(),
    user_id: int = 9001,
    chat_id: int = -100123456,
    chat_type: str = "supergroup",
    message_id: int = 42,
    is_automatic_forward: bool = False,
) -> types.SimpleNamespace:
    return types.SimpleNamespace(
        chat=types.SimpleNamespace(type=chat_type, id=chat_id, title="Movies Hub"),
        from_user=types.SimpleNamespace(
            id=user_id, first_name="Tester", last_name="", username="tester", is_bot=False
        ),
        sender_chat=None,
        is_automatic_forward=is_automatic_forward,
        text=text,
        caption=caption,
        entities=entities,
        caption_entities=caption_entities,
        message_id=message_id,
    )


def _pm_msg(text: str = "Avatar 2009", *, user_id: int = 5555) -> MagicMock:
    sent = types.SimpleNamespace(
        chat=types.SimpleNamespace(id=user_id),
        message_id=900,
        photo=[types.SimpleNamespace(file_id="cached_group_only_fid")],
    )
    return MagicMock(
        text=text,
        chat=types.SimpleNamespace(type="private", id=user_id),
        from_user=types.SimpleNamespace(id=user_id, first_name="User", is_bot=False),
        answer=AsyncMock(return_value=sent),
        answer_photo=AsyncMock(return_value=sent),
    )


class _FakeRepos:
    def __init__(self, flags: dict | None = None) -> None:
        self.flags: dict = dict(flags or {})
        self.activities: list[tuple[str, str]] = []

    async def get_setting(self, key: str, default=None):
        if key == "runtime_flags":
            return dict(self.flags)
        return default

    async def update_setting_field(self, key: str, field: str, value):
        if key == "runtime_flags":
            self.flags[field] = value

    async def log_activity(self, action: str, detail: str, actor_id: int = 0):
        self.activities.append((action, detail))


class TestUniversalAntiLinkMiddleware(unittest.TestCase):
    def setUp(self) -> None:
        clear_anti_link_caches()

    def test_config_default_anti_link_exempt_admins_is_false(self) -> None:
        with patch.dict(
            "os.environ",
            {
                "BOT_TOKEN": "123456:ABCDEF_fake_token",
                "OWNER_ID": "100",
                "MONGO_URI": "mongodb://localhost:27017",
            },
            clear=False,
        ):
            import os

            os.environ.pop("ANTI_LINK_EXEMPT_ADMINS", None)
            settings = load_settings(validate=False)
            self.assertFalse(settings.anti_link_exempt_admins)

    def test_universal_link_types_detected_and_safe_titles_allowed(self) -> None:
        cases = [
            _group_msg("https://example.com/movie"),
            _group_msg("http://site.in/page"),
            _group_msg("https://img.host/poster.jpg"),
            _group_msg("check www.movies.org"),
            _group_msg("t.me/+InviteCode123"),
            _group_msg("telegram.me/joinchat/XYZ"),
            _group_msg("tg://join?invite=abc"),
            _group_msg("bit.ly/abc123"),
            _group_msg("tinyurl.com/free"),
            _group_msg("gplinks.co/xyz"),
            _group_msg("example.com"),
            _group_msg("visit site.in/page now"),
            _group_msg("check xyz.org"),
            _group_msg(
                "Click here for free movie",
                entities=[types.SimpleNamespace(type="text_link", url="https://hidden.example/x")],
            ),
            _group_msg(
                "Caption link",
                caption="Tap me",
                caption_entities=[types.SimpleNamespace(type="text_link", url="https://cap.example/y")],
            ),
            _group_msg(
                "hidden.domain.net",
                entities=[types.SimpleNamespace(type="url", offset=0, length=17)],
            ),
        ]
        for msg in cases:
            has_link, _ = detect_link_in_message(msg, bot_username="rajbot")
            self.assertTrue(has_link, f"Expected link detection for: {msg}")

        for safe in (
            "Avatar 2009",
            "Mr.India",
            "2.0 Hindi",
            "Drishyam 2",
            "Pushpa.mkv",
            "KGF.mp4",
            "1.2.3",
        ):
            has_link, _ = detect_link_in_message(_group_msg(safe), bot_username="rajbot")
            self.assertFalse(has_link, f"False positive on: {safe!r}")

    def test_middleware_stops_search_no_db_write_and_logs_all_links(self) -> None:
        anti_link_src = (ROOT / "services" / "anti_link.py").read_text(encoding="utf-8")
        mw_src = (ROOT / "middlewares" / "anti_link.py").read_text(encoding="utf-8")
        self.assertNotIn("repos", anti_link_src)
        self.assertNotIn("repos", mw_src)

        async def _run() -> None:
            settings = types.SimpleNamespace(
                owner_id=100,
                admin_ids=(200,),
                log_channel_id=-100999777,
                anti_link_exempt_admins=False,
            )
            mw = AntiLinkMiddleware(settings, LogChannelService(-100999777))
            for sample_msg in (
                _group_msg("https://example.com"),
                _group_msg("Watch", entities=[types.SimpleNamespace(type="text_link", url="https://secret.site")]),
                _group_msg("t.me/+SecretInvite"),
                _group_msg("bit.ly/short"),
                _group_msg("example.com"),
                _group_msg("https://cdn.site/pic.jpg"),
                # Owner non-command testing link MUST be deleted when ANTI_LINK_EXEMPT_ADMINS=false
                _group_msg("example.org", user_id=100),
            ):
                bot = MagicMock()
                bot.get_me = AsyncMock(return_value=types.SimpleNamespace(username="rajbot"))
                bot.delete_message = AsyncMock()
                bot.send_message = AsyncMock(return_value=types.SimpleNamespace(message_id=321))
                downstream = AsyncMock()

                result = await mw(downstream, sample_msg, {"bot": bot})
                self.assertIsNone(result)
                downstream.assert_not_awaited()
                bot.delete_message.assert_any_await(chat_id=-100123456, message_id=42)
                self.assertEqual(bot.send_message.await_count, 2)
                self.assertEqual(bot.send_message.call_args_list[0].kwargs["text"], ANTI_LINK_WARNING_TEXT)
                log_call = bot.send_message.call_args_list[1].kwargs
                self.assertEqual(log_call["chat_id"], -100999777)
                self.assertIn("Anti-Link Deleted", log_call["text"])

            # Owner /command containing a URL stays allowed
            bot_cmd = MagicMock()
            bot_cmd.get_me = AsyncMock(return_value=types.SimpleNamespace(username="rajbot"))
            bot_cmd.delete_message = AsyncMock()
            bot_cmd.send_message = AsyncMock()
            downstream_cmd = AsyncMock(return_value="ok")
            res_cmd = await mw(
                downstream_cmd,
                _group_msg("/broadcast https://example.com", user_id=100),
                {"bot": bot_cmd},
            )
            self.assertEqual(res_cmd, "ok")
            downstream_cmd.assert_awaited_once()
            bot_cmd.delete_message.assert_not_awaited()

        asyncio.run(_run())

    def test_missing_delete_permission_logs_warning_to_log_channel(self) -> None:
        async def _run() -> None:
            bot = MagicMock()
            bot.get_me = AsyncMock(return_value=types.SimpleNamespace(username="rajbot"))
            bot.delete_message = AsyncMock(side_effect=TelegramForbiddenError("can't delete"))
            bot.send_message = AsyncMock()
            settings = types.SimpleNamespace(
                owner_id=100,
                admin_ids=(),
                log_channel_id=-100888777,
                anti_link_exempt_admins=False,
            )
            blocked = await enforce_group_anti_link(
                bot,
                _group_msg("site.in/page"),
                settings=settings,
                log_channel=LogChannelService(-100888777),
            )
            self.assertTrue(blocked)
            bot.send_message.assert_awaited_once()
            log_call = bot.send_message.call_args.kwargs
            self.assertEqual(log_call["chat_id"], -100888777)
            self.assertIn("Anti-Link Delete Failed", log_call["text"])
            self.assertIn("Delete Messages", log_call["text"])

        asyncio.run(_run())

    def test_bot_registers_antilink_before_auth_and_wires_chat_mode(self) -> None:
        bot_py = (ROOT / "bot.py").read_text(encoding="utf-8")
        anti_idx = bot_py.index("dp.message.outer_middleware(anti_link_mw)")
        auth_idx = bot_py.index("dp.message.outer_middleware(auth_mw)")
        mode_idx = bot_py.index("dp.message.outer_middleware(chat_mode_mw)")
        self.assertLess(anti_idx, auth_idx)
        self.assertLess(auth_idx, mode_idx)
        self.assertIn("dp.callback_query.outer_middleware(chat_mode_mw)", bot_py)


class TestChatModeToggleAndEnforcement(unittest.TestCase):
    def test_resolve_chat_mode_and_settings_ui(self) -> None:
        self.assertEqual(resolve_chat_mode({}), (True, True, "Both (Group + PM)"))
        self.assertEqual(resolve_chat_mode({"group_chat_mode": True, "private_chat_mode": False}), (True, False, "Group Only"))
        self.assertEqual(resolve_chat_mode({"group_chat_mode": False, "private_chat_mode": True}), (False, True, "Private Only"))
        # Anti-deadlock fallback
        self.assertEqual(resolve_chat_mode({"group_chat_mode": False, "private_chat_mode": False}), (True, True, "Both (Group + PM)"))

        kb = admin_settings_keyboard(
            maintenance_mode=False,
            force_sub_enabled=False,
            fuzzy_enabled=True,
            group_chat_mode=True,
            private_chat_mode=False,
        )
        cbs = {b.callback_data: b.text for row in kb.inline_keyboard for b in row}
        self.assertEqual(cbs.get("admin:toggle:group_chat_mode"), "👥 Group Mode: ON")
        self.assertEqual(cbs.get("admin:toggle:private_chat_mode"), "💬 Private Mode: OFF")

        async def _run() -> None:
            repos = _FakeRepos({"group_chat_mode": True, "private_chat_mode": True})
            txt, _ = await _render_settings(repos)
            self.assertIn("𝗥𝗨𝗡𝗧𝗜𝗠𝗘 𝗦𝗘𝗧𝗧𝗜𝗡𝗚𝗦", txt)
            self.assertIn("━━━━━━━━━━━━━━━━", txt)
            self.assertIn("▸ Chat Mode: <b>Both (Group + PM)</b>", txt)

            # Toggle private OFF -> Group Only
            cb = MagicMock(
                data="admin:toggle:private_chat_mode",
                from_user=types.SimpleNamespace(id=100),
                message=MagicMock(chat=types.SimpleNamespace(id=100), message_id=10, photo=None),
                answer=AsyncMock(),
            )
            with patch("handlers.admin.settings.safe_edit_callback", new=AsyncMock()):
                await cb_toggle_flag(cb, bot=MagicMock(), repos=repos)
            self.assertFalse(repos.flags["private_chat_mode"])
            self.assertTrue(repos.flags["group_chat_mode"])

            # Toggling group OFF while private is OFF auto-re-enables private (never deadlocks)
            cb.data = "admin:toggle:group_chat_mode"
            with patch("handlers.admin.settings.safe_edit_callback", new=AsyncMock()):
                await cb_toggle_flag(cb, bot=MagicMock(), repos=repos)
            self.assertFalse(repos.flags["group_chat_mode"])
            self.assertTrue(repos.flags["private_chat_mode"])

        asyncio.run(_run())

    def test_group_only_mode_pauses_only_dm_search_and_keeps_all_private_features_open(self) -> None:
        from handlers.user.search import cmd_search, handle_plain_text_search

        async def _run() -> None:
            clear_chat_mode_media_cache()
            self.assertTrue(GROUP_ONLY_BANNER_PATH.is_file(), "group_only_banner.jpg must be bundled in assets/")

            repos = _FakeRepos({"group_chat_mode": True, "private_chat_mode": False})
            settings = types.SimpleNamespace(movie_group="https://t.me/official_group")
            mw = ChatModeMiddleware(repos, settings)

            # 1. Option 2 sleek English box frame format check
            self.assertIn("┌────────────────────┐", CHAT_MODE_GROUP_ONLY_NOTICE)
            self.assertIn("👥 𝗚𝗥𝗢𝗨𝗣 𝗢𝗡𝗟𝗬 𝗠𝗢𝗗𝗘", CHAT_MODE_GROUP_ONLY_NOTICE)
            self.assertIn("└────────────────────┘", CHAT_MODE_GROUP_ONLY_NOTICE)
            self.assertIn("▸ Movie search is currently OFF in Private Chat.", CHAT_MODE_GROUP_ONLY_NOTICE)
            self.assertIn("▸ Please join and search in our official group to get instant movies!", CHAT_MODE_GROUP_ONLY_NOTICE)
            self.assertIn("👇 <b>Tap below to continue:</b>", CHAT_MODE_GROUP_ONLY_NOTICE)

            # 2. /search in PM -> sends bundled banner PHOTO + English caption + Official Group button
            pm_search_cmd = _pm_msg("/search Avatar 2009")
            downstream_cmd = AsyncMock(return_value="search_ran")
            with patch("middlewares.chat_mode.schedule_object_delete") as mock_del:
                res = await mw(downstream_cmd, pm_search_cmd, {"bot": MagicMock(), "is_admin": False, "is_owner": False})
            self.assertIsNone(res)
            downstream_cmd.assert_not_awaited()
            mock_del.assert_called_once()
            pm_search_cmd.answer_photo.assert_awaited_once()
            self.assertEqual(pm_search_cmd.answer_photo.call_args.kwargs["caption"], CHAT_MODE_GROUP_ONLY_NOTICE)
            kb = pm_search_cmd.answer_photo.call_args.kwargs["reply_markup"]
            self.assertEqual(kb.inline_keyboard[0][0].url, "https://t.me/official_group")
            from middlewares.chat_mode import build_group_only_keyboard

            kb_at = build_group_only_keyboard(types.SimpleNamespace(movie_group="@official_group"))
            self.assertEqual(kb_at.inline_keyboard[0][0].url, "https://t.me/official_group")
            kb_bare = build_group_only_keyboard(types.SimpleNamespace(movie_group="t.me/official_group"))
            self.assertEqual(kb_bare.inline_keyboard[0][0].url, "https://t.me/official_group")

            # 2b. Second call reuses cached Telegram file_id (no re-upload)
            pm_search_cmd2 = _pm_msg("/search Inception")
            with patch("middlewares.chat_mode.schedule_object_delete"):
                await mw(AsyncMock(), pm_search_cmd2, {"bot": MagicMock(), "is_admin": False, "is_owner": False})
            self.assertEqual(pm_search_cmd2.answer_photo.call_args.kwargs["photo"], "cached_group_only_fid")

            # 2c. Graceful text fallback when answer_photo raises
            clear_chat_mode_media_cache()
            pm_search_fb = _pm_msg("/search Interstellar")
            pm_search_fb.answer_photo = AsyncMock(side_effect=RuntimeError("photo upload failed"))
            with patch("middlewares.chat_mode.schedule_object_delete"):
                await mw(AsyncMock(), pm_search_fb, {"bot": MagicMock(), "is_admin": False, "is_owner": False})
            pm_search_fb.answer.assert_awaited_once()
            self.assertEqual(pm_search_fb.answer.call_args.args[0], CHAT_MODE_GROUP_ONLY_NOTICE)

            # 3. Movie request callbacks (reqadm:/reqmv:) in PM -> blocked for normal users
            for req_cb_data in ("reqadm:tok123", "reqmv:456"):
                cb_req = MagicMock(
                    data=req_cb_data,
                    message=MagicMock(
                        chat=types.SimpleNamespace(type="private", id=5555),
                        answer=AsyncMock(return_value=types.SimpleNamespace(chat=types.SimpleNamespace(id=5555), message_id=910)),
                        answer_photo=AsyncMock(return_value=types.SimpleNamespace(chat=types.SimpleNamespace(id=5555), message_id=910)),
                    ),
                    answer=AsyncMock(),
                )
                with patch("middlewares.chat_mode.schedule_object_delete") as mock_del:
                    self.assertIsNone(await mw(AsyncMock(), cb_req, {"bot": MagicMock(), "is_admin": False}))
                cb_req.answer.assert_awaited_once_with(CHAT_MODE_GROUP_ONLY_ALERT, show_alert=True)
                cb_req.message.answer_photo.assert_awaited_once()
                self.assertEqual(cb_req.message.answer_photo.call_args.kwargs["caption"], CHAT_MODE_GROUP_ONLY_NOTICE)
                mock_del.assert_called_once()

            # 4. ALL private features & callbacks ALWAYS stay open in DM under Group Only mode
            for open_cmd in ("/start", "/start premium", "/start wallet", "/start redeem", "/start credits", "/account", "/myplan", "/plans", "/redeem", "/help"):
                open_handler = AsyncMock(return_value=f"ok:{open_cmd}")
                self.assertEqual(
                    await mw(open_handler, _pm_msg(open_cmd), {"bot": MagicMock(), "is_admin": False}),
                    f"ok:{open_cmd}",
                )

            for open_cb in ("menu:home", "menu:account", "menu:premium", "menu:topup", "menu:redeem", "menu:free_credits", "menu:trending", "menu:language", "plan:plan_30d"):
                cb_open = MagicMock(
                    data=open_cb,
                    message=types.SimpleNamespace(chat=types.SimpleNamespace(type="private", id=5555)),
                    answer=AsyncMock(),
                )
                open_cb_handler = AsyncMock(return_value=f"cb:{open_cb}")
                self.assertEqual(
                    await mw(open_cb_handler, cb_open, {"bot": MagicMock(), "is_admin": False}),
                    f"cb:{open_cb}",
                )

            # 5. Plain text in PM passes middleware to handle_plain_text_search:
            #    - Movie search text -> paused with Option 2 box notice
            #    - AI Chat (emoji or bot help query) -> answered normally by AI!
            pm_movie = _pm_msg("Avatar 2009")
            ai_stub = MagicMock(is_configured=True, ask=AsyncMock(return_value={"text": "🤖 AI Reply OK"}))
            premium_stub = MagicMock(get_user_tier_info=AsyncMock(return_value={"is_premium": False}))
            with (
                patch("handlers.user.search.execute_search_screen", new=AsyncMock()) as mock_exec,
                patch("middlewares.chat_mode.schedule_object_delete") as mock_del,
            ):
                await handle_plain_text_search(
                    pm_movie,
                    bot=MagicMock(),
                    repos=repos,
                    cache=MagicMock(),
                    premium=premium_stub,
                    settings=settings,
                    tmdb=MagicMock(),
                    t=lambda k, **kw: k,
                    is_admin=False,
                    ai_support=ai_stub,
                    force_sub=None,
                )
            mock_exec.assert_not_awaited()
            mock_del.assert_called_once()
            pm_movie.answer_photo.assert_awaited_once()
            self.assertEqual(pm_movie.answer_photo.call_args.kwargs["caption"], CHAT_MODE_GROUP_ONLY_NOTICE)

            pm_ai_emoji = _pm_msg("Hello bhai 😊")
            with patch("handlers.user.search.execute_search_screen", new=AsyncMock()) as mock_exec:
                await handle_plain_text_search(
                    pm_ai_emoji,
                    bot=MagicMock(),
                    repos=repos,
                    cache=MagicMock(),
                    premium=premium_stub,
                    settings=settings,
                    tmdb=MagicMock(),
                    t=lambda k, **kw: k,
                    is_admin=False,
                    ai_support=ai_stub,
                    force_sub=None,
                )
            mock_exec.assert_not_awaited()
            pm_ai_emoji.answer.assert_awaited_once()
            self.assertEqual(pm_ai_emoji.answer.call_args.args[0], "🤖 AI Reply OK")

            pm_ai_help = _pm_msg("how do I buy premium subscription plan")
            with patch("handlers.user.search.execute_search_screen", new=AsyncMock()) as mock_exec:
                await handle_plain_text_search(
                    pm_ai_help,
                    bot=MagicMock(),
                    repos=repos,
                    cache=MagicMock(),
                    premium=premium_stub,
                    settings=settings,
                    tmdb=MagicMock(),
                    t=lambda k, **kw: k,
                    is_admin=False,
                    ai_support=ai_stub,
                    force_sub=None,
                )
            mock_exec.assert_not_awaited()
            self.assertEqual(pm_ai_help.answer.call_args.args[0], "🤖 AI Reply OK")

            # 6. Admin /search in PM -> still allowed
            pm_adm_search = _pm_msg("/search Avatar 2009")
            with (
                patch("handlers.user.search.execute_search_screen", new=AsyncMock(return_value=("results", None, None))) as mock_exec,
                patch("handlers.user.search._send_search_output", new=AsyncMock()) as mock_send,
                patch("handlers.user.search.react_with_like", new=AsyncMock()),
            ):
                await cmd_search(
                    pm_adm_search,
                    bot=MagicMock(),
                    repos=repos,
                    cache=MagicMock(),
                    premium=premium_stub,
                    settings=settings,
                    tmdb=MagicMock(),
                    t=lambda k, **kw: k,
                    is_admin=True,
                    force_sub=None,
                )
            mock_exec.assert_awaited_once()
            mock_send.assert_awaited_once()

            # 7. Group message -> still allowed when Group=ON
            grp = _group_msg("Avatar 2009")
            downstream_grp = AsyncMock(return_value="grp_ok")
            self.assertEqual(await mw(downstream_grp, grp, {"bot": MagicMock(), "is_admin": False}), "grp_ok")

        asyncio.run(_run())

    def test_private_only_mode_redirects_groups_and_allows_pm(self) -> None:
        async def _run() -> None:
            repos = _FakeRepos({"group_chat_mode": False, "private_chat_mode": True})
            settings = types.SimpleNamespace(movie_group="")
            mw = ChatModeMiddleware(repos, settings)
            bot = MagicMock(get_me=AsyncMock(return_value=types.SimpleNamespace(username="raj_test_bot")))

            grp = MagicMock(
                text="Leo 2023",
                chat=types.SimpleNamespace(type="supergroup", id=-100111),
                from_user=types.SimpleNamespace(id=77, is_bot=False),
                answer=AsyncMock(return_value=types.SimpleNamespace(chat=types.SimpleNamespace(id=-100111), message_id=77)),
            )
            with patch("middlewares.chat_mode.schedule_object_delete") as mock_del:
                res = await mw(AsyncMock(), grp, {"bot": bot, "is_admin": False})
            self.assertIsNone(res)
            mock_del.assert_called_once()
            self.assertEqual(grp.answer.call_args.args[0], CHAT_MODE_PRIVATE_ONLY_NOTICE)
            self.assertIn("message me personally in DM", CHAT_MODE_PRIVATE_ONLY_NOTICE)
            btn = grp.answer.call_args.kwargs["reply_markup"].inline_keyboard[0][0]
            self.assertEqual(btn.text, "💬 Message Me in DM")
            self.assertIn("t.me/raj_test_bot", btn.url)

            pm_handler = AsyncMock(return_value="pm_ok")
            self.assertEqual(await mw(pm_handler, _pm_msg("Leo 2023"), {"bot": bot, "is_admin": False}), "pm_ok")

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
