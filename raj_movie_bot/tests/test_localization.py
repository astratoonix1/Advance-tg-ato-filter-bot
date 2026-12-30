# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests verifying full translation parity across EN, HI, BN, and AS."""

from __future__ import annotations

import re
import unittest

from localization.manager import SUPPORTED_LANGUAGES, LocalizationManager, tr
from localization.strings import TRANSLATIONS

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


class TestLocalization(unittest.TestCase):
    def test_all_four_languages_have_identical_keys_and_placeholders(self) -> None:
        expected_keys = set(TRANSLATIONS["en"].keys())
        self.assertGreater(len(expected_keys), 100)
        for code in ("hi", "bn", "as"):
            self.assertIn(code, SUPPORTED_LANGUAGES)
            self.assertEqual(
                set(TRANSLATIONS[code].keys()),
                expected_keys,
                f"Translation key mismatch for language '{code}'",
            )
            for key in sorted(expected_keys):
                en_val = TRANSLATIONS["en"][key]
                loc_val = TRANSLATIONS[code][key]
                self.assertTrue(loc_val and loc_val.strip(), f"Empty value for '{code}.{key}'")
                en_ph = set(_PLACEHOLDER_RE.findall(en_val))
                loc_ph = set(_PLACEHOLDER_RE.findall(loc_val))
                self.assertEqual(
                    loc_ph,
                    en_ph,
                    f"Placeholder mismatch for '{code}.{key}': expected {en_ph}, got {loc_ph}",
                )

    def test_key_menus_and_new_features_are_translated(self) -> None:
        mgr = LocalizationManager(default_language="en")
        required_localized = (
            "btn_free_credits",
            "btn_invite",
            "btn_bonus",
            "btn_redeem",
            "btn_info_rules",
            "btn_request_movie",
            "btn_popular",
            "free_credits_hub_text",
            "free_credits_info_text",
            "referral_screen_text",
            "claim_day_text",
            "redeem_prompt_text",
            "req_submitted_text",
            "req_duplicate_text",
            "req_error_text",
            "top_searches_text",
            "more_menu_text",
        )
        for code in ("hi", "bn", "as"):
            for key in required_localized:
                self.assertNotEqual(
                    mgr.translate(code, key),
                    mgr.translate("en", key),
                    f"'{code}.{key}' appears untranslated (identical to EN)",
                )

    def test_manager_override_and_fallback(self) -> None:
        mgr = LocalizationManager(default_language="en")
        mgr.load_overrides({"hi": {"btn_search": "Custom Search HI"}})
        self.assertEqual(mgr.translate("hi", "btn_search"), "Custom Search HI")
        self.assertEqual(mgr.translate("unknown", "lang_name"), "English")
        self.assertIn("Raj", mgr.translate("en", "welcome_greeting", name="Raj"))
        # tr() falls back gracefully when a test stub returns the raw key
        self.assertEqual(tr(lambda k, **kw: k, "btn_invite", "🎁 Invite"), "🎁 Invite")


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
