# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests verifying full translation parity across EN, HI, BN, and AS."""

from __future__ import annotations

import unittest

from localization.manager import SUPPORTED_LANGUAGES, LocalizationManager
from localization.strings import TRANSLATIONS


class TestLocalization(unittest.TestCase):
    def test_all_four_languages_have_identical_keys(self) -> None:
        expected_keys = set(TRANSLATIONS["en"].keys())
        for code in ("hi", "bn", "as"):
            self.assertIn(code, SUPPORTED_LANGUAGES)
            self.assertEqual(
                set(TRANSLATIONS[code].keys()),
                expected_keys,
                f"Translation key mismatch for language '{code}'",
            )

    def test_manager_override_and_fallback(self) -> None:
        mgr = LocalizationManager(default_language="en")
        mgr.load_overrides({"hi": {"btn_search": "Custom Search HI"}})
        self.assertEqual(mgr.translate("hi", "btn_search"), "Custom Search HI")
        self.assertEqual(mgr.translate("unknown", "lang_name"), "English")
        self.assertIn("Raj", mgr.translate("en", "welcome_greeting", name="Raj"))


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
