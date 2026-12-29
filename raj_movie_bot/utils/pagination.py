# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Generic pagination helper and Telegram 64-byte callback data encoder."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Generic, List, Sequence, TypeVar

T = TypeVar("T")

TELEGRAM_MAX_CALLBACK_BYTES = 64


@dataclass(frozen=True)
class PageResult(Generic[T]):
    """Represents a single bounded slice of items."""

    items: List[T]
    page: int
    total_pages: int
    total_items: int
    per_page: int

    @property
    def has_prev(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.total_pages


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def paginate_items(items: Sequence[T], page: int, per_page: int) -> PageResult[T]:
    """Slice a sequence cleanly and clamp out-of-range page numbers."""
    safe_per_page = max(1, per_page)
    total_items = len(items)
    total_pages = max(1, math.ceil(total_items / safe_per_page))
    safe_page = min(max(1, page), total_pages)
    start = (safe_page - 1) * safe_per_page
    end = start + safe_per_page
    return PageResult(
        items=list(items[start:end]),
        page=safe_page,
        total_pages=total_pages,
        total_items=total_items,
        per_page=safe_per_page,
    )


def build_callback_data(prefix: str, *parts: object) -> str:
    """Pack callback segments safely within Telegram's 64-byte UTF-8 limit."""
    encoded = ":".join([prefix, *(str(p) for p in parts)])
    if len(encoded.encode("utf-8")) > TELEGRAM_MAX_CALLBACK_BYTES:
        raise ValueError(
            f"Callback data exceeds {TELEGRAM_MAX_CALLBACK_BYTES} bytes: {encoded!r}"
        )
    return encoded


def parse_callback_data(data: str | None, expected_prefix: str) -> List[str] | None:
    """Parse callback data if it matches expected_prefix, else return None."""
    if not data or not data.startswith(f"{expected_prefix}:"):
        return None
    return data.split(":")[1:]

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
