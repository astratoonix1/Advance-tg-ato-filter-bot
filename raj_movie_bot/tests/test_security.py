# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for security helpers, secret redaction, pagination, and callback encoding."""

from __future__ import annotations

import unittest
from pathlib import Path

from utils.logging_setup import redact_secrets
from utils.pagination import build_callback_data, paginate_items, parse_callback_data
from utils.security import escape_html, is_valid_url, mask_secret, safe_backup_path, sanitize_query, validate_telegram_id


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class TestSecurityAndUtils(unittest.TestCase):
    def test_redact_secrets_scrubs_tokens_and_uris(self) -> None:
        sample = (
            "bot=123456789:ABCdefGHIjklMNOpqrSTUvwxYZ012345 "
            "mongo=mongodb+srv://admin:SuperSecret123@cluster.net/db "
            "redis=redis://:redispass@host:6379/0 "
            "url=https://api.example.com?api_key=MYSECRETKEY99"
        )
        cleaned = redact_secrets(sample)
        self.assertNotIn("SuperSecret123", cleaned)
        self.assertNotIn("redispass", cleaned)
        self.assertNotIn("MYSECRETKEY99", cleaned)
        self.assertNotIn("ABCdefGHIjklMNOpqrSTUvwxYZ012345", cleaned)

    def test_escape_html_and_sanitize(self) -> None:
        self.assertEqual(escape_html("<script>alert(1)</script>"), "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertEqual(sanitize_query("  hello\x00world   test  "), "hello world test")

    def test_validate_ids_and_urls(self) -> None:
        self.assertEqual(validate_telegram_id("-1001234567890"), -1001234567890)
        self.assertIsNone(validate_telegram_id("not_an_id"))
        self.assertTrue(is_valid_url("https://t.me/rajmovieupdates"))
        self.assertTrue(is_valid_url("@rajmovieupdates"))
        self.assertFalse(is_valid_url("javascript:alert(1)"))

    def test_mask_secret_and_backup_traversal(self) -> None:
        self.assertEqual(mask_secret("abcdefghijkl"), "abcd...ijkl")
        with self.assertRaises(ValueError):
            safe_backup_path(Path("/tmp"), "../../etc/passwd")

    def test_pagination_and_callbacks(self) -> None:
        page = paginate_items(list(range(25)), page=2, per_page=8)
        self.assertEqual(page.page, 2)
        self.assertEqual(page.total_pages, 4)
        self.assertEqual(len(page.items), 8)
        self.assertTrue(page.has_prev and page.has_next)

        cb = build_callback_data("sq", "abc123", "1080p", 2)
        self.assertEqual(parse_callback_data(cb, "sq"), ["abc123", "1080p", "2"])
        with self.assertRaises(ValueError):
            build_callback_data("x", "a" * 80)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
