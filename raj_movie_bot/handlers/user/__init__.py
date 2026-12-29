# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""User router exports with free-text search router registered last."""

from __future__ import annotations

from aiogram import Router

from handlers.user import account, discovery, payments, search, start

user_router = Router(name="user_root")
user_router.include_router(start.router)
user_router.include_router(discovery.router)
user_router.include_router(account.router)
user_router.include_router(payments.router)
# Search includes the catch-all plain-text auto-filter handler, so mount it last
user_router.include_router(search.router)

__all__ = ["user_router"]
