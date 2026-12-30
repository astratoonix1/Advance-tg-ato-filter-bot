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
        self.assertIn("Bot Status:", fn_block)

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
        self.assertIn("ℹ️ Info", main_texts)
        self.assertIn("➕ More", main_texts)
        self.assertIn("menu:premium", main_cbs)
        self.assertIn("menu:info", main_cbs)
        self.assertIn("menu:more", main_cbs)
        self.assertNotIn("💬 Support Group", main_texts)
        self.assertNotIn("Help & About", main_texts)

        more_kb = more_menu_keyboard(en_t)
        more_texts = {b.text for row in more_kb.inline_keyboard for b in row}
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
        self.assertTrue(any(b.text == "ℹ️ Info" and b.callback_data == "info:creator" for b in deliv_btns))
        self.assertTrue(any(b.text == "🎬 Movie Group" for b in deliv_btns))
        self.assertTrue(any(b.text == "📢 Update Channel" for b in deliv_btns))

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


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
