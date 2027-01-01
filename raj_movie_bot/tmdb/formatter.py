# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Format TMDB metadata into attractive HTML movie cards."""

from __future__ import annotations

from typing import Any

from localization.manager import tr
from utils.security import escape_html

TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"
TMDB_MOVIE_URL = "https://www.themoviedb.org/movie/{tmdb_id}"


def poster_url(poster_path: str | None) -> str | None:
    if not poster_path:
        return None
    cleaned = str(poster_path).strip()
    if cleaned.startswith("http"):
        return cleaned
    return f"{TMDB_IMAGE_BASE}/{cleaned.lstrip('/')}"


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def format_movie_card(movie: dict[str, Any], *, available_files: int = 0, t: Any | None = None) -> str:
    """Build a polished Telegram HTML caption for a movie card."""
    title = escape_html(movie.get("title") or "Untitled")
    release_date = str(movie.get("release_date") or "")
    year = release_date[:4] if len(release_date) >= 4 else str(movie.get("year") or "N/A")
    rating = float(movie.get("vote_average") or movie.get("rating") or 0.0)
    lang = escape_html(str(movie.get("original_language") or "N/A").upper())
    runtime = movie.get("runtime")
    genres_raw = movie.get("genres") or []
    genre_names = [
        escape_html(g["name"] if isinstance(g, dict) else g)
        for g in genres_raw[:4]
        if g
    ]
    overview = escape_html(
        str(movie.get("overview") or tr(t, "movie_card_no_overview", "No overview available."))
    )
    if len(overview) > 480:
        overview = overview[:477].rstrip() + "..."

    lines = [
        f"<b>🎬 {title}</b> ({escape_html(year)})",
        "━━━━━━━━━━━━━━━━",
        tr(t, "movie_card_rating", "⭐ Rating: <b>{rating}/10</b>  |  🌐 Lang: <b>{lang}</b>", rating=f"{rating:.1f}", lang=lang),
    ]
    if runtime:
        lines.append(tr(t, "movie_card_runtime", "⏱ Runtime: <b>{runtime} min</b>", runtime=int(runtime)))
    if genre_names:
        lines.append(tr(t, "movie_card_genres", "🎭 Genres: {genres}", genres=", ".join(genre_names)))
    if available_files > 0:
        lines.append(tr(t, "movie_card_files", "📂 Indexed Files: <b>{count}</b>", count=available_files))

    lines.append("")
    lines.append(f"<blockquote>{overview}</blockquote>")

    tmdb_id = movie.get("id") or movie.get("tmdb_id")
    if tmdb_id:
        view_label = tr(t, "movie_card_view_tmdb", "View on TMDB")
        lines.append(f'\n🔗 <a href="{TMDB_MOVIE_URL.format(tmdb_id=int(tmdb_id))}">{view_label}</a>')

    return "\n".join(lines)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
