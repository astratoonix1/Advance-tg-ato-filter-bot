# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Multi-language localization package exports (EN, HI, BN, AS)."""

from localization.manager import SUPPORTED_LANGUAGES, LocalizationManager
from localization.strings import TRANSLATIONS

__all__ = ["LocalizationManager", "SUPPORTED_LANGUAGES", "TRANSLATIONS"]
