# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Application service layer exports."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from services.broadcaster import BroadcasterService
    from services.cache import CacheService
    from services.exporter import write_plain_json_exports
    from services.force_sub import ForceSubscribeService
    from services.premium import PremiumService
    from services.scheduler import BotScheduler
    from services.stats import StatsService

__all__ = [
    "BotScheduler",
    "BroadcasterService",
    "CacheService",
    "ForceSubscribeService",
    "PremiumService",
    "StatsService",
    "write_plain_json_exports",
]

_EXPORTS = {
    "BotScheduler": ("services.scheduler", "BotScheduler"),
    "BroadcasterService": ("services.broadcaster", "BroadcasterService"),
    "CacheService": ("services.cache", "CacheService"),
    "ForceSubscribeService": ("services.force_sub", "ForceSubscribeService"),
    "PremiumService": ("services.premium", "PremiumService"),
    "StatsService": ("services.stats", "StatsService"),
    "write_plain_json_exports": ("services.exporter", "write_plain_json_exports"),
}


def __getattr__(name: str):
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attr_name = target
    import importlib

    module = importlib.import_module(module_name)
    return getattr(module, attr_name)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
