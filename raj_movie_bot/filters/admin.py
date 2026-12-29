# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Server-side authorization filters for Owner and Admin commands/callbacks."""

from __future__ import annotations

from typing import Any

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

from config import Settings
from database.repositories import DatabaseRepositories


class IsOwnerFilter(BaseFilter):
    """Allow execution strictly for the configured Owner ID."""

    async def __call__(self, event: Message | CallbackQuery, settings: Settings) -> bool:
        user = event.from_user
        return user is not None and user.id == settings.owner_id


class IsAdminFilter(BaseFilter):
    """Verify server-side admin role via config + MongoDB admins collection."""

    async def __call__(
        self,
        event: Message | CallbackQuery,
        settings: Settings,
        repos: DatabaseRepositories,
        **_: Any,
    ) -> bool:
        user = event.from_user
        if user is None:
            return False
        if user.id in settings.all_admin_ids:
            return True
        return await repos.is_admin(user.id)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
