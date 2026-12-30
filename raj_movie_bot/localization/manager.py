# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Runtime translation manager supporting MongoDB admin overrides."""

from __future__ import annotations

from typing import Any

from localization.strings import TRANSLATIONS

SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "hi": "हिन्दी (Hindi)",
    "bn": "বাংলা (Bengali)",
    "as": "অসমীয়া (Assamese)",
}


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class LocalizationManager:
    """Resolves localized strings with admin DB overrides and safe EN fallback."""

    def __init__(self, default_language: str = "en") -> None:
        self._default_language = default_language if default_language in TRANSLATIONS else "en"
        self._overrides: dict[str, dict[str, str]] = {}

    def load_overrides(self, overrides: dict[str, Any] | None) -> None:
        cleaned: dict[str, dict[str, str]] = {}
        if isinstance(overrides, dict):
            for lang, mapping in overrides.items():
                if lang in TRANSLATIONS and isinstance(mapping, dict):
                    cleaned[lang] = {str(k): str(v) for k, v in mapping.items()}
        self._overrides = cleaned

    def normalize_lang(self, lang: str | None) -> str:
        code = (lang or "").strip().lower()
        return code if code in TRANSLATIONS else self._default_language

    def translate(self, lang: str | None, key: str, **kwargs: object) -> str:
        code = self.normalize_lang(lang)
        template = (
            self._overrides.get(code, {}).get(key)
            or TRANSLATIONS.get(code, {}).get(key)
            or self._overrides.get("en", {}).get(key)
            or TRANSLATIONS["en"].get(key)
            or key
        )
        if not kwargs:
            return template
        try:
            return template.format(**kwargs)
        except (KeyError, ValueError):
            return template


def tr(t: Any | None, key: str, default: str = "", **kwargs: object) -> str:
    """Resolve a localized string via translator t, falling back to default (EN) or key."""
    if t is None:
        tpl = default or TRANSLATIONS["en"].get(key) or key
        try:
            return tpl.format(**kwargs) if kwargs else tpl
        except (KeyError, ValueError):
            return tpl
    val = t(key, **kwargs)
    if not val or val == key:
        tpl = default or TRANSLATIONS["en"].get(key) or key
        try:
            return tpl.format(**kwargs) if kwargs else tpl
        except (KeyError, ValueError):
            return tpl
    return str(val)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
