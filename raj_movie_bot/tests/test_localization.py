# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests verifying full translation parity across EN, HI, BN, and AS."""

from __future__ import annotations

import re
import sys
import types
import unittest
import xml.etree.ElementTree as ET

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

    def test_lang_and_key_placeholders_do_not_collide(self) -> None:
        """Regression: translate() / tr() must accept lang= and key= kwargs without TypeError."""
        mgr = LocalizationManager(default_language="en")
        mgr.load_overrides({"en": {"_test_key_ph": "Key={key} Lang={lang}"}})
        for code in SUPPORTED_LANGUAGES:
            translator = lambda _k, /, _c=code, **kw: mgr.translate(_c, _k, **kw)
            acc_lang = tr(translator, "account_language", lang=SUPPORTED_LANGUAGES[code])
            self.assertIn(SUPPORTED_LANGUAGES[code], acc_lang)
            rating = tr(translator, "movie_card_rating", rating="8.5", lang="EN")
            self.assertIn("8.5", rating)
            self.assertIn("EN", rating)
            selected = tr(translator, "language_selected", lang=SUPPORTED_LANGUAGES[code])
            self.assertIn(SUPPORTED_LANGUAGES[code], selected)
            settings = tr(translator, "settings_text", lang=SUPPORTED_LANGUAGES[code])
            self.assertIn(SUPPORTED_LANGUAGES[code], settings)

        # Verify custom {key} and {lang} placeholders together
        self.assertEqual(
            mgr.translate("en", "_test_key_ph", key="ABC", lang="HI"),
            "Key=ABC Lang=HI",
        )
        self.assertEqual(
            tr(lambda _k, /, **kw: mgr.translate("en", _k, **kw), "_test_key_ph", "", key="X", lang="BN"),
            "Key=X Lang=BN",
        )

    def test_i18n_middleware_positional_key_arg(self) -> None:
        """Regression: I18nMiddleware's injected t() must allow key= and lang= kwargs."""
        import asyncio
        import importlib.util
        from pathlib import Path

        aiogram = sys.modules.get("aiogram")
        created_aiogram = aiogram is None
        if created_aiogram:
            aiogram = types.ModuleType("aiogram")
            sys.modules["aiogram"] = aiogram
        added_bm = not hasattr(aiogram, "BaseMiddleware")
        if added_bm:
            aiogram.BaseMiddleware = object

        types_mod = sys.modules.get("aiogram.types")
        created_types = types_mod is None
        if created_types:
            types_mod = types.ModuleType("aiogram.types")
            sys.modules["aiogram.types"] = types_mod
        added_to = not hasattr(types_mod, "TelegramObject")
        if added_to:
            types_mod.TelegramObject = object

        try:
            i18n_path = Path(__file__).resolve().parent.parent / "middlewares" / "i18n.py"
            spec = importlib.util.spec_from_file_location("_test_middlewares_i18n", i18n_path)
            assert spec is not None and spec.loader is not None
            i18n_mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(i18n_mod)

            mgr = LocalizationManager(default_language="en")
            mgr.load_overrides({"hi": {"_kw_check": "k={key} l={lang}"}})
            mw = i18n_mod.I18nMiddleware(mgr)
            captured: dict[str, object] = {}

            async def _handler(_event: object, data: dict[str, object]) -> None:
                captured.update(data)

            asyncio.run(mw(_handler, object(), {"user_lang": "hi"}))
            t_fn = captured["t"]
            self.assertEqual(t_fn("_kw_check", key="ok", lang="hi"), "k=ok l=hi")
            self.assertIn("हिन्दी", t_fn("account_language", lang="हिन्दी"))
        finally:
            if added_bm:
                delattr(aiogram, "BaseMiddleware")
            if added_to:
                delattr(types_mod, "TelegramObject")
            if created_aiogram:
                sys.modules.pop("aiogram", None)
            if created_types:
                sys.modules.pop("aiogram.types", None)

    def test_safe_fallback_and_warning_logs_on_errors(self) -> None:
        mgr = LocalizationManager(default_language="en")
        with self.assertLogs("localization.manager", level="WARNING") as cm:
            self.assertEqual(mgr.translate("en", "nonexistent_key_xyz"), "nonexistent_key_xyz")
            # Missing placeholder -> returns raw template instead of KeyError
            raw_missing = mgr.translate("en", "account_language", wrong="x")
            self.assertIn("{lang}", raw_missing)
            # Wrong placeholder value causing ValueError on format
            mgr.load_overrides({"en": {"_bad_fmt": "Value {num:d}"}})
            self.assertEqual(mgr.translate("en", "_bad_fmt", num="oops"), "Value {num:d}")
            # Translator callable raising TypeError/RuntimeError -> safe fallback
            def _boom(_k: str, /, **kw: object) -> str:
                raise TypeError("boom")
            self.assertEqual(
                tr(_boom, "account_language", "• Language: <b>{lang}</b>", lang="Hindi"),
                "• Language: <b>Hindi</b>",
            )
            # Empty string returned by translator -> fallback
            self.assertEqual(
                tr(lambda _k, /, **kw: "", "btn_search", "🔍 Search"),
                "🔍 Search",
            )
        joined = "\n".join(cm.output)
        self.assertIn("Missing translation key", joined)
        self.assertIn("Translation format error", joined)
        self.assertIn("Translator call failed", joined)
        self.assertIn("Empty translation returned", joined)

    def test_all_keys_and_movie_card_render_valid_html_in_all_languages(self) -> None:
        from tmdb.formatter import format_movie_card

        mgr = LocalizationManager(default_language="en")
        movie = {
            "id": 634649,
            "title": "Spider-Man <No Way> & Home",
            "release_date": "2021-12-17",
            "vote_average": 8.3,
            "original_language": "en",
            "runtime": 148,
            "genres": [{"name": "Action & Sci-Fi"}],
            "overview": "Peter asks Doctor Strange <help> & things break.",
        }
        for code in SUPPORTED_LANGUAGES:
            translator = lambda _k, /, _c=code, **kw: mgr.translate(_c, _k, **kw)
            card = format_movie_card(movie, available_files=3, t=translator)
            ET.fromstring(f"<root>{card}</root>")
            self.assertIn("8.3", card)
            self.assertIn("EN", card)

            for key, tpl in TRANSLATIONS[code].items():
                phs = _PLACEHOLDER_RE.findall(tpl)
                kw = {p: f"v_{p}" for p in phs}
                rendered = mgr.translate(code, key, **kw)
                self.assertTrue(rendered, f"Empty render for {code}.{key}")
                for p in phs:
                    self.assertNotIn(f"{{{p}}}", rendered, f"Unresolved {{{p}}} in {code}.{key}")
                # Check Telegram HTML tag balance for any string containing HTML tags
                if "<" in tpl and ">" in tpl:
                    ET.fromstring(f"<root>{rendered}</root>")

    def test_account_and_movie_card_with_html_special_chars(self) -> None:
        mgr = LocalizationManager(default_language="en")
        for code in SUPPORTED_LANGUAGES:
            translator = lambda _k, /, _c=code, **kw: mgr.translate(_c, _k, **kw)
            lines = [
                tr(translator, "account_title"),
                tr(translator, "account_name", name="Raj &amp; &lt;Dev&gt;"),
                tr(translator, "account_username", username="@raj_dev"),
                tr(translator, "account_user_id", user_id=12345),
                tr(translator, "account_plan_tier", badge="FREE"),
                tr(translator, "account_used_today", used=1, limit=3),
                tr(translator, "account_remaining", remaining=2),
                tr(translator, "account_extra_balance", balance=5),
                tr(translator, "account_stream_locked"),
                tr(translator, "account_quota_resets", reset_note="12:00 AM IST"),
                tr(translator, "account_premium_expiry", expiry="N/A"),
                tr(translator, "account_language", lang=SUPPORTED_LANGUAGES[code]),
            ]
            body = "\n".join(lines)
            ET.fromstring(f"<root>{body}</root>")
            self.assertIn(SUPPORTED_LANGUAGES[code], body)



if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
