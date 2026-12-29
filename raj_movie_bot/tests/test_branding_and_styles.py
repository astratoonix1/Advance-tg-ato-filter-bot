# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Unit tests verifying permanent @raj_dev_01 attribution and colorful Telegram button styles."""

from __future__ import annotations

import ast
import pathlib
import unittest

import branding
from keyboards.styles import STYLE_BLUE, STYLE_GREEN, STYLE_RED, VALID_BUTTON_STYLES


class TestBrandingAndButtonStyles(unittest.TestCase):
    def test_branding_constants(self) -> None:
        self.assertEqual(branding.DEVELOPER_HANDLE, "raj_dev_01")
        self.assertEqual(branding.DEVELOPER_USERNAME, "@raj_dev_01")
        self.assertIn("https://t.me/raj_dev_01", branding.DEVELOPER_URL)
        self.assertIn("raj_dev_01", branding.CREDIT_FOOTER)

    def test_ensure_developer_credit_preserves_attribution(self) -> None:
        custom = "Custom About Message"
        result = branding.ensure_developer_credit(custom)
        self.assertIn("Custom About Message", result)
        self.assertIn("@raj_dev_01", result)
        already = "Made by @raj_dev_01"
        self.assertEqual(branding.ensure_developer_credit(already), already)

    def test_all_python_files_contain_raj_dev_01_credit(self) -> None:
        root = pathlib.Path(__file__).resolve().parent.parent
        py_files = sorted(root.rglob("*.py"))
        missing = [
            str(path.relative_to(root))
            for path in py_files
            if "raj_dev_01" not in path.read_text(encoding="utf-8")
        ]
        self.assertEqual(missing, [], f"Missing @raj_dev_01 credit in: {missing}")

    def test_button_style_tokens_match_telegram_bot_api(self) -> None:
        self.assertEqual(STYLE_BLUE, "primary")
        self.assertEqual(STYLE_GREEN, "success")
        self.assertEqual(STYLE_RED, "danger")
        self.assertEqual(VALID_BUTTON_STYLES, {"primary", "success", "danger"})

    def test_every_inline_keyboard_button_has_color_style(self) -> None:
        root = pathlib.Path(__file__).resolve().parent.parent
        kb_files = [root / "keyboards" / "user_kb.py", root / "keyboards" / "admin_kb.py"]
        unstyled: list[str] = []
        for kb_file in kb_files:
            tree = ast.parse(kb_file.read_text(encoding="utf-8"), filename=str(kb_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "InlineKeyboardButton":
                    kw_names = {kw.arg for kw in node.keywords}
                    if "style" not in kw_names:
                        unstyled.append(f"{kb_file.name}:{node.lineno}")
        self.assertEqual(unstyled, [], f"Buttons missing color style: {unstyled}")

    def test_developer_profile_photo_exists(self) -> None:
        self.assertTrue(branding.developer_photo_exists(), "Missing raj_movie_bot/assets/developer_profile.jpg")
        header = branding.DEVELOPER_PHOTO_PATH.read_bytes()[:3]
        self.assertEqual(header, b"\xff\xd8\xff", "developer_profile.jpg must be a valid JPEG image")


if __name__ == "__main__":
    unittest.main()
