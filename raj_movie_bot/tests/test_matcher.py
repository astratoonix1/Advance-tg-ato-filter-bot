# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for fuzzy search, spelling correction, and ranking."""

from __future__ import annotations

import unittest

from indexing.matcher import correct_spelling, rank_file_matches, suggest_titles, token_similarity


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class TestFuzzyMatcher(unittest.TestCase):
    def test_exact_and_partial_similarity(self) -> None:
        self.assertEqual(token_similarity("Inception", "Inception"), 100.0)
        self.assertGreater(token_similarity("avenge", "Avengers Endgame"), 80.0)

    def test_spelling_correction(self) -> None:
        vocab = ["Interstellar", "Inception", "Kantara", "Jawan", "Pathaan"]
        self.assertEqual(correct_spelling("Interstelar", vocab), "Interstellar")
        self.assertEqual(correct_spelling("Kantraa", vocab), "Kantara")
        self.assertIsNone(correct_spelling("Inception", vocab))

    def test_suggest_titles_ranks_closest_first(self) -> None:
        vocab = ["Avengers Endgame", "Avengers Infinity War", "Avatar", "Inception"]
        suggestions = suggest_titles("avngers", vocab, limit=2)
        self.assertEqual(len(suggestions), 2)
        self.assertTrue(all(s.startswith("Avengers") for s in suggestions))

    def test_rank_file_matches_prefers_higher_quality(self) -> None:
        items = [
            {"title": "Inception", "file_name": "Inception.480p.mkv", "quality": "480p"},
            {"title": "Inception", "file_name": "Inception.2160p.mkv", "quality": "2160p"},
            {"title": "Inception", "file_name": "Inception.1080p.mkv", "quality": "1080p"},
            {"title": "Unrelated Film", "file_name": "Other.mkv", "quality": "1080p"},
        ]
        ranked = rank_file_matches("Inception", items)
        self.assertEqual(len(ranked), 3)
        self.assertEqual(ranked[0].item["quality"], "2160p")
        self.assertEqual(ranked[1].item["quality"], "1080p")
        self.assertEqual(ranked[2].item["quality"], "480p")


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
