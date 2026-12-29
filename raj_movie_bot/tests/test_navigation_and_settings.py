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
        self.assertIn("safe_edit_or_send(callback, text, reply_markup=back_home_keyboard(t))", start_py)
        self.assertIn("safe_edit_or_send(callback, caption, reply_markup=kb)", start_py)
        self.assertIn("top_searches_keyboard(t)", start_py)
        self.assertIn("LinkPreviewOptions(is_disabled=True)", start_py)
        self.assertNotIn("Python 3.12", start_py)

        payments_py = (ROOT / "handlers" / "admin" / "payments.py").read_text(encoding="utf-8")
        self.assertIn("safe_edit_caption_or_text(", payments_py)
        self.assertIn("admin_back_keyboard()", payments_py)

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
