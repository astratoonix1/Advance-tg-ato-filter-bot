# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for media metadata parser, inline search filters, and deduplication."""

from __future__ import annotations

import unittest

from indexing.dedup import build_file_fingerprint
from indexing.parser import extract_languages, extract_quality, normalize_title, parse_media_metadata, parse_search_filters


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class TestMediaParser(unittest.TestCase):
    def test_parses_standard_release(self) -> None:
        parsed = parse_media_metadata(
            "Inception.2010.1080p.BluRay.Hindi.English.Dual.Audio.x265.mkv",
            "IMDb: tt1375666",
        )
        self.assertEqual(parsed.title, "Inception")
        self.assertEqual(parsed.normalized_title, "inception")
        self.assertEqual(parsed.year, 2010)
        self.assertEqual(parsed.quality, "1080p")
        self.assertIn("hindi", parsed.languages)
        self.assertIn("english", parsed.languages)
        self.assertTrue(parsed.dual_audio)
        self.assertEqual(parsed.imdb_id, "tt1375666")
        self.assertEqual(parsed.codec, "X265")
        self.assertEqual(parsed.source, "BLURAY")

    def test_detects_4k_and_regional_languages(self) -> None:
        self.assertEqual(extract_quality("Movie.Name.4K.UHD.WEB-DL.mkv"), "2160p")
        langs = extract_languages("Film 2024 Assamese Bengali 720p")
        self.assertEqual(langs, ["bengali", "assamese"])

    def test_parses_series_season_and_episode(self) -> None:
        parsed = parse_media_metadata("Mirzapur.S02E05.720p.Hindi.WEB-DL.mkv")
        self.assertEqual(parsed.title, "Mirzapur")
        self.assertEqual(parsed.season, 2)
        self.assertEqual(parsed.episode, 5)
        self.assertEqual(parsed.quality, "720p")

    def test_strips_telegram_noise_tags(self) -> None:
        parsed = parse_media_metadata("[@SomeChannel] Pathaan_2023_480p_Hindi.mp4")
        self.assertEqual(parsed.title, "Pathaan")
        self.assertEqual(parsed.year, 2023)
        self.assertEqual(parsed.quality, "480p")

    def test_inline_search_filters(self) -> None:
        clean, quality, lang, year = parse_search_filters("Jawan 2023 1080p hindi")
        self.assertEqual(clean, "Jawan")
        self.assertEqual(quality, "1080p")
        self.assertEqual(lang, "hindi")
        self.assertEqual(year, 2023)

    def test_dedup_fingerprint_deterministic(self) -> None:
        fp1 = build_file_fingerprint(
            file_unique_id="AgAD12345",
            file_size=1500000000,
            title="Inception",
            quality="1080p",
            year=2010,
        )
        fp2 = build_file_fingerprint(
            file_unique_id="AgAD12345",
            file_size=1500000000,
            title="Inception Copy",
            quality="1080p",
            year=2010,
        )
        fp3 = build_file_fingerprint(
            file_unique_id="AgAD99999",
            file_size=1500000000,
            title="Inception",
            quality="1080p",
            year=2010,
        )
        self.assertEqual(fp1, fp2)
        self.assertNotEqual(fp1, fp3)
        self.assertEqual(normalize_title("Spider-Man: No Way Home"), "spider man no way home")


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
