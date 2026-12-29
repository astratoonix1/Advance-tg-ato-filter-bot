# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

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

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
