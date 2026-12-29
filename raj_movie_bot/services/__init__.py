# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Application service layer exports."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from services.ai_messages import GeminiMessageService, get_friendly_message
    from services.auto_delete import (
        append_auto_delete_notice,
        format_auto_delete_notice,
        schedule_message_deletion,
        sweep_due_deletions,
    )
    from services.broadcaster import BroadcasterService
    from services.cache import CacheService
    from services.exporter import write_plain_json_exports
    from services.file_delivery import build_file_caption, deliver_indexed_file
    from services.force_sub import ForceSubscribeService
    from services.premium import PremiumService
    from services.scheduler import BotScheduler
    from services.stats import StatsService
    from services.update_channel import publish_new_upload_to_update_channel

__all__ = [
    "BotScheduler",
    "BroadcasterService",
    "CacheService",
    "ForceSubscribeService",
    "GeminiMessageService",
    "PremiumService",
    "StatsService",
    "append_auto_delete_notice",
    "build_file_caption",
    "deliver_indexed_file",
    "format_auto_delete_notice",
    "get_friendly_message",
    "publish_new_upload_to_update_channel",
    "schedule_message_deletion",
    "sweep_due_deletions",
    "write_plain_json_exports",
]

_EXPORTS = {
    "BotScheduler": ("services.scheduler", "BotScheduler"),
    "BroadcasterService": ("services.broadcaster", "BroadcasterService"),
    "CacheService": ("services.cache", "CacheService"),
    "ForceSubscribeService": ("services.force_sub", "ForceSubscribeService"),
    "GeminiMessageService": ("services.ai_messages", "GeminiMessageService"),
    "PremiumService": ("services.premium", "PremiumService"),
    "StatsService": ("services.stats", "StatsService"),
    "append_auto_delete_notice": ("services.auto_delete", "append_auto_delete_notice"),
    "build_file_caption": ("services.file_delivery", "build_file_caption"),
    "deliver_indexed_file": ("services.file_delivery", "deliver_indexed_file"),
    "format_auto_delete_notice": ("services.auto_delete", "format_auto_delete_notice"),
    "get_friendly_message": ("services.ai_messages", "get_friendly_message"),
    "publish_new_upload_to_update_channel": ("services.update_channel", "publish_new_upload_to_update_channel"),
    "schedule_message_deletion": ("services.auto_delete", "schedule_message_deletion"),
    "sweep_due_deletions": ("services.auto_delete", "sweep_due_deletions"),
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
