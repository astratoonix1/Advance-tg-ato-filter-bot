# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Deterministic file deduplication fingerprinting."""

from __future__ import annotations

import hashlib

from indexing.parser import normalize_title


def build_file_fingerprint(
    *,
    file_unique_id: str,
    file_size: int,
    title: str,
    quality: str,
    year: int | None = None,
) -> str:
    """Build a collision-resistant SHA-256 fingerprint for duplicate detection.

    Primary identity combines Telegram's file_unique_id with size so forwarded
    copies of the exact same authorized file are deduplicated cleanly across channels.
    """
    if file_unique_id:
        material = f"tg:{file_unique_id}:{int(file_size)}"
    else:
        norm = normalize_title(title)
        material = f"meta:{norm}:{year or 0}:{quality.lower()}:{int(file_size)}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
