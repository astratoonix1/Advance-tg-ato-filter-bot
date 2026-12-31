# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""User router exports with free-text search router registered last."""

from __future__ import annotations

from aiogram import Router

from handlers.user import account, discovery, fonts, growth, payments, search, start, stream

user_router = Router(name="user_root")
user_router.include_router(start.router)
user_router.include_router(discovery.router)
user_router.include_router(account.router)
user_router.include_router(fonts.router)
user_router.include_router(growth.router)
user_router.include_router(payments.router)
user_router.include_router(stream.router)
# Search includes the catch-all plain-text auto-filter handler, so mount it last
user_router.include_router(search.router)

__all__ = ["user_router"]

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
