# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Filter matching authorized video or document channel media posts."""

from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import Message


class SupportedMediaFilter(BaseFilter):
    """Match Telegram messages containing indexable video or document media."""

    async def __call__(self, message: Message) -> bool:
        if message.video is not None:
            return True
        if message.document is not None:
            mime = (message.document.mime_type or "").lower()
            name = (message.document.file_name or "").lower()
            if mime.startswith("video/") or name.endswith(
                (".mkv", ".mp4", ".avi", ".mov", ".webm", ".m4v", ".wmv", ".ts")
            ):
                return True
        return False

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
