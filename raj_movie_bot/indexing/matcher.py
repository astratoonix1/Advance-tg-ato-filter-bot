# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Fuzzy search, spelling correction, partial matching, and result ranking."""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from typing import Any, Iterable, List, Sequence

from indexing.parser import normalize_title


@dataclass(frozen=True)
class MatchResult:
    """Scored file match returned by the auto-filter search engine."""

    item: dict[str, Any]
    score: float


def token_similarity(query: str, candidate: str) -> float:
    """Compute blended partial + fuzzy similarity between query and title (0..100)."""
    q_norm = normalize_title(query)
    c_norm = normalize_title(candidate)
    if not q_norm or not c_norm:
        return 0.0
    if q_norm == c_norm:
        return 100.0
    if q_norm in c_norm:
        coverage = len(q_norm) / max(len(c_norm), 1)
        return round(82.0 + 16.0 * min(1.0, coverage), 2)

    q_tokens = q_norm.split()
    c_tokens = c_norm.split()
    matched_tokens = sum(
        1
        for qt in q_tokens
        if any(qt == ct or (len(qt) >= 3 and qt in ct) or difflib.SequenceMatcher(None, qt, ct).ratio() >= 0.78 for ct in c_tokens)
    )
    token_score = (matched_tokens / max(len(q_tokens), 1)) * 75.0
    seq_score = difflib.SequenceMatcher(None, q_norm, c_norm).ratio() * 88.0
    return round(max(token_score, seq_score), 2)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def correct_spelling(query: str, vocabulary: Iterable[str], *, cutoff: float = 0.62) -> str | None:
    """Suggest the closest matching movie title if the query looks misspelled."""
    q_norm = normalize_title(query)
    if not q_norm:
        return None
    norm_to_original: dict[str, str] = {}
    for title in vocabulary:
        t_norm = normalize_title(title)
        if t_norm:
            norm_to_original.setdefault(t_norm, title)

    if q_norm in norm_to_original:
        return None

    close = difflib.get_close_matches(q_norm, list(norm_to_original.keys()), n=1, cutoff=cutoff)
    return norm_to_original[close[0]] if close else None


def suggest_titles(query: str, vocabulary: Iterable[str], *, limit: int = 5) -> List[str]:
    """Return top partial and fuzzy title suggestions."""
    scored: list[tuple[float, str]] = []
    seen: set[str] = set()
    for title in vocabulary:
        norm = normalize_title(title)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        score = token_similarity(query, title)
        if score >= 48.0:
            scored.append((score, title))
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return [title for _, title in scored[:limit]]


def rank_file_matches(
    query: str,
    files: Sequence[dict[str, Any]],
    *,
    min_score: float = 42.0,
) -> List[MatchResult]:
    """Rank indexed file records by relevance, quality bonus, and recency."""
    quality_bonus = {"2160p": 4.0, "1080p": 3.0, "720p": 2.0, "480p": 1.0}
    ranked: list[MatchResult] = []
    for item in files:
        title = str(item.get("title") or item.get("file_name") or "")
        file_name = str(item.get("file_name") or "")
        base_score = max(
            token_similarity(query, title),
            token_similarity(query, file_name) * 0.92,
        )
        if base_score < min_score:
            continue
        total_score = base_score + quality_bonus.get(str(item.get("quality", "")), 0.0)
        ranked.append(MatchResult(item=item, score=round(total_score, 2)))

    ranked.sort(key=lambda m: (-m.score, str(m.item.get("title", ""))))
    return ranked

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
