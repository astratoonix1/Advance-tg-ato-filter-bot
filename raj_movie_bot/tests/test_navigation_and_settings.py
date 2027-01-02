# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Regression tests for navigation safety, callback wiring, admin toggles, and user-only help."""

from __future__ import annotations

import pathlib
import re
import unittest

from localization.strings import TRANSLATIONS

ROOT = pathlib.Path(__file__).resolve().parent.parent


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class TestNavigationAndSettings(unittest.TestCase):
    def test_all_literal_keyboard_callbacks_have_handlers(self) -> None:
        kb_literals: set[str] = set()
        for p in (ROOT / "keyboards").glob("*.py"):
            txt = p.read_text(encoding="utf-8")
            for m in re.finditer(r'callback_data\s*=\s*"([^"]+)"', txt):
                kb_literals.add(m.group(1))

        handler_text = "\n".join(
            p.read_text(encoding="utf-8") for p in (ROOT / "handlers").rglob("*.py")
        )
        missing = []
        for cb in sorted(kb_literals):
            prefix = cb.split(":", 1)[0] + ":"
            exact_hit = f'"{cb}"' in handler_text
            prefix_hit = (
                f'startswith("{prefix}")' in handler_text
                or f'startswith("{cb.rsplit(":", 1)[0]}:")' in handler_text
            )
            if not (exact_hit or prefix_hit):
                missing.append(cb)
        self.assertEqual(missing, [], f"Unhandled keyboard callback_data values: {missing}")

    def test_safe_navigation_helpers_exist(self) -> None:
        helper = (ROOT / "utils" / "telegram_ui.py").read_text(encoding="utf-8")
        self.assertIn("def is_media_message(", helper)
        self.assertIn("async def safe_edit_or_send(", helper)
        self.assertIn("async def safe_edit_caption_or_text(", helper)
        self.assertIn("there is no text in the message to edit", helper)
        self.assertIn("message is not modified", helper)

    def test_start_and_admin_handlers_use_safe_edit(self) -> None:
        start_py = (ROOT / "handlers" / "user" / "start.py").read_text(encoding="utf-8")
        self.assertIn("safe_edit_or_send(callback, text, reply_markup=kb)", start_py)
        self.assertIn("top_searches_keyboard(t)", start_py)
        self.assertIn("LinkPreviewOptions(is_disabled=True)", start_py)
        self.assertNotIn("Python 3.12", start_py)

        payments_py = (ROOT / "handlers" / "admin" / "payments.py").read_text(encoding="utf-8")
        self.assertIn("safe_edit_caption_or_text(", payments_py)
        self.assertIn("admin_back_keyboard()", payments_py)

    def test_start_caption_is_clean_and_disables_link_previews(self) -> None:
        start_py = (ROOT / "handlers" / "user" / "start.py").read_text(encoding="utf-8")
        # Extract _render_start_caption body only
        fn_block = start_py.split("async def _render_start_caption", 1)[1].split("\nasync def ", 1)[0]
        self.assertNotIn("Owner:", fn_block)
        self.assertNotIn("Update Channel:", fn_block)
        self.assertNotIn("Support Group:", fn_block)
        self.assertNotIn("https://t.me/", fn_block)
        self.assertIn("get_ist_greeting_info", fn_block)
        self.assertIn("start_default_body", fn_block)
        self.assertNotIn("start_bot_status", fn_block)

        # Global link_preview_is_disabled in bot.py + explicit _NO_PREVIEW in telegram_ui.py
        bot_py = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn("link_preview_is_disabled=True", bot_py)
        ui_py = (ROOT / "utils" / "telegram_ui.py").read_text(encoding="utf-8")
        self.assertIn("link_preview_options=_NO_PREVIEW", ui_py)

    def test_start_keyboard_layout_moves_support_into_info(self) -> None:
        from keyboards.user_kb import main_menu_keyboard, more_menu_keyboard
        from localization.manager import LocalizationManager

        i18n = LocalizationManager("en")
        en_t = lambda key, **kw: i18n.translate("en", key, **kw)
        main_kb = main_menu_keyboard(
            en_t,
            movie_group="https://t.me/movie_group",
            update_channel="https://t.me/update_channel",
        )
        main_btns = [b for row in main_kb.inline_keyboard for b in row]
        main_texts = {b.text for b in main_btns}
        main_cbs = {getattr(b, "callback_data", None) for b in main_btns if getattr(b, "callback_data", None)}
        self.assertIn("🎬 Movie Group", main_texts)
        self.assertIn("📢 Update Channel", main_texts)
        self.assertIn("💎 Premium Plans", main_texts)
        self.assertIn("👤 My Profile", main_texts)
        self.assertIn("➕ More", main_texts)
        self.assertIn("menu:premium", main_cbs)
        self.assertIn("menu:account", main_cbs)
        self.assertIn("menu:more", main_cbs)
        self.assertNotIn("ℹ️ Info", main_texts)
        self.assertNotIn("menu:info", main_cbs)
        self.assertNotIn("💬 Support Group", main_texts)
        self.assertNotIn("Help & About", main_texts)

        more_kb = more_menu_keyboard(en_t)
        more_btns = [b for row in more_kb.inline_keyboard for b in row]
        more_texts = {b.text for b in more_btns}
        more_cbs = {getattr(b, "callback_data", None) for b in more_btns if getattr(b, "callback_data", None)}
        self.assertIn("ℹ️ Info", more_texts)
        self.assertIn("menu:info", more_cbs)
        self.assertIn("❓ Help", more_texts)

    def test_movie_delivery_keyboard_and_safe_info_callback(self) -> None:
        from keyboards.user_kb import file_delivery_keyboard
        from localization.manager import LocalizationManager

        i18n = LocalizationManager("en")
        en_t = lambda key, **kw: i18n.translate("en", key, **kw)
        deliv_kb = file_delivery_keyboard(
            movie_group="https://t.me/movie_group",
            update_channel="https://t.me/update_channel",
            t=en_t,
        )
        deliv_btns = [b for row in deliv_kb.inline_keyboard for b in row]
        self.assertTrue(any(b.callback_data == "fmore:open" for b in deliv_btns))
        self.assertTrue(any(b.text == "📢 Update Channel" for b in deliv_btns))

        exp_kb = file_delivery_keyboard(
            movie_group="https://t.me/movie_group",
            update_channel="https://t.me/update_channel",
            expanded=True,
            t=en_t,
        )
        exp_btns = [b for row in exp_kb.inline_keyboard for b in row]
        self.assertTrue(any(b.text == "ℹ️ Info" and getattr(b, "callback_data", None) == "info:creator" for b in exp_btns))
        self.assertTrue(any(b.text == "🎬 Movie Group" for b in exp_btns))
        self.assertTrue(any(b.text == "📢 Update Channel" for b in exp_btns))
        self.assertTrue(any(getattr(b, "callback_data", None) == "fmore:close" for b in exp_btns))

        delivery_py = (ROOT / "services" / "file_delivery.py").read_text(encoding="utf-8")
        self.assertEqual(delivery_py.count("reply_markup=delivery_kb"), 3)
        self.assertIn("schedule_message_deletion(", delivery_py)
        self.assertIn("append_auto_delete_notice(", delivery_py)

        search_py = (ROOT / "handlers" / "user" / "search.py").read_text(encoding="utf-8")
        self.assertIn("send_file_to_pm(", search_py)

        start_py = (ROOT / "handlers" / "user" / "start.py").read_text(encoding="utf-8")
        info_block = start_py.split("async def cb_info_from_file", 1)[1].split("\n@router.", 1)[0]
        self.assertIn("is_media_message(callback.message)", info_block)
        self.assertIn("await callback.message.answer(", info_block)
        self.assertIn("link_preview_options=_NO_PREVIEW", info_block)

    def test_info_and_developer_always_use_remote_creator_links(self) -> None:
        from keyboards.user_kb import developer_profile_keyboard, info_keyboard
        from localization.manager import LocalizationManager

        start_py = (ROOT / "handlers" / "user" / "start.py").read_text(encoding="utf-8")
        for fn_name in ("_build_info_payload", "_send_developer_profile"):
            block = start_py.split(f"async def {fn_name}", 1)[1].split("\n@router.", 1)[0]
            self.assertIn('creator_movie_group=ident["creator_movie_group"]', block)
            self.assertIn('creator_update_channel=ident["creator_update_channel"]', block)
            self.assertIn('creator_support_group=ident["creator_support_group"]', block)

        i18n = LocalizationManager("en")
        en_t = lambda key, **kw: i18n.translate("en", key, **kw)
        info_kb = info_keyboard(
            creator_movie_group="https://t.me/movie_group",
            creator_update_channel="https://t.me/update_channel",
            creator_support_group="https://t.me/support_group",
            from_file=True,
            t=en_t,
        )
        info_btns = [b for row in info_kb.inline_keyboard for b in row]
        info_texts = {b.text for b in info_btns}
        info_cbs = {getattr(b, "callback_data", None) for b in info_btns if getattr(b, "callback_data", None)}
        self.assertIn("💬 Support Group", info_texts)
        self.assertIn("👨‍💻 Developer", info_texts)
        self.assertIn("msg:close", info_cbs)

        dev_kb = developer_profile_keyboard(
            en_t,
            creator_movie_group="https://t.me/movie_group",
            creator_update_channel="https://t.me/update_channel",
            creator_support_group="https://t.me/support_group",
        )
        dev_texts = {b.text for row in dev_kb.inline_keyboard for b in row}
        self.assertIn("🎬 Movie Group", dev_texts)
        self.assertIn("📢 Update Channel", dev_texts)
        self.assertIn("💬 Support Group", dev_texts)
        self.assertIn("⬅️ Back to Info", dev_texts)

    def test_fuzzy_search_toggle_defaults_to_true(self) -> None:
        settings_py = (ROOT / "handlers" / "admin" / "settings.py").read_text(encoding="utf-8")
        self.assertIn('"fuzzy_search_enabled": True', settings_py)
        self.assertNotIn("flags.get(flag, False)", settings_py)

    def test_admin_keyboards_include_main_menu_button(self) -> None:
        admin_kb = (ROOT / "keyboards" / "admin_kb.py").read_text(encoding="utf-8")
        self.assertIn("def admin_back_keyboard()", admin_kb)
        self.assertGreaterEqual(admin_kb.count('callback_data="menu:home"'), 4)
        self.assertIn('callback_data="admin:creator"', admin_kb)
        self.assertIn('callback_data="export:json"', admin_kb)
        self.assertIn('callback_data="deleteall:prompt"', admin_kb)
        self.assertIn('callback_data="resetdb:prompt"', admin_kb)
        self.assertIn('callback_data="users:list:1"', admin_kb)

    def test_user_help_text_hides_admin_commands(self) -> None:
        forbidden = ("/admin", "/deleteall", "/resetdb", "/exportfiles", "/block", "/deleteuser")
        for lang_code, catalog in TRANSLATIONS.items():
            help_body = catalog["help_text"]
            for cmd in ("/start", "/search", "/top", "/account", "/history", "/plans", "/about"):
                self.assertIn(cmd, help_body, f"{cmd} missing from help_text for '{lang_code}'")
            for adm_cmd in forbidden:
                self.assertNotIn(adm_cmd, help_body, f"Admin command {adm_cmd} leaked into '{lang_code}' help_text")

    def test_help_categories_and_admin_owner_sections_all_languages(self) -> None:
        from handlers.user.start import _build_help_body
        from localization.manager import LocalizationManager

        i18n = LocalizationManager("en")
        required_user = (
            "/start", "/help", "/about", "/developer",
            "/search", "/top", "/trending", "/latest", "/tmdb",
            "/account", "/history", "/language", "/settings", "/plans", "/myplan",
            "/freecredits", "/invite", "/referral", "/claim", "/redeem",
            "/cancel",
        )
        required_admin = ("/admin", "/stats", "/genpromo", "/broadcast", "/index", "/reindex", "/logs")
        required_owner = ("/addadmin", "/removeadmin", "/backup", "/restore", "/resetdb")

        for lang_code in ("en", "hi", "bn", "as"):
            tr_fn = lambda _key, /, _lc=lang_code, **kw: i18n.translate(_lc, _key, **kw)
            user_help = _build_help_body(tr_fn, is_admin=False, is_owner=False)
            admin_help = _build_help_body(tr_fn, is_admin=True, is_owner=False)
            owner_help = _build_help_body(tr_fn, is_admin=True, is_owner=True)

            for cmd in required_user:
                self.assertIn(cmd, user_help, f"{cmd} missing in {lang_code} user help")
            for cmd in required_admin:
                self.assertNotIn(cmd, user_help, f"{cmd} leaked in {lang_code} user help")
                self.assertIn(cmd, admin_help, f"{cmd} missing in {lang_code} admin help")
            for cmd in required_owner:
                self.assertNotIn(cmd, admin_help, f"{cmd} leaked in {lang_code} non-owner admin help")
                self.assertIn(cmd, owner_help, f"{cmd} missing in {lang_code} owner help")
            self.assertLessEqual(len(owner_help), 4096, f"Owner help exceeds Telegram 4096 limit in {lang_code}")

    def test_developer_card_disclaimer_and_caption_limit_all_languages(self) -> None:
        from html.parser import HTMLParser
        from localization.manager import LocalizationManager

        class _TagChecker(HTMLParser):
            def __init__(self) -> None:
                super().__init__()
                self.stack: list[str] = []

            def handle_starttag(self, tag: str, attrs) -> None:
                self.stack.append(tag)

            def handle_endtag(self, tag: str) -> None:
                if not self.stack or self.stack[-1] != tag:
                    raise AssertionError(f"Mismatched closing tag </{tag}> with stack {self.stack}")
                self.stack.pop()

        i18n = LocalizationManager("en")
        creator_link = '<a href="https://t.me/raj_dev_01">@raj_dev_01</a>'
        markers = {
            "en": ("Disclaimer &amp; License", "educational purposes", "MIT License", "© 2027 All Rights Reserved."),
            "hi": ("डिस्क्लेमर और लाइसेंस", "एजुकेशनल", "MIT लाइसेंस", "© 2027 All Rights Reserved."),
            "bn": ("ডিসক্লেইমার ও লাইসেন্স", "শিক্ষামূলক", "MIT লাইসেন্সের", "© 2027 All Rights Reserved."),
            "as": ("ডিছক্লেইমাৰ আৰু লাইচেন্স", "শৈক্ষিক", "MIT লাইচেন্সৰ", "© 2027 All Rights Reserved."),
        }
        for lang_code, expected_phrases in markers.items():
            caption = i18n.translate(
                lang_code,
                "developer_card_text",
                creator_link=creator_link,
                bot_name="Advance Auto-Filter Bot",
                bot_version="2.5.0",
            )
            self.assertLessEqual(len(caption), 1024, f"developer_card_text exceeds 1024 chars in {lang_code}")
            self.assertIn(creator_link, caption)
            for phrase in expected_phrases:
                self.assertIn(phrase, caption, f"Missing phrase {phrase!r} in {lang_code} developer_card_text")
            checker = _TagChecker()
            checker.feed(caption)
            self.assertEqual(checker.stack, [], f"Unclosed HTML tags in {lang_code} developer_card_text: {checker.stack}")

    def test_free_credits_voice_guide_independent_600s_cooldown(self) -> None:
        import asyncio
        import os
        import types
        from unittest.mock import AsyncMock, MagicMock, patch

        from config import load_settings
        from handlers.user.growth import cb_free_credits_menu, cmd_free_credits
        from handlers.user.payments import (
            _FREE_CREDITS_VOICE_PATH,
            _VOICE_FILE_ID_CACHE,
            _VOICE_LAST_SENT_AT,
            cb_premium_menu,
            cb_topup_menu,
        )
        from database.collections import DEFAULT_PLANS

        self.assertTrue(_FREE_CREDITS_VOICE_PATH.is_file())
        self.assertGreater(_FREE_CREDITS_VOICE_PATH.stat().st_size, 100_000)

        env = {
            "BOT_TOKEN": "123456:TESTTOKEN",
            "OWNER_ID": "12345",
            "MONGO_URI": "mongodb://localhost:27017",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = load_settings(validate=True)

        class _PayRepos:
            async def list_plans(self, active_only: bool = True) -> list[dict]:
                return list(DEFAULT_PLANS)

            async def get_setting(self, key: str, default=None):
                return {}

            async def get_extra_searches(self, user_id: int) -> int:
                return 0

        async def _run() -> None:
            _VOICE_FILE_ID_CACHE.clear()
            _VOICE_LAST_SENT_AT.clear()
            sent_fc = types.SimpleNamespace(audio=types.SimpleNamespace(file_id="FID_FREE_CREDITS"))
            sent_prem = types.SimpleNamespace(audio=types.SimpleNamespace(file_id="FID_RAJ"))
            sent_top = types.SimpleNamespace(audio=types.SimpleNamespace(file_id="FID_DEV"))

            msg_fc = types.SimpleNamespace(
                answer=AsyncMock(),
                answer_audio=AsyncMock(return_value=sent_fc),
                from_user=types.SimpleNamespace(id=77),
            )
            cb_fc = types.SimpleNamespace(from_user=types.SimpleNamespace(id=77), message=msg_fc, answer=AsyncMock())
            msg_prem = types.SimpleNamespace(answer_audio=AsyncMock(return_value=sent_prem))
            cb_prem = types.SimpleNamespace(from_user=types.SimpleNamespace(id=77), message=msg_prem, answer=AsyncMock())
            msg_top = types.SimpleNamespace(answer_audio=AsyncMock(return_value=sent_top))
            cb_top = types.SimpleNamespace(from_user=types.SimpleNamespace(id=77), message=msg_top, answer=AsyncMock())

            from handlers.user.growth import _send_free_credits_voice
            from handlers.user.payments import _PREMIUM_VOICE_PATH, _TOPUP_VOICE_PATH, _send_promo_audio

            with patch("handlers.user.growth.safe_edit_or_send", new=AsyncMock()), patch(
                "handlers.user.growth.is_media_message", return_value=False
            ), patch("handlers.user.payments.safe_edit_or_send", new=AsyncMock()), patch(
                "handlers.user.payments.render_screen", new=AsyncMock()
            ):
                # Opening screens must NEVER auto-send audio
                await cb_premium_menu(cb_prem, cfg, _PayRepos(), lambda k, **kw: k)  # type: ignore[arg-type]
                await cb_topup_menu(cb_top, cfg, _PayRepos(), lambda k, **kw: k)  # type: ignore[arg-type]
                await cb_free_credits_menu(cb_fc, cfg, lambda k, **kw: k)
                await cmd_free_credits(msg_fc, cfg, lambda k, **kw: k)
                msg_prem.answer_audio.assert_not_awaited()
                msg_top.answer_audio.assert_not_awaited()
                msg_fc.answer_audio.assert_not_awaited()

                # Trigger all three helpers directly for the same user — none may block the others!
                await _send_promo_audio(cb_prem, path=_PREMIUM_VOICE_PATH, title="P", performer="Raj Dev", caption="c")
                await _send_promo_audio(cb_top, path=_TOPUP_VOICE_PATH, title="T", performer="Raj Dev", caption="c")
                await _send_free_credits_voice(cb_fc, cfg, lambda k, **kw: k)
                await _send_free_credits_voice(msg_fc, cfg, lambda k, **kw: k)

                self.assertEqual(msg_prem.answer_audio.await_count, 1)
                self.assertEqual(msg_top.answer_audio.await_count, 1)
                self.assertEqual(msg_fc.answer_audio.await_count, 1)
                self.assertIn((77, "free_credits"), _VOICE_LAST_SENT_AT)
                self.assertIn((77, "premium_guide.mp3"), _VOICE_LAST_SENT_AT)
                self.assertIn((77, "topup_guide.mp3"), _VOICE_LAST_SENT_AT)

                # After 590s still blocked
                _VOICE_LAST_SENT_AT[(77, "free_credits")] -= 590.0
                await _send_free_credits_voice(msg_fc, cfg, lambda k, **kw: k)
                self.assertEqual(msg_fc.answer_audio.await_count, 1)

                # After 601s reuses cached FID_FREE_CREDITS without affecting premium_guide/topup_guide
                _VOICE_LAST_SENT_AT[(77, "free_credits")] -= 11.0
                await _send_free_credits_voice(msg_fc, cfg, lambda k, **kw: k)
                self.assertEqual(msg_fc.answer_audio.await_count, 2)
                self.assertEqual(msg_fc.answer_audio.call_args_list[1].kwargs["audio"], "FID_FREE_CREDITS")

                # Audio send error must never crash helper or /freecredits
                msg_err = types.SimpleNamespace(
                    answer=AsyncMock(),
                    answer_audio=AsyncMock(side_effect=RuntimeError("boom")),
                    from_user=types.SimpleNamespace(id=88),
                )
                await cmd_free_credits(msg_err, cfg, lambda k, **kw: k)
                await _send_free_credits_voice(msg_err, cfg, lambda k, **kw: k)
                self.assertEqual(msg_err.answer.await_count, 1)

            _VOICE_FILE_ID_CACHE.clear()
            _VOICE_LAST_SENT_AT.clear()

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
