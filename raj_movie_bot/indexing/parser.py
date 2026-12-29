# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Automatic movie title, year, quality, language, and metadata parser."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

_YEAR_RE = re.compile(r"(?:^|[\s._(\[-])((?:19|20)\d{2})(?:$|[\s._)\]-])")
_IMDB_RE = re.compile(r"\b(tt\d{7,9})\b", re.IGNORECASE)
_EPISODE_RE = re.compile(r"\b(?:S(\d{1,2})[\s._-]*E(\d{1,3})|Season[\s._-]*(\d{1,2}))\b", re.IGNORECASE)

_QUALITY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("2160p", re.compile(r"\b(?:2160p|4k|uhd)\b", re.IGNORECASE)),
    ("1080p", re.compile(r"\b(?:1080p|fhd|full[\s._-]?hd)\b", re.IGNORECASE)),
    ("720p", re.compile(r"\b(?:720p|hd)\b", re.IGNORECASE)),
    ("480p", re.compile(r"\b(?:480p|sd)\b", re.IGNORECASE)),
]

_LANGUAGE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("hindi", re.compile(r"\b(?:hindi|hin|bollywood)\b", re.IGNORECASE)),
    ("english", re.compile(r"\b(?:english|eng)\b", re.IGNORECASE)),
    ("bengali", re.compile(r"\b(?:bengali|bangla|ben)\b", re.IGNORECASE)),
    ("assamese", re.compile(r"\b(?:assamese|asomiya|asm)\b", re.IGNORECASE)),
    ("tamil", re.compile(r"\b(?:tamil|tam)\b", re.IGNORECASE)),
    ("telugu", re.compile(r"\b(?:telugu|tel)\b", re.IGNORECASE)),
    ("malayalam", re.compile(r"\b(?:malayalam|mal)\b", re.IGNORECASE)),
    ("kannada", re.compile(r"\b(?:kannada|kan)\b", re.IGNORECASE)),
    ("punjabi", re.compile(r"\b(?:punjabi|pun)\b", re.IGNORECASE)),
    ("marathi", re.compile(r"\b(?:marathi|mar)\b", re.IGNORECASE)),
    ("korean", re.compile(r"\b(?:korean|kor)\b", re.IGNORECASE)),
    ("japanese", re.compile(r"\b(?:japanese|jpn)\b", re.IGNORECASE)),
]

_DUAL_AUDIO_RE = re.compile(r"\b(?:dual[\s._-]?audio|multi[\s._-]?audio)\b", re.IGNORECASE)
_CODEC_RE = re.compile(r"\b(?:x264|x265|hevc|h\.?264|h\.?265|av1|10bit|hdr|aac|dd5\.?1|atmos)\b", re.IGNORECASE)
_SOURCE_RE = re.compile(r"\b(?:web[\s._-]?dl|webrip|bluray|blu[\s._-]?ray|hdrip|hdcam|camrip|dvdrip|remux)\b", re.IGNORECASE)
_EXTENSION_RE = re.compile(r"\.(?:mkv|mp4|avi|mov|wmv|flv|webm|ts|m4v)$", re.IGNORECASE)
_USERNAME_TAG_RE = re.compile(r"@[A-Za-z0-9_]{3,}")
_BRACKET_NOISE_RE = re.compile(r"\[[^\]]*(?:@\w+|t\.me|telegram|www\.)[^\]]*\]", re.IGNORECASE)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_NOISE_TOKENS = {
    "esub", "esubs", "sub", "subs", "msubs", "uncut", "extended", "remastered",
    "proper", "repack", "internal", "org", "original", "nf", "amzn", "dsnp", "hq",
    "pre", "hdr10", "dv", "yts", "rarbg", "psa", "tg", "join", "official",
}


@dataclass(frozen=True)
class ParsedMedia:
    """Structured metadata extracted from a Telegram filename and caption."""

    title: str
    normalized_title: str
    year: Optional[int] = None
    quality: str = "Unknown"
    languages: List[str] = field(default_factory=list)
    codec: str = ""
    source: str = ""
    imdb_id: Optional[str] = None
    season: Optional[int] = None
    episode: Optional[int] = None
    dual_audio: bool = False


def normalize_title(text: str) -> str:
    """Normalize a movie title for deterministic matching and deduplication."""
    cleaned = _NON_ALNUM_RE.sub(" ", (text or "").lower()).strip()
    return re.sub(r"\s+", " ", cleaned)


def extract_quality(text: str) -> str:
    """Detect highest matching video quality label from 480p to 2160p."""
    for label, pattern in _QUALITY_PATTERNS:
        if pattern.search(text):
            return label
    return "Unknown"


def extract_languages(text: str) -> list[str]:
    """Detect supported audio/subtitle languages present in the release text."""
    found: list[str] = []
    for lang, pattern in _LANGUAGE_PATTERNS:
        if pattern.search(text):
            found.append(lang)
    return found


def extract_year(text: str) -> Optional[int]:
    """Extract plausible movie release year (1920..2035)."""
    for match in _YEAR_RE.finditer(text):
        year = int(match.group(1))
        if 1920 <= year <= 2035:
            return year
    return None


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def _strip_noise_for_title(raw: str) -> str:
    cleaned = _EXTENSION_RE.sub("", raw or "")
    cleaned = _BRACKET_NOISE_RE.sub(" ", cleaned)
    cleaned = _USERNAME_TAG_RE.sub(" ", cleaned)
    cleaned = cleaned.replace("_", " ").replace(".", " ")

    # Truncate at year / quality / season markers to keep the clean movie title
    cutoff_positions: list[int] = []
    for pattern in (
        _YEAR_RE,
        _EPISODE_RE,
        _SOURCE_RE,
        _CODEC_RE,
        _DUAL_AUDIO_RE,
        _IMDB_RE,
        *(p for _, p in _QUALITY_PATTERNS),
        *(p for _, p in _LANGUAGE_PATTERNS),
    ):
        m = pattern.search(cleaned)
        if m and m.start() > 1:
            cutoff_positions.append(m.start())

    if cutoff_positions:
        cleaned = cleaned[: min(cutoff_positions)]

    cleaned = re.sub(r"[()\[\]{}|:/\\-]+", " ", cleaned)
    words = [
        word
        for word in cleaned.split()
        if word.lower() not in _NOISE_TOKENS and len(word) > 0
    ]
    title = " ".join(words).strip()
    if not title:
        fallback = re.sub(r"[^A-Za-z0-9\s]", " ", _EXTENSION_RE.sub("", raw or "")).strip()
        title = " ".join(fallback.split()[:6]) or "Untitled"
    return title.title() if title.islower() or title.isupper() else title


def parse_media_metadata(file_name: str, caption: str = "") -> ParsedMedia:
    """Extract clean movie metadata from filename and optional caption text."""
    # Replace underscores and dots so word-boundary regexes match names like Pathaan_2023_480p_Hindi.mp4
    clean_name = (file_name or "").replace("_", " ")
    clean_caption = (caption or "").replace("_", " ")
    combined = f"{clean_name} {clean_caption}".strip()

    year = extract_year(clean_name) or extract_year(clean_caption)
    quality = extract_quality(clean_name)
    if quality == "Unknown" and clean_caption:
        quality = extract_quality(clean_caption)

    languages = extract_languages(combined)
    dual_audio = bool(_DUAL_AUDIO_RE.search(combined))

    codec_match = _CODEC_RE.search(combined)
    source_match = _SOURCE_RE.search(combined)
    imdb_match = _IMDB_RE.search(combined)
    ep_match = _EPISODE_RE.search(combined)

    season: Optional[int] = None
    episode: Optional[int] = None
    if ep_match:
        season_str = ep_match.group(1) or ep_match.group(3)
        episode_str = ep_match.group(2)
        season = int(season_str) if season_str else None
        episode = int(episode_str) if episode_str else None

    primary_text = file_name.strip() if file_name and file_name.strip() else caption.splitlines()[0] if caption else ""
    title = _strip_noise_for_title(primary_text)
    normalized = normalize_title(title)

    return ParsedMedia(
        title=title,
        normalized_title=normalized,
        year=year,
        quality=quality,
        languages=languages,
        codec=codec_match.group(0).upper() if codec_match else "",
        source=source_match.group(0).upper() if source_match else "",
        imdb_id=imdb_match.group(1).lower() if imdb_match else None,
        season=season,
        episode=episode,
        dual_audio=dual_audio,
    )


def parse_search_filters(raw_query: str) -> tuple[str, Optional[str], Optional[str], Optional[int]]:
    """Extract inline quality/language/year filters from a user search query.

    Example: "Jawan 2023 1080p hindi" -> ("Jawan", "1080p", "hindi", 2023)
    """
    working = raw_query.strip()
    quality = extract_quality(working)
    quality_opt = quality if quality != "Unknown" else None
    langs = extract_languages(working)
    lang_opt = langs[0] if langs else None
    year_opt = extract_year(working)

    cleaned = working
    if quality_opt:
        for label, pattern in _QUALITY_PATTERNS:
            if label == quality_opt:
                cleaned = pattern.sub(" ", cleaned)
    if lang_opt:
        for lang, pattern in _LANGUAGE_PATTERNS:
            if lang == lang_opt:
                cleaned = pattern.sub(" ", cleaned)
    if year_opt:
        cleaned = re.sub(rf"\b{year_opt}\b", " ", cleaned)

    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or working, quality_opt, lang_opt, year_opt

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
