# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for repeated missing-search 3-step escalation, Request & Google, and Gemini AI support."""

from __future__ import annotations

import asyncio
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from keyboards.admin_kb import admin_settings_keyboard
from keyboards.user_kb import request_admin_keyboard, request_confirmed_google_keyboard
from services.ai_support import (
    FREE_AI_COOLDOWN_SECONDS,
    PREMIUM_AI_COOLDOWN_SECONDS,
    GeminiSupportService,
    is_bot_help_query,
    sanitize_support_reply,
)
from services.movie_requests import format_movie_request_alert
from services.search_tracker import (
    REPEATED_SEARCH_ROASTS,
    REPEATED_SEARCH_WINDOW_SECONDS,
    build_google_search_url,
    format_missing_movie_reply,
    parse_custom_roasts,
    pick_repeated_search_roast,
    record_missing_search,
    reset_search_tracker,
)


class _FakeResponse:
    def __init__(self, status_code: int, body: dict | None = None) -> None:
        self.status_code = status_code
        self._body = body or {}

    def json(self) -> dict:
        return self._body


class _FakeHttpClient:
    def __init__(self, responses: list[_FakeResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[dict] = []

    async def post(self, url: str, headers=None, json=None):
        self.calls.append({"url": url, "headers": headers or {}, "json": json or {}})
        if not self._responses:
            return _FakeResponse(500)
        return self._responses.pop(0)


class TestRepeatedSearchTracker(unittest.TestCase):
    def setUp(self) -> None:
        reset_search_tracker()

    def test_1st_2nd_3rd_escalation_and_15min_window_reset(self) -> None:
        # 1st attempt
        c1 = record_missing_search(101, "  Pushpa   2  ", now=100.0)
        self.assertEqual(c1, 1)
        r1 = format_missing_movie_reply(101, "Pushpa 2", c1)
        self.assertIn("Couldn't find your request in database", r1)
        self.assertIn("<code>Pushpa 2</code>", r1)

        # 2nd attempt (case/space normalized)
        c2 = record_missing_search(101, "pushpa 2", now=200.0)
        self.assertEqual(c2, 2)
        r2 = format_missing_movie_reply(101, "Pushpa 2", c2)
        self.assertIn("send a request to the Admin", r2)
        self.assertIn("<code>Pushpa 2</code>", r2)

        # 3rd and 4th attempt rotate roasts
        c3 = record_missing_search(101, "PUSHPA 2", now=300.0)
        c4 = record_missing_search(101, "pushpa 2", now=350.0)
        self.assertEqual(c3, 3)
        self.assertEqual(c4, 4)
        r3 = format_missing_movie_reply(101, "Pushpa 2", c3)
        r4 = format_missing_movie_reply(101, "Pushpa 2", c4)
        self.assertNotEqual(r3, r4)
        self.assertIn("<code>Pushpa 2</code>", r3)

        # Different user has independent counter
        self.assertEqual(record_missing_search(202, "pushpa 2", now=360.0), 1)

        # After 15 minutes counter resets cleanly
        c_reset = record_missing_search(101, "pushpa 2", now=360.0 + REPEATED_SEARCH_WINDOW_SECONDS + 5)
        self.assertEqual(c_reset, 1)

    def test_roast_rotation_covers_all_entries(self) -> None:
        seen = [pick_repeated_search_roast(77, funny_dubed="") for _ in range(6)]
        self.assertEqual(len(set(seen)), 6)
        self.assertTrue(all(x in REPEATED_SEARCH_ROASTS for x in seen))

    def test_funny_dubed_parsing_rotation_and_env_fallback(self) -> None:
        raw = "  Bhai ruk ja , , Phir se aa gaya! ,  Google kar le bro  , "
        self.assertEqual(
            parse_custom_roasts(raw),
            ["Bhai ruk ja", "Phir se aa gaya!", "Google kar le bro"],
        )

        # Explicit Funny_dubed rotates exact unmodified text across 3rd+ attempts
        r1 = pick_repeated_search_roast(901, funny_dubed=raw)
        r2 = pick_repeated_search_roast(901, funny_dubed=raw)
        r3 = pick_repeated_search_roast(901, funny_dubed=raw)
        r4 = pick_repeated_search_roast(901, funny_dubed=raw)
        self.assertEqual([r1, r2, r3, r4], [
            "Bhai ruk ja",
            "Phir se aa gaya!",
            "Google kar le bro",
            "Bhai ruk ja",
        ])

        # Automatically reads Funny_dubed env var in format_missing_movie_reply when omitted
        with patch.dict(os.environ, {"Funny_dubed": "Custom Line One, Custom Line Two"}):
            msg = format_missing_movie_reply(902, "Pushpa 2", 3)
            self.assertIn("Custom Line One", msg)
            self.assertIn("<code>Pushpa 2</code>", msg)
            msg2 = format_missing_movie_reply(902, "Pushpa 2", 4)
            self.assertIn("Custom Line Two", msg2)

        # Empty Funny_dubed falls back cleanly to built-in default roasts
        with patch.dict(os.environ, {"Funny_dubed": ""}):
            default_roast = pick_repeated_search_roast(903)
            self.assertIn(default_roast, REPEATED_SEARCH_ROASTS)

    def test_google_url_and_keyboards_for_all_attempts(self) -> None:
        g_url = build_google_search_url("Avatar Fire & Ash")
        self.assertEqual(g_url, "https://www.google.com/search?q=Avatar+Fire+%26+Ash")

        kb1 = request_admin_keyboard("tok1", google_url=g_url, attempt=1)
        self.assertEqual(kb1.inline_keyboard[0][0].url, g_url)
        self.assertIn("Google", kb1.inline_keyboard[0][0].text)

        kb2 = request_admin_keyboard("tok2", google_url=g_url, attempt=2)
        self.assertEqual(kb2.inline_keyboard[0][0].callback_data, "reqadm:tok2")
        self.assertIn("Request & Google", kb2.inline_keyboard[0][0].text)

        kb3 = request_admin_keyboard("tok3", google_url=g_url, attempt=3)
        self.assertEqual(kb3.inline_keyboard[0][0].url, g_url)

        kb_done = request_confirmed_google_keyboard(g_url, is_group=True)
        self.assertEqual(kb_done.inline_keyboard[0][0].url, g_url)
        self.assertIn("Open Google Search", kb_done.inline_keyboard[0][0].text)

    def test_request_alert_includes_chat_id(self) -> None:
        alert = format_movie_request_alert(
            request_id="mr_9",
            user_id=555,
            full_name="Raj",
            username="raj_user",
            query="Matrix 5",
            chat_id=-100999888,
        )
        self.assertIn("-100999888", alert)
        self.assertIn("Matrix 5", alert)
        self.assertIn("555", alert)


class TestGeminiAISupport(unittest.TestCase):
    def test_help_query_detection_dm_vs_group(self) -> None:
        # Movie names and short 1-3 word queries must NEVER false-trigger strict check
        for movie_title in ("KGF 2", "Kaise Kahoon", "Kahaani", "Link", "Kaise Hua?", "Bot help", "Premium?", "/start"):
            self.assertFalse(is_bot_help_query(movie_title, is_group=False), f"False positive for {movie_title!r}")
            self.assertFalse(is_bot_help_query(movie_title, is_group=True), f"Group false positive for {movie_title!r}")

        # 4+ words with '?' or clear multi-word help phrase trigger strict check
        self.assertTrue(is_bot_help_query("Yeh bot kaise kaam karta hai?", is_group=False))
        self.assertTrue(is_bot_help_query("movie kaise download karu", is_group=False))
        self.assertTrue(is_bot_help_query("yeh movie download nahi ho rahi", is_group=True))
        self.assertTrue(is_bot_help_query("how to download from this bot", is_group=True))
        self.assertTrue(is_bot_help_query("bhai premium kaise lena hai", is_group=True))
        self.assertTrue(is_bot_help_query("mera file nahi chal raha yaar", is_group=True))
        self.assertFalse(is_bot_help_query("Pushpa 2 The Rule Hindi", is_group=True))

        # Short query (<4 words) without mention/reply stays False in groups
        self.assertFalse(is_bot_help_query("kaise download karu", is_group=True, is_mentioned=False, is_reply_to_bot=False))
        # Explicit group @mention or reply-to-bot triggers directly
        self.assertTrue(is_bot_help_query("kaise download karu", is_group=True, is_mentioned=True))
        self.assertTrue(is_bot_help_query("movie kahan hai", is_group=True, is_reply_to_bot=True))

    def test_db_first_ai_fallback_in_execute_search_screen(self) -> None:
        from handlers.user.search import execute_search_screen

        async def _run() -> None:
            cache = MagicMock()
            cache.get_json = AsyncMock(return_value=None)
            cache.set_json = AsyncMock()
            repos = MagicMock()
            repos.get_setting = AsyncMock(return_value={"ai_assistant_enabled": True, "fuzzy_search_enabled": False})
            repos.record_search = AsyncMock()
            repos.list_all_file_titles = AsyncMock(return_value=[])
            premium = MagicMock()
            premium.consume_request = AsyncMock(return_value=(True, {"is_premium": False, "daily_limit": 3}))
            premium.get_user_tier_info = AsyncMock(return_value={"is_premium": False})
            premium.refund_request = AsyncMock()
            settings = SimpleNamespace(
                results_per_page=8,
                search_cache_ttl_seconds=180,
                funny_dubed="Custom Roast Bro",
            )
            t = lambda key, **kw: key
            ai_support = MagicMock()
            ai_support.is_configured = True
            ai_support.ask = AsyncMock(return_value={"ok": True, "text": "AI Help Reply"})

            # 1. DB HIT: returns movie results and NEVER calls AI
            repos.search_files = AsyncMock(
                return_value=[
                    {
                        "fingerprint": "fp1234567890",
                        "title": "How to Use Love Properly",
                        "file_name": "How.to.Use.Love.Properly.1080p.mkv",
                        "quality": "1080p",
                        "size_bytes": 1024 * 1024 * 500,
                    }
                ]
            )
            txt, kb, _ = await execute_search_screen(
                user_id=10,
                raw_query="How to use love properly?",
                repos=repos,
                cache=cache,
                premium=premium,
                settings=settings,
                t=t,
                is_group=True,
                ai_support=ai_support,
            )
            ai_support.ask.assert_not_awaited()
            self.assertIsNotNone(kb)

            # 2. DB MISS + short movie name ("Kaise Kahoon"): NEVER calls AI, returns 3-step Not Found
            repos.search_files = AsyncMock(return_value=[])
            reset_search_tracker()
            txt_nf, kb_nf, _ = await execute_search_screen(
                user_id=11,
                raw_query="Kaise Kahoon",
                repos=repos,
                cache=cache,
                premium=premium,
                settings=settings,
                t=t,
                is_group=True,
                ai_support=ai_support,
            )
            ai_support.ask.assert_not_awaited()
            self.assertIn("<code>Kaise Kahoon</code>", txt_nf)
            self.assertIsNotNone(kb_nf)

            # 3. DB MISS + strict 4+ word help query: calls AI and refunds quota
            txt_ai, kb_ai, _ = await execute_search_screen(
                user_id=12,
                raw_query="Yeh bot kaise kaam karta hai?",
                repos=repos,
                cache=cache,
                premium=premium,
                settings=settings,
                t=t,
                is_group=True,
                ai_support=ai_support,
            )
            ai_support.ask.assert_awaited_once()
            premium.refund_request.assert_awaited_once_with(12, is_admin=False)
            self.assertEqual(txt_ai, "AI Help Reply")
            self.assertIsNone(kb_ai)

        asyncio.run(_run())

    def test_sanitize_strips_code_and_filenames(self) -> None:
        out = sanitize_support_reply("Check handlers/user/search.py and run ```print(1)``` for details.")
        self.assertNotIn("search.py", out)
        self.assertNotIn("print(1)", out)

    def test_key_rotation_on_429_and_graceful_fallback(self) -> None:
        async def _run() -> None:
            client = _FakeHttpClient(
                [
                    _FakeResponse(429),
                    _FakeResponse(
                        200,
                        {"candidates": [{"content": {"parts": [{"text": "Bas movie ka exact naam bhej de boss!"}]}}]},
                    ),
                ]
            )
            svc = GeminiSupportService(api_keys=("keyA", "keyB"), model="gemini-2.5-flash", http_client=client)
            res = await svc.ask(10, "kaise kaam karta hai", is_premium=False, now=100.0)
            self.assertTrue(res["ok"])
            self.assertFalse(res["fallback"])
            self.assertEqual(client.calls[0]["headers"]["x-goog-api-key"], "keyA")
            self.assertEqual(client.calls[1]["headers"]["x-goog-api-key"], "keyB")
            self.assertIn("exact naam", res["text"])

            # Total failure falls back gracefully without crashing
            fail_client = _FakeHttpClient([_FakeResponse(429), _FakeResponse(500)])
            fail_svc = GeminiSupportService(api_keys=("k1", "k2"), http_client=fail_client)
            fb = await fail_svc.ask(20, "help", is_premium=True, now=100.0)
            self.assertTrue(fb["ok"])
            self.assertTrue(fb["fallback"])
            self.assertTrue(len(fb["text"]) > 10)

        asyncio.run(_run())

    def test_free_1h_vs_premium_30s_cooldown(self) -> None:
        async def _run() -> None:
            ok_resp = lambda: _FakeResponse(
                200,
                {"candidates": [{"content": {"parts": [{"text": "Done boss!"}]}}]},
            )
            client = _FakeHttpClient([ok_resp(), ok_resp(), ok_resp(), ok_resp()])
            svc = GeminiSupportService(api_key="k1", http_client=client)

            # Free user: 1h (3600s) cooldown
            r1 = await svc.ask(501, "help", is_premium=False, now=1000.0)
            self.assertTrue(r1["ok"])
            r_blocked = await svc.ask(501, "help", is_premium=False, now=1000.0 + 120.0)
            self.assertFalse(r_blocked["ok"])
            self.assertTrue(r_blocked["cooldown"])
            self.assertIn("30s", r_blocked["text"])
            r_after = await svc.ask(501, "help", is_premium=False, now=1000.0 + FREE_AI_COOLDOWN_SECONDS)
            self.assertTrue(r_after["ok"])

            # Premium user: 30s cooldown
            p1 = await svc.ask(601, "help", is_premium=True, now=2000.0)
            self.assertTrue(p1["ok"])
            p_blocked = await svc.ask(601, "help", is_premium=True, now=2010.0)
            self.assertFalse(p_blocked["ok"])
            self.assertTrue(p_blocked["cooldown"])
            p_after = await svc.ask(601, "help", is_premium=True, now=2000.0 + PREMIUM_AI_COOLDOWN_SECONDS)
            self.assertTrue(p_after["ok"])

        asyncio.run(_run())

    def test_admin_settings_has_ai_assistant_toggle(self) -> None:
        kb_on = admin_settings_keyboard(
            maintenance_mode=False,
            force_sub_enabled=False,
            fuzzy_enabled=True,
            ai_assistant_enabled=True,
        )
        cbs = [b.callback_data for row in kb_on.inline_keyboard for b in row]
        texts = [b.text for row in kb_on.inline_keyboard for b in row]
        self.assertIn("admin:toggle:ai_assistant_enabled", cbs)
        self.assertIn("🤖 AI Assistant: ON", texts)

        kb_off = admin_settings_keyboard(
            maintenance_mode=False,
            force_sub_enabled=False,
            fuzzy_enabled=True,
            ai_assistant_enabled=False,
        )
        texts_off = [b.text for row in kb_off.inline_keyboard for b in row]
        self.assertIn("🤖 AI Assistant: OFF", texts_off)

    def test_disabled_when_no_api_key(self) -> None:
        svc = GeminiSupportService(api_keys=(), api_key="")
        self.assertFalse(svc.is_configured)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
