# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests verifying creator attribution, remote-assembled handle, banner, and button styles."""

from __future__ import annotations

import ast
import pathlib
import unittest

import branding
from keyboards.styles import STYLE_BLUE, STYLE_GREEN, STYLE_RED, VALID_BUTTON_STYLES


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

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

    def test_no_plain_creator_handle_in_runtime_python_literals(self) -> None:
        root = pathlib.Path(__file__).resolve().parent.parent
        hits: list[str] = []
        for path in sorted(root.rglob("*.py")):
            if "tests" in path.parts:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            doc_ids: set[int] = set()
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    if (
                        node.body
                        and isinstance(node.body[0], ast.Expr)
                        and isinstance(node.body[0].value, ast.Constant)
                        and isinstance(node.body[0].value.value, str)
                    ):
                        doc_ids.add(id(node.body[0].value))
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in doc_ids:
                    if "raj_dev_01" in node.value.lower():
                        hits.append(f"{path.relative_to(root)}:{node.lineno}")
        self.assertEqual(hits, [], f"Found plain handle literal in runtime code: {hits}")

    def test_all_python_files_contain_attribution_markers(self) -> None:
        root = pathlib.Path(__file__).resolve().parent.parent
        py_files = sorted(root.rglob("*.py"))
        missing = [
            str(path.relative_to(root))
            for path in py_files
            if "# Original Creator & Author :" not in path.read_text(encoding="utf-8")
            or "[ATTRIBUTION NOTICE]" not in path.read_text(encoding="utf-8")
        ]
        self.assertEqual(missing, [], f"Missing attribution header markers in: {missing}")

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

    def test_banner_and_developer_photos_exist(self) -> None:
        self.assertTrue(branding.banner_photo_exists(), "Missing raj_movie_bot/assets/banner.jpg")
        self.assertEqual(branding.BANNER_PHOTO_PATH.read_bytes()[:3], b"\xff\xd8\xff", "banner.jpg must be JPEG")
        self.assertTrue(branding.developer_photo_exists(), "Missing raj_movie_bot/assets/developer_profile.jpg")
        self.assertEqual(branding.DEVELOPER_PHOTO_PATH.read_bytes()[:3], b"\xff\xd8\xff", "developer_profile.jpg must be JPEG")


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
