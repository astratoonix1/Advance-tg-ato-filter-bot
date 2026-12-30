# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Injects a localized translator callable `t(key, **kwargs)` into handlers."""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from localization.manager import LocalizationManager


class I18nMiddleware(BaseMiddleware):
    def __init__(self, i18n: LocalizationManager) -> None:
        self._i18n = i18n

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        lang = self._i18n.normalize_lang(data.get("user_lang"))

        def translate(_key: str, /, **kwargs: object) -> str:
            return self._i18n.translate(lang, _key, **kwargs)

        data["i18n"] = self._i18n
        data["user_lang"] = lang
        data["t"] = translate
        return await handler(event, data)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
