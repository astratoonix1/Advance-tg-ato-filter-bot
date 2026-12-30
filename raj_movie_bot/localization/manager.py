# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Runtime translation manager supporting MongoDB admin overrides."""

from __future__ import annotations

import logging
from typing import Any

from localization.strings import TRANSLATIONS

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "hi": "हिन्दी (Hindi)",
    "bn": "বাংলা (Bengali)",
    "as": "অসমীয়া (Assamese)",
}


def _safe_format(template: str, kwargs: dict[str, object], *, context: str) -> str:
    """Format a translation template safely, logging a warning and returning raw template on error."""
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except (KeyError, ValueError, IndexError) as exc:
        logger.warning("Translation format error for '%s' (%s: %s); returning unformatted template.", context, type(exc).__name__, exc)
        return template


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

    def translate(self, _lang: str | None, _key: str, /, **kwargs: object) -> str:
        code = self.normalize_lang(_lang)
        template = (
            self._overrides.get(code, {}).get(_key)
            or TRANSLATIONS.get(code, {}).get(_key)
            or self._overrides.get("en", {}).get(_key)
            or TRANSLATIONS["en"].get(_key)
        )
        if template is None:
            logger.warning("Missing translation key '%s' for lang='%s'.", _key, code)
            return _key
        return _safe_format(template, kwargs, context=f"{code}.{_key}")


def tr(_t: Any | None, _key: str, _default: str = "", /, **kwargs: object) -> str:
    """Resolve a localized string via translator _t with safe fallback and warning logs.

    Parameters are positional-only so template placeholders like ``{lang}``,
    ``{key}``, ``{t}``, or ``{default}`` never collide with function arguments.
    """
    fallback_tpl = _default or TRANSLATIONS["en"].get(_key) or _key
    if _t is None:
        if not _default and _key not in TRANSLATIONS["en"]:
            logger.warning("Missing translation key '%s' (no translator provided).", _key)
        return _safe_format(fallback_tpl, kwargs, context=f"fallback.{_key}")
    try:
        val = _t(_key, **kwargs)
    except Exception as exc:
        logger.warning(
            "Translator call failed for key='%s' (%s: %s); using fallback.",
            _key,
            type(exc).__name__,
            exc,
        )
        return _safe_format(fallback_tpl, kwargs, context=f"fallback.{_key}")
    if not val or val == _key:
        if not val:
            logger.warning("Empty translation returned for key='%s'; using fallback.", _key)
        return _safe_format(fallback_tpl, kwargs, context=f"fallback.{_key}")
    return str(val)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
