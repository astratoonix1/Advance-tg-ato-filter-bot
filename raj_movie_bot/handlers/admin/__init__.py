# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin router aggregation enforcing IsAdminFilter on every admin handler."""

from __future__ import annotations

from aiogram import Router

from filters.admin import IsAdminFilter
from handlers.admin import (
    broadcast,
    channels,
    dashboard,
    indexing,
    maintenance,
    payments,
    promos,
    settings,
    trial,
    users,
)

admin_router = Router(name="admin_root")
# Indexing router handles authorized channel_post updates separately
admin_router.include_router(indexing.channel_router)

protected_router = Router(name="admin_protected")
protected_router.message.filter(IsAdminFilter())
protected_router.callback_query.filter(IsAdminFilter())

protected_router.include_router(dashboard.router)
protected_router.include_router(channels.router)
protected_router.include_router(indexing.router)
protected_router.include_router(users.router)
protected_router.include_router(payments.router)
protected_router.include_router(promos.router)
protected_router.include_router(broadcast.router)
protected_router.include_router(settings.router)
protected_router.include_router(trial.router)
protected_router.include_router(maintenance.router)

admin_router.include_router(protected_router)

__all__ = ["admin_router"]

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
