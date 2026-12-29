# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Master router aggregation enforcing safe handler precedence."""

from __future__ import annotations

from aiogram import Router

from handlers.admin import admin_router
from handlers.user import user_router


def build_root_router() -> Router:
    root = Router(name="raj_movie_root")
    # Admin commands & channel indexing take precedence over free-text auto-filter search
    root.include_router(admin_router)
    root.include_router(user_router)
    return root

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
