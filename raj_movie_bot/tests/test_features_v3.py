# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for Get File poster flow, auto-delete timer, 5 rotating banners, and INR Migration 003."""

from __future__ import annotations

import asyncio
import os
import pathlib
import random
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import branding
from config import load_settings
from database.collections import DEFAULT_PLANS, Collections
from payments.plans import format_amount, plan_button_label
from services.auto_delete import (
    append_auto_delete_notice,
    format_auto_delete_notice,
    schedule_message_deletion,
    sweep_due_deletions,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent


class _FakeDeleteRepos:
    def __init__(self) -> None:
        self.records: dict[tuple[int, int], dict] = {}

    async def schedule_pending_delete(self, *, chat_id: int, message_id: int, delete_at: datetime) -> None:
        self.records[(chat_id, message_id)] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "delete_at": delete_at,
        }

    async def list_due_pending_deletes(self, *, now: datetime | None = None, limit: int = 100):
        cutoff = now or datetime.now(timezone.utc)
        due = [row for row in self.records.values() if row["delete_at"] <= cutoff]
        return sorted(due, key=lambda r: r["delete_at"])[:limit]

    async def remove_pending_delete(self, chat_id: int, message_id: int) -> None:
        self.records.pop((chat_id, message_id), None)


class _FakeBot:
    def __init__(self, fail_map: dict[tuple[int, int], Exception] | None = None) -> None:
        self.deleted: list[tuple[int, int]] = []
        self.fail_map = fail_map or {}

    async def delete_message(self, *, chat_id: int, message_id: int) -> None:
        err = self.fail_map.get((chat_id, message_id))
        if err is not None:
            raise err
        self.deleted.append((chat_id, message_id))


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class TestFeaturesV3(unittest.TestCase):
    def test_five_rotating_banner_images_exist_and_are_valid_jpegs(self) -> None:
        banners = branding.list_local_banner_paths()
        self.assertEqual(len(banners), 5, f"Expected 5 banners under assets/banners/, found {banners}")
        for idx, path in enumerate(banners, start=1):
            self.assertEqual(path.name, f"banner_{idx}.jpg")
            data = path.read_bytes()
            self.assertGreater(len(data), 10_000, f"{path.name} is unexpectedly small")
            self.assertLess(len(data), 1_000_000, f"{path.name} exceeds 1 MB")
            self.assertEqual(data[:3], b"\xff\xd8\xff", f"{path.name} is not a valid JPEG")

    def test_banner_rotation_never_repeats_previous_index(self) -> None:
        candidates = ["b1", "b2", "b3", "b4", "b5"]
        rng = random.Random(42)
        last: int | None = None
        seen: set[int] = set()
        for _ in range(30):
            idx, item = branding.select_rotating_banner(candidates, last, rng=rng)
            if last is not None:
                self.assertNotEqual(idx, last)
            self.assertEqual(item, candidates[idx])
            seen.add(idx)
            last = idx
        self.assertEqual(seen, {0, 1, 2, 3, 4})

    def test_start_handler_supports_banner_urls_rotation_order(self) -> None:
        start_py = (ROOT / "handlers" / "user" / "start.py").read_text(encoding="utf-8")
        self.assertIn("settings.banner_urls", start_py)
        self.assertIn("settings.banner_url", start_py)
        self.assertIn("list_local_banner_paths()", start_py)
        self.assertIn("select_rotating_banner(", start_py)
        self.assertIn("_LAST_BANNER_INDEX_BY_USER", start_py)
        self.assertIn("link_preview_options=_NO_PREVIEW", start_py)
        self.assertIn("send_file_to_pm(", start_py)

    def test_poster_get_file_and_request_fallback_wiring(self) -> None:
        from keyboards.user_kb import movie_poster_keyboard
        from localization.manager import LocalizationManager

        i18n = LocalizationManager("en")
        en_t = lambda key, **kw: i18n.translate("en", key, **kw)
        kb_avail = movie_poster_keyboard(file_count=2, tmdb_id=101, t=en_t)
        avail_btns = [b for row in kb_avail.inline_keyboard for b in row]
        self.assertTrue(any(b.text == "📥 Get File" for b in avail_btns))
        self.assertTrue(any(b.callback_data == "msg:close" for b in avail_btns))

        kb_req = movie_poster_keyboard(file_count=0, tmdb_id=101, t=en_t)
        req_btns = [b for row in kb_req.inline_keyboard for b in row]
        self.assertTrue(any(b.text == "📩 Request Movie" for b in req_btns))

        user_kb = (ROOT / "keyboards" / "user_kb.py").read_text(encoding="utf-8")
        disc_kb_block = user_kb.split("def discovery_pagination_keyboard", 1)[1].split("\ndef ", 1)[0]
        self.assertIn('build_callback_data("dbmv", movie_id)', disc_kb_block)

        disc_py = (ROOT / "handlers" / "user" / "discovery.py").read_text(encoding="utf-8")
        self.assertIn('@router.callback_query(F.data.startswith("getfile:"))', disc_py)
        self.assertIn('@router.callback_query(F.data.startswith("getpg:"))', disc_py)
        self.assertIn('@router.callback_query(F.data.startswith("dbmv:"))', disc_py)
        self.assertIn('@router.callback_query(F.data.startswith("reqmv:"))', disc_py)
        self.assertIn("handle_file_delivery_callback(", disc_py)
        self.assertIn("file_selector_keyboard(", disc_py)
        self.assertIn("movie_poster_keyboard(", disc_py)
        self.assertIn("render_screen(", disc_py)

    def test_auto_delete_notice_and_disable_on_zero(self) -> None:
        self.assertEqual(format_auto_delete_notice(0), "")
        self.assertEqual(format_auto_delete_notice(-5), "")
        self.assertEqual(append_auto_delete_notice("<b>Title</b>", 0), "<b>Title</b>")
        notice = format_auto_delete_notice(10)
        self.assertIn("10 minutes", notice)
        self.assertIn("Saved Messages", notice)
        combined = append_auto_delete_notice("<b>Title</b>", 10)
        self.assertTrue(combined.startswith("<b>Title</b>\n\n⏳"))

    def test_auto_delete_scheduling_and_sweep(self) -> None:
        async def run() -> None:
            repos = _FakeDeleteRepos()
            base_now = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)

            disabled = await schedule_message_deletion(repos, chat_id=100, message_id=1, minutes=0, now=base_now)
            self.assertIsNone(disabled)
            self.assertEqual(repos.records, {})

            due_at = await schedule_message_deletion(repos, chat_id=100, message_id=2, minutes=10, now=base_now)
            self.assertEqual(due_at, base_now + timedelta(minutes=10))
            await schedule_message_deletion(repos, chat_id=100, message_id=3, minutes=20, now=base_now)

            bot = _FakeBot()
            # Before due time: nothing deleted
            res_early = await sweep_due_deletions(bot, repos, now=base_now + timedelta(minutes=5))
            self.assertEqual(res_early["deleted"], 0)
            self.assertEqual(len(repos.records), 2)

            # At 10 minutes: message 2 deleted and removed, message 3 stays
            res_due = await sweep_due_deletions(bot, repos, now=base_now + timedelta(minutes=10))
            self.assertEqual(res_due["deleted"], 1)
            self.assertEqual(bot.deleted, [(100, 2)])
            self.assertIn((100, 3), repos.records)
            self.assertNotIn((100, 2), repos.records)

        asyncio.run(run())

    def test_inr_default_plans_and_migration_003_present(self) -> None:
        from payments.plans import format_plan_line, plan_per_day_text

        expected = [
            ("plan_7d", 7, 35, 15, "₹5.00/day", "", "⭐ 7 Days — ₹35", "Fast Direct Delivery · Priority Requests"),
            ("plan_30d", 30, 119, 20, "~₹3.97/day", "Popular · Save ~21%", "🔥 30 Days — ₹119", "Fast Delivery · Priority Requests · Admin Support"),
            ("plan_90d", 90, 299, 35, "~₹3.32/day", "Save ~34%", "💎 90 Days — ₹299", "Priority Support · Faster Uploads · No Wait Queue"),
            ("plan_180d", 180, 529, 50, "~₹2.94/day", "Save ~41%", "🚀 180 Days — ₹529", "Full Admin Support · Website Support · Early Access"),
            ("plan_365d", 365, 899, 100, "~₹2.46/day", "Best Value · Save ~51%", "👑 365 Days — ₹899", "Full Admin Care · Website Support · Premium User List · Custom Requests"),
        ]
        self.assertEqual(len(DEFAULT_PLANS), 5)
        for plan, (pid, days, price, quota, per_day, badge, label, benefits) in zip(DEFAULT_PLANS, expected):
            self.assertEqual(plan["plan_id"], pid)
            self.assertEqual(plan["duration_days"], days)
            self.assertEqual(plan["price"], price)
            self.assertEqual(plan["daily_search_limit"], quota)
            self.assertEqual(plan["badge"], badge)
            self.assertEqual(plan["currency"], "INR")
            self.assertEqual(format_amount(price, "INR"), f"₹{price}")
            self.assertEqual(plan_per_day_text(price, days, "INR"), per_day)
            self.assertEqual(plan_button_label(plan), label)
            line = format_plan_line(plan)
            self.assertIn(f"Daily Quota: <b>{quota}</b> searches/day · {benefits}", line)
            self.assertNotIn("1.43", line)

        self.assertEqual(Collections.PENDING_DELETES, "pending_deletes")
        migrations_py = (ROOT / "database" / "migrations.py").read_text(encoding="utf-8")
        self.assertIn("update_inr_plans_and_pending_deletes", migrations_py)
        self.assertIn('(3, "update_inr_plans_and_pending_deletes"', migrations_py)
        self.assertIn('(6, "update_plan_tiers_and_quotas"', migrations_py)
        self.assertIn("Collections.PENDING_DELETES", migrations_py)
        self.assertIn("premium_daily_search_limit", migrations_py)

        indexes_py = (ROOT / "database" / "indexes.py").read_text(encoding="utf-8")
        self.assertIn("Collections.PENDING_DELETES", indexes_py)
        self.assertIn("idx_pending_delete_at", indexes_py)

    def test_payment_qr_flow_and_env_loading(self) -> None:
        env = {
            "BOT_TOKEN": "123456:TESTTOKEN",
            "OWNER_ID": "12345",
            "MONGO_URI": "mongodb://localhost:27017",
            "AUTO_DELETE_MINUTES": "15",
            "BANNER_URLS": "https://example.com/1.jpg, https://example.com/2.jpg",
            "PAYMENT_QR_URL": "https://example.com/qr.jpg",
            "UPI_ID": "merchant@upi",
            "PAYMENT_NOTE": "Include Telegram ID in remarks",
        }
        with patch.dict(os.environ, env, clear=False):
            cfg = load_settings(validate=True)
        self.assertEqual(cfg.auto_delete_minutes, 15)
        self.assertEqual(cfg.banner_urls, ("https://example.com/1.jpg", "https://example.com/2.jpg"))
        self.assertEqual(cfg.payment_qr_url, "https://example.com/qr.jpg")
        self.assertEqual(cfg.upi_id, "merchant@upi")
        self.assertEqual(cfg.payment_note, "Include Telegram ID in remarks")

        pay_py = (ROOT / "handlers" / "user" / "payments.py").read_text(encoding="utf-8")
        self.assertIn("def _resolve_qr_source(", pay_py)
        self.assertIn("def _send_payment_qr_card(", pay_py)
        self.assertIn("settings.payment_qr_url", pay_py)
        self.assertIn("settings.upi_id", pay_py)
        self.assertIn("settings.payment_note", pay_py)
        self.assertIn("link_preview_options=_NO_PREVIEW", pay_py)
        self.assertIn("log_channel.log_event(", pay_py)
        self.assertIn("payment_qr_keyboard(", pay_py)

    def test_tier_based_auto_delete_minutes(self) -> None:
        from services.file_delivery import resolve_auto_delete_minutes

        env = {
            "BOT_TOKEN": "123456:TESTTOKEN",
            "OWNER_ID": "12345",
            "MONGO_URI": "mongodb://localhost:27017",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = load_settings(validate=True)
        self.assertEqual(cfg.auto_delete_minutes, 10)
        self.assertEqual(cfg.premium_auto_delete_minutes, 220)
        self.assertIn("220 minutes (3h 40m)", format_auto_delete_notice(220))
        self.assertIn("10 minutes", format_auto_delete_notice(10))

        class _FakeRepos:
            def __init__(self, prem_users: set[int]) -> None:
                self._prem = prem_users

            async def get_premium(self, user_id: int):
                return {"plan_id": "monthly"} if user_id in self._prem else None

        async def _run() -> None:
            repos = _FakeRepos({200})
            self.assertEqual(await resolve_auto_delete_minutes(repos, cfg, 100), 10)  # type: ignore[arg-type]
            self.assertEqual(await resolve_auto_delete_minutes(repos, cfg, 200), 220)  # type: ignore[arg-type]
            self.assertEqual(
                await resolve_auto_delete_minutes(repos, cfg, 999, is_privileged=True), 220  # type: ignore[arg-type]
            )
            with patch.dict(os.environ, {**env, "AUTO_DELETE_MINUTES": "0"}, clear=True):
                disabled_cfg = load_settings(validate=True)
            self.assertEqual(await resolve_auto_delete_minutes(repos, disabled_cfg, 200), 0)  # type: ignore[arg-type]

        asyncio.run(_run())

    def test_like_reaction_animation_and_fallback(self) -> None:
        from unittest.mock import AsyncMock, MagicMock
        from aiogram.exceptions import TelegramBadRequest
        from utils.telegram_ui import LIKE_REACTION_EMOJIS, react_with_like

        self.assertEqual(len(LIKE_REACTION_EMOJIS), 10)
        self.assertEqual(len(set(LIKE_REACTION_EMOJIS)), 10)
        self.assertIn("👍", LIKE_REACTION_EMOJIS)

        async def _run() -> None:
            bot_ok = MagicMock(set_message_reaction=AsyncMock())
            seen: set[str] = set()
            for idx in range(1, 51):
                ok = await react_with_like(bot_ok, -1001234, idx)
                self.assertTrue(ok)
                kwargs = bot_ok.set_message_reaction.call_args.kwargs
                self.assertEqual(kwargs["chat_id"], -1001234)
                self.assertEqual(kwargs["message_id"], idx)
                self.assertTrue(kwargs["is_big"])
                reaction_item = kwargs["reaction"][0]
                emoji = getattr(reaction_item, "emoji", None) or reaction_item.get("emoji")
                self.assertIn(emoji, LIKE_REACTION_EMOJIS)
                seen.add(emoji)
            # Over 50 random picks, multiple distinct emojis should be selected
            self.assertGreater(len(seen), 3)

            # If a non-thumbs-up emoji is rejected by a group, retries once with 👍 and succeeds
            bot_retry = MagicMock(
                set_message_reaction=AsyncMock(side_effect=[TelegramBadRequest("REACTION_INVALID"), None])
            )
            self.assertTrue(await react_with_like(bot_retry, -1001234, 42, emoji="🔥"))
            self.assertEqual(bot_retry.set_message_reaction.await_count, 2)
            fallback_item = bot_retry.set_message_reaction.call_args_list[1].kwargs["reaction"][0]
            fallback_emoji = getattr(fallback_item, "emoji", None) or fallback_item.get("emoji")
            self.assertEqual(fallback_emoji, "👍")

            # Gracefully ignores disabled/rejected reactions in groups
            bot_err = MagicMock(set_message_reaction=AsyncMock(side_effect=TelegramBadRequest("REACTIONS_TOO_MANY")))
            self.assertFalse(await react_with_like(bot_err, -1001234, 42))

            # Gracefully handles missing message id / bot method
            self.assertFalse(await react_with_like(object(), 123, 1))
            self.assertFalse(await react_with_like(bot_ok, 123, 0))

        asyncio.run(_run())

        search_py = (ROOT / "handlers" / "user" / "search.py").read_text(encoding="utf-8")
        delivery_py = (ROOT / "services" / "file_delivery.py").read_text(encoding="utf-8")
        self.assertIn('react_with_like(bot, message.chat.id, getattr(message, "message_id", 0))', search_py)
        self.assertIn("react_with_like(bot, target_uid, msg_id)", delivery_py)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
