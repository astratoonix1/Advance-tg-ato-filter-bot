# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Authentication, profile upsert, role resolution, and ban enforcement middleware."""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from config import Settings
from database.repositories import DatabaseRepositories
from localization.manager import LocalizationManager


class AuthContextMiddleware(BaseMiddleware):
    """Attaches user_doc, is_admin, is_owner, and blocks banned users early."""

    def __init__(
        self,
        repos: DatabaseRepositories,
        settings: Settings,
        i18n: LocalizationManager,
    ) -> None:
        self._repos = repos
        self._settings = settings
        self._i18n = i18n

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user is None or user.is_bot:
            return await handler(event, data)

        user_doc = await self._repos.upsert_user(
            user_id=user.id,
            first_name=user.first_name or "User",
            last_name=user.last_name or "",
            username=user.username or "",
            default_language=self._settings.default_language,
        )
        is_owner = user.id == self._settings.owner_id
        is_admin = is_owner or user.id in self._settings.all_admin_ids or await self._repos.is_admin(user.id)

        data["user_doc"] = user_doc
        data["is_owner"] = is_owner
        data["is_admin"] = is_admin
        data["user_lang"] = self._i18n.normalize_lang(user_doc.get("language"))

        if user_doc.get("is_banned") and not is_admin:
            text = self._i18n.translate(data["user_lang"], "banned_notice")
            if isinstance(event, Message):
                await event.answer(text)
            elif isinstance(event, CallbackQuery):
                await event.answer(text, show_alert=True)
            return None

        return await handler(event, data)
