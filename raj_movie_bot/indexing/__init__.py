# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Auto-filter indexing engine exports (lazy worker import keeps pure utils lightweight)."""

from indexing.dedup import build_file_fingerprint
from indexing.matcher import MatchResult, correct_spelling, rank_file_matches, suggest_titles
from indexing.parser import ParsedMedia, normalize_title, parse_media_metadata

__all__ = [
    "MatchResult",
    "ParsedMedia",
    "build_file_fingerprint",
    "correct_spelling",
    "normalize_title",
    "parse_media_metadata",
    "rank_file_matches",
    "suggest_titles",
]

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
