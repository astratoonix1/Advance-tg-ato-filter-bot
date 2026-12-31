# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for v11: /start file_ credit gate, rich auto-poster, Language & dynamic Year filters."""

from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from database.repositories import DatabaseRepositories
from handlers.user.search import execute_search_screen
from handlers.user.start import cmd_start
from keyboards.user_kb import (
    SEARCH_FILTER_LANGUAGES,
    build_year_decades,
    language_filter_keyboard,
    search_results_keyboard,
    year_decade_keyboard,
    year_picker_keyboard,
)
from services.update_channel import format_update_channel_caption
from utils.pagination import paginate_items


class _MemCache:
    def __init__(self) -> None:
        self._store: dict[str, dict] = {}

    async def get_json(self, key: str):
        return self._store.get(key)

    async def set_json(self, key: str, value: dict, ttl: int = 0) -> None:
        self._store[key] = dict(value)

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)


def _dummy_t(key: str, default: str = "", **kwargs):
    templates = {
        "file_not_found": "File not found.",
        "quota_error_text": "Quota error.",
        "quota_exceeded_text": "Limit reached ({limit}/day).",
        "search_results_header": "Results for {query}: {count} ({page}/{total_pages})",
        "search_filters_label": "Filters: {filters}",
        "search_group_tap_hint": "Tap a button.",
        "force_sub_title": "Please join channels first.",
        "btn_verify_join": "Verify",
    }
    text = templates.get(key, default or key)
    try:
        return text.format(**kwargs)
    except Exception:
        return text


def _make_settings() -> SimpleNamespace:
    return SimpleNamespace(
        results_per_page=8,
        search_cache_ttl_seconds=60,
        funny_dubed="",
        daily_free_limit=3,
        auto_delete_minutes=0,
    )


def _assert_kb_valid(testcase: unittest.TestCase, kb) -> None:
    for row in kb.inline_keyboard:
        for btn in row:
            testcase.assertTrue(bool(getattr(btn, "style", None)), f"Button missing style: {btn.text}")
            cb = getattr(btn, "callback_data", None)
            if cb is not None:
                testcase.assertLessEqual(len(cb.encode("utf-8")), 64, f"Callback too long: {cb}")


class TestStartFileDeepLinkGate(unittest.TestCase):
    def test_zero_credit_user_blocked_and_no_file_sent(self) -> None:
        async def _run() -> None:
            doc = {"fingerprint": "abc123def456", "title": "Dune", "channel_id": -1001, "message_id": 10}
            repos = SimpleNamespace(
                get_file_by_fingerprint=AsyncMock(return_value=doc),
                db={"files": SimpleNamespace(find_one=AsyncMock(return_value=doc))},
            )
            premium = SimpleNamespace(
                consume_request=AsyncMock(return_value=(False, {"daily_limit": 3, "tier": "free"})),
                refund_request=AsyncMock(),
            )
            message = SimpleNamespace(
                text="/start file_abc123def456",
                from_user=SimpleNamespace(id=555, first_name="Test"),
                answer=AsyncMock(),
            )
            with patch("handlers.user.start.send_file_to_pm", new_callable=AsyncMock) as mock_send:
                await cmd_start(
                    message=message,
                    bot=MagicMock(),
                    settings=_make_settings(),
                    repos=repos,
                    db_manager=MagicMock(),
                    cache=_MemCache(),
                    premium=premium,
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                )
                premium.consume_request.assert_awaited_once()
                mock_send.assert_not_awaited()
                message.answer.assert_awaited_once()
                kb = message.answer.call_args.kwargs.get("reply_markup")
                self.assertIsNotNone(kb)
                _assert_kb_valid(self, kb)

        asyncio.run(_run())

    def test_eligible_user_deducts_one_credit_and_receives_file(self) -> None:
        async def _run() -> None:
            doc = {"fingerprint": "abc123def456", "title": "Dune", "channel_id": -1001, "message_id": 10}
            repos = SimpleNamespace(
                get_file_by_fingerprint=AsyncMock(return_value=doc),
                db={"files": SimpleNamespace(find_one=AsyncMock(return_value=doc))},
            )
            premium = SimpleNamespace(
                consume_request=AsyncMock(return_value=(True, {"daily_limit": 5, "tier": "trial"})),
                refund_request=AsyncMock(),
            )
            message = SimpleNamespace(
                text="/start file_abc123def456",
                from_user=SimpleNamespace(id=6247015342, first_name="TrialUser"),
                answer=AsyncMock(),
            )
            with patch("handlers.user.start.send_file_to_pm", new_callable=AsyncMock, return_value={"ok": True}) as mock_send:
                await cmd_start(
                    message=message,
                    bot=MagicMock(),
                    settings=_make_settings(),
                    repos=repos,
                    db_manager=MagicMock(),
                    cache=_MemCache(),
                    premium=premium,
                    tmdb=None,
                    t=_dummy_t,
                    is_admin=False,
                )
                premium.consume_request.assert_awaited_once_with(
                    6247015342, is_admin=False, handler="start_file_deeplink"
                )
                mock_send.assert_awaited_once()

        asyncio.run(_run())

    def test_force_sub_runs_on_start_file_deeplink(self) -> None:
        from pathlib import Path

        src = (Path(__file__).resolve().parent.parent / "middlewares" / "force_sub.py").read_text(encoding="utf-8")
        # Confirm /start file_ is NOT in any bypass branch of ForceSubscribeMiddleware
        self.assertNotIn('"/start"', src)
        self.assertNotIn('"file_"', src)
        self.assertIn('missing = await self._force_sub.missing_channels(bot, user.id)', src)
        self.assertIn('return None', src)


class TestAutoPosterCaptionDetails(unittest.TestCase):
    def test_hides_rating_when_unavailable_and_includes_languages(self) -> None:
        doc = {
            "title": "Pushpa 2",
            "year": 2024,
            "quality": "720p",
            "languages": ["hindi", "tamil", "telugu"],
            "file_size": 1200 * 1024 * 1024,
        }
        cap = format_update_channel_caption(doc, tmdb_details=None)
        self.assertIn("Pushpa 2", cap)
        self.assertIn("Hindi, Tamil, Telugu", cap)
        self.assertNotIn("Rating:", cap)
        self.assertLessEqual(len(cap), 1024)


class TestLanguageAndDynamicYearFilters(unittest.TestCase):
    def test_language_grid_has_15_languages_3_per_row(self) -> None:
        self.assertEqual(len(SEARCH_FILTER_LANGUAGES), 15)
        kb = language_filter_keyboard("tok1234567", active_lang="hindi", t=_dummy_t)
        _assert_kb_valid(self, kb)
        for row in kb.inline_keyboard[:5]:
            self.assertEqual(len(row), 3)
        labels = [b.text.replace("• ", "") for r in kb.inline_keyboard[:5] for b in r]
        for expected in ("All", "Hindi", "English", "Tamil", "Telugu", "Bengali", "Assamese", "Dual Audio", "Multi Audio"):
            self.assertIn(expected, labels)

    def test_dynamic_year_decades_and_auto_future_year(self) -> None:
        decades = build_year_decades(current_year=2028)
        self.assertEqual(decades[0], (2020, 2028, "2020s"))
        self.assertEqual(decades[-1], (1940, 1949, "1940s"))

        dec_kb = year_decade_keyboard("tok1234567", current_year=2028, t=_dummy_t)
        _assert_kb_valid(self, dec_kb)
        self.assertEqual(dec_kb.inline_keyboard[0][0].text, "2020s")

        yr_kb = year_picker_keyboard("tok1234567", 2020, current_year=2028, t=_dummy_t)
        _assert_kb_valid(self, yr_kb)
        years_shown = [int(b.text.replace("• ", "")) for r in yr_kb.inline_keyboard[:-1] for b in r]
        self.assertEqual(years_shown[0], 2028)
        self.assertEqual(years_shown[-1], 2020)

        yr_1940 = year_picker_keyboard("tok1234567", 1940, current_year=2028, t=_dummy_t)
        _assert_kb_valid(self, yr_1940)
        old_years = [int(b.text.replace("• ", "")) for r in yr_1940.inline_keyboard[:-1] for b in r]
        self.assertEqual(old_years, [1949, 1948, 1947, 1946, 1945])

    def test_search_results_keyboard_shows_filter_and_clear_buttons(self) -> None:
        paged = paginate_items(
            [{"fingerprint": "fp12345", "title": "Avatar", "quality": "1080p", "file_size": 500 * 1024 * 1024}],
            page=1,
            per_page=8,
        )
        kb_plain = search_results_keyboard(paged, query_token="q1", t=_dummy_t)
        _assert_kb_valid(self, kb_plain)
        texts_plain = [b.text for r in kb_plain.inline_keyboard for b in r]
        self.assertIn("🌐 Language", texts_plain)
        self.assertIn("📅 Year", texts_plain)
        self.assertNotIn("🔄 Clear Filters", texts_plain)

        kb_active = search_results_keyboard(paged, query_token="q1", t=_dummy_t, active_lang="tamil", active_year=2022)
        _assert_kb_valid(self, kb_active)
        texts_active = [b.text for r in kb_active.inline_keyboard for b in r]
        self.assertIn("🌐 Tamil", texts_active)
        self.assertIn("📅 2022", texts_active)
        self.assertIn("🔄 Clear Filters", texts_active)

    def test_filter_empty_messages_and_combined_filtering(self) -> None:
        async def _run() -> None:
            docs = [
                {
                    "fingerprint": "f1",
                    "title": "Leo",
                    "normalized_title": "leo",
                    "file_name": "Leo.2023.Hindi.1080p.mkv",
                    "quality": "1080p",
                    "languages": ["hindi"],
                    "year": 2023,
                    "file_size": 1000 * 1024 * 1024,
                },
                {
                    "fingerprint": "f2",
                    "title": "Leo",
                    "normalized_title": "leo",
                    "file_name": "Leo.2023.Tamil.1080p.mkv",
                    "quality": "1080p",
                    "languages": ["tamil"],
                    "year": 2023,
                    "file_size": 1000 * 1024 * 1024,
                },
            ]

            async def _fake_search_files(*, tokens, quality=None, language=None, year=None, limit=60):
                out = list(docs)
                if quality:
                    out = [d for d in out if d["quality"] == quality]
                if language:
                    out = [d for d in out if language in d["languages"]]
                if year:
                    out = [d for d in out if d["year"] == year]
                return out

            repos = SimpleNamespace(
                get_setting=AsyncMock(return_value={}),
                search_files=AsyncMock(side_effect=_fake_search_files),
                list_all_file_titles=AsyncMock(return_value=[]),
                record_search=AsyncMock(),
            )
            premium = SimpleNamespace(
                consume_request=AsyncMock(return_value=(True, {"daily_limit": 3})),
                get_user_tier_info=AsyncMock(return_value={"is_premium": False}),
            )
            cache = _MemCache()

            # Language 0 hits
            txt_l, kb_l, _ = await execute_search_screen(
                user_id=10,
                raw_query="Leo",
                repos=repos,
                cache=cache,
                premium=premium,
                settings=_make_settings(),
                t=_dummy_t,
                language_override="malayalam",
                active_filter_kind="lang",
                count_quota=False,
                session_token="s1",
            )
            self.assertIn("Is language mein yeh file available nahi hai.", txt_l)
            _assert_kb_valid(self, kb_l)
            self.assertEqual(kb_l.inline_keyboard[0][0].text, "🌐 All Languages")

            # Year 0 hits
            txt_y, kb_y, _ = await execute_search_screen(
                user_id=10,
                raw_query="Leo",
                repos=repos,
                cache=cache,
                premium=premium,
                settings=_make_settings(),
                t=_dummy_t,
                year_override=1999,
                active_filter_kind="year",
                count_quota=False,
                session_token="s1",
            )
            self.assertIn("Is year mein result nahi mila.", txt_y)
            _assert_kb_valid(self, kb_y)
            self.assertEqual(kb_y.inline_keyboard[0][0].text, "📅 All Years")

            # Combined Language + Year hit
            txt_ok, kb_ok, _ = await execute_search_screen(
                user_id=10,
                raw_query="Leo",
                repos=repos,
                cache=cache,
                premium=premium,
                settings=_make_settings(),
                t=_dummy_t,
                language_override="tamil",
                year_override=2023,
                count_quota=False,
                session_token="s1",
            )
            self.assertIn("Results for Leo: 1", txt_ok)
            self.assertIn("Tamil", txt_ok)
            self.assertIn("2023", txt_ok)
            _assert_kb_valid(self, kb_ok)

        asyncio.run(_run())

    def test_repositories_dual_and_multi_audio_query_shape(self) -> None:
        async def _run() -> None:
            captured_queries: list[dict] = []

            class _FakeCursor:
                def sort(self, *args, **kwargs):
                    return self

                def limit(self, *args, **kwargs):
                    return self

                async def to_list(self, length=0):
                    return []

            class _FakeCol:
                def find(self, q):
                    captured_queries.append(q)
                    return _FakeCursor()

            repos = DatabaseRepositories(db={"files": _FakeCol()})
            await repos.search_files(tokens=["leo"], language="dual audio", year=2023)
            await repos.search_files(tokens=["leo"], language="multi audio")
            self.assertEqual(captured_queries[0]["year"], 2023)
            self.assertIn("$and", captured_queries[0])
            dual_clause = captured_queries[0]["$and"][-1]["$or"]
            self.assertTrue(any("dual" in str(c) for c in dual_clause))
            multi_clause = captured_queries[1]["$and"][-1]["$or"]
            self.assertTrue(any("multi" in str(c) for c in multi_clause))

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
