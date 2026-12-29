# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Maintenance mode filter allowing admins through while blocking regular traffic."""

from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

from database.repositories import DatabaseRepositories


class NotMaintenanceFilter(BaseFilter):
    async def __call__(
        self,
        event: Message | CallbackQuery,
        repos: DatabaseRepositories,
        is_admin: bool = False,
    ) -> bool:
        if is_admin:
            return True
        flags = await repos.get_setting("runtime_flags", {}) or {}
        return not bool(flags.get("maintenance_mode", False))
