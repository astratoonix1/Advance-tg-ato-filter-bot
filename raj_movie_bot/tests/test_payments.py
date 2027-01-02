# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for manual payment verification workflow rules."""

from __future__ import annotations

import asyncio
import unittest

from payments.plans import TOPUP_PACKS, format_plan_line, topup_button_label
from payments.workflow import PaymentStatus, PaymentWorkflow, can_transition


class FakeRepos:
    def __init__(self) -> None:
        self.admins = {1001}
        self.plans = {
            "plan_7d": {
                "plan_id": "plan_7d",
                "name": "Starter — 7 Days",
                "emoji": "⭐",
                "badge": "",
                "duration_days": 7,
                "price": 35,
                "currency": "INR",
                "daily_search_limit": 15,
                "benefits": ["Fast Direct Delivery", "Priority Requests"],
                "active": True,
            },
            "plan_30d": {
                "plan_id": "plan_30d",
                "name": "Monthly — 30 Days",
                "emoji": "🔥",
                "badge": "Popular · Save ~21%",
                "duration_days": 30,
                "price": 119,
                "currency": "INR",
                "daily_search_limit": 20,
                "benefits": ["Fast Delivery", "Priority Requests", "Admin Support"],
                "active": True,
            },
            "plan_90d": {
                "plan_id": "plan_90d",
                "name": "Quarterly — 90 Days",
                "emoji": "💎",
                "badge": "Save ~34%",
                "duration_days": 90,
                "price": 299,
                "currency": "INR",
                "daily_search_limit": 35,
                "benefits": ["Priority Support", "Faster Uploads", "No Wait Queue"],
                "active": True,
            },
            "plan_180d": {
                "plan_id": "plan_180d",
                "name": "Half-Yearly — 180 Days",
                "emoji": "🚀",
                "badge": "Save ~41%",
                "duration_days": 180,
                "price": 529,
                "currency": "INR",
                "daily_search_limit": 50,
                "benefits": ["Full Admin Support", "Website Support", "Early Access"],
                "active": True,
            },
            "plan_365d": {
                "plan_id": "plan_365d",
                "name": "Yearly — 365 Days",
                "emoji": "👑",
                "badge": "Best Value · Save ~51%",
                "duration_days": 365,
                "price": 899,
                "currency": "INR",
                "daily_search_limit": 100,
                "benefits": ["Full Admin Care", "Website Support", "Premium User List", "Custom Requests"],
                "active": True,
            },
        }
        self.payments: dict[str, dict] = {}
        self.premium: dict[int, dict] = {}
        self.extra_searches: dict[int, int] = {}
        self.logs: list[dict] = []

    async def is_admin(self, user_id: int) -> bool:
        return user_id in self.admins

    async def get_plan(self, plan_id: str):
        return self.plans.get(plan_id)

    async def create_payment_request(self, **kwargs):
        pid = f"PAY-TEST{len(self.payments) + 1:04d}"
        doc = {"payment_id": pid, "status": "pending", **kwargs}
        self.payments[pid] = doc
        return doc

    async def get_payment(self, payment_id: str):
        return self.payments.get(payment_id)

    async def update_payment_status(self, payment_id: str, new_status: str, reviewed_by: int, review_note: str = ""):
        doc = self.payments.get(payment_id)
        if not doc or doc["status"] != "pending":
            return None
        doc["status"] = new_status
        doc["reviewed_by"] = reviewed_by
        doc["review_note"] = review_note
        return doc

    async def grant_premium(self, **kwargs):
        self.premium[kwargs["user_id"]] = kwargs
        return kwargs

    async def add_extra_searches(self, user_id: int, amount: int) -> int:
        uid = int(user_id)
        self.extra_searches[uid] = self.extra_searches.get(uid, 0) + int(amount)
        return self.extra_searches[uid]

    async def log_activity(self, event_type: str, message: str, **kwargs):
        self.logs.append({"event_type": event_type, "message": message, **kwargs})


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class TestPaymentsWorkflow(unittest.TestCase):
    def test_state_transitions_strict(self) -> None:
        self.assertTrue(can_transition("pending", PaymentStatus.APPROVED))
        self.assertTrue(can_transition("pending", PaymentStatus.REJECTED))
        self.assertFalse(can_transition("approved", PaymentStatus.REJECTED))
        self.assertFalse(can_transition("rejected", PaymentStatus.APPROVED))

    def test_manual_admin_verification_required(self) -> None:
        async def run() -> None:
            repos = FakeRepos()
            wf = PaymentWorkflow(repos)  # type: ignore[arg-type]

            payment = await wf.submit_request(user_id=2002, plan_id="plan_30d", reference_id="UPI123456789")
            self.assertEqual(payment["status"], "pending")
            self.assertEqual(payment["amount"], 119)
            self.assertNotIn(2002, repos.premium)

            with self.assertRaises(PermissionError):
                await wf.approve_payment(payment_id=payment["payment_id"], admin_id=9999)

            approved, prem = await wf.approve_payment(payment_id=payment["payment_id"], admin_id=1001)
            self.assertEqual(approved["status"], "approved")
            self.assertEqual(prem["duration_days"], 30)
            self.assertEqual(prem["daily_search_limit"], 20)

            with self.assertRaises(ValueError):
                await wf.reject_payment(payment_id=payment["payment_id"], admin_id=1001)

            # Verify each plan grants its exact quota (15/20/35/50/100)
            for idx, (pid, price, quota) in enumerate(
                [
                    ("plan_7d", 35, 15),
                    ("plan_30d", 119, 20),
                    ("plan_90d", 299, 35),
                    ("plan_180d", 529, 50),
                    ("plan_365d", 899, 100),
                ],
                start=1,
            ):
                p = await wf.submit_request(user_id=3000 + idx, plan_id=pid, reference_id=f"UPIREF000{idx}")
                self.assertEqual(p["amount"], price)
                _, granted = await wf.approve_payment(payment_id=p["payment_id"], admin_id=1001)
                self.assertEqual(granted["daily_search_limit"], quota)

            # Zero-priced plan rejected
            repos.plans["plan_bad"] = {"plan_id": "plan_bad", "active": True, "price": 0, "duration_days": 7}
            with self.assertRaises(ValueError):
                await wf.submit_request(user_id=4001, plan_id="plan_bad", reference_id="UPIBAD0001")

        asyncio.run(run())

    def test_invalid_reference_rejected(self) -> None:
        async def run() -> None:
            repos = FakeRepos()
            wf = PaymentWorkflow(repos)  # type: ignore[arg-type]
            with self.assertRaises(ValueError):
                await wf.submit_request(user_id=2002, plan_id="plan_30d", reference_id="x")

        asyncio.run(run())

    def test_format_plan_line(self) -> None:
        from payments.plans import plan_button_label

        starter = {
            "plan_id": "plan_7d",
            "name": "Starter — 7 Days",
            "emoji": "⭐",
            "badge": "₹5.00/day",  # Legacy duplicate badge must be suppressed
            "duration_days": 7,
            "price": 35,
            "currency": "INR",
            "daily_search_limit": 15,
            "benefits": ["Fast Direct Delivery", "Priority Requests"],
        }
        starter_line = format_plan_line(starter)
        self.assertEqual(starter_line.count("₹5.00/day"), 1)
        self.assertNotIn("~₹5.00/day", starter_line)
        self.assertIn("Daily Quota: <b>15</b> searches/day · Fast Direct Delivery · Priority Requests", starter_line)
        self.assertEqual(plan_button_label(starter), "⭐ 7 Days — ₹35")

        plan = {
            "plan_id": "plan_30d",
            "name": "Monthly — 30 Days",
            "emoji": "🔥",
            "badge": "Popular · Save ~21%",
            "duration_days": 30,
            "price": 119,
            "currency": "INR",
            "daily_search_limit": 20,
            "benefits": ["Fast Delivery", "Priority Requests", "Admin Support"],
        }
        line = format_plan_line(plan)
        self.assertIn("Monthly — 30 Days", line)
        self.assertIn("₹119", line)
        self.assertIn("~₹3.97/day", line)
        self.assertIn("Popular · Save ~21%", line)
        self.assertIn("Daily Quota: <b>20</b> searches/day · Fast Delivery · Priority Requests · Admin Support", line)
        self.assertEqual(plan_button_label(plan), "🔥 30 Days — ₹119")

    def test_topup_packs_and_approval_flow(self) -> None:
        from keyboards.user_kb import plans_keyboard, quota_exceeded_keyboard, topup_keyboard

        expected = [
            ("topup_5", 5, 0, 5, 5, "5 Searches — ₹5"),
            ("topup_10", 10, 1, 11, 10, "10 Searches — ₹10 (+1 Free)"),
            ("topup_20", 20, 2, 22, 20, "20 Searches — ₹20 (+2 Free)"),
            ("topup_30", 30, 3, 33, 29, "30 Searches — ₹29 (+3 Free)"),
            ("topup_50", 50, 5, 55, 49, "50 Searches — ₹49 (+5 Free)"),
            ("topup_80", 80, 8, 88, 79, "80 Searches — ₹79 (+8 Free)"),
            ("topup_100", 100, 10, 110, 99, "100 Searches — ₹99 (+10 Free)"),
        ]
        self.assertEqual(len(TOPUP_PACKS), 7)
        for pack, (pid, base, bonus, total, price, label) in zip(TOPUP_PACKS, expected):
            self.assertEqual(pack["pack_id"], pid)
            self.assertEqual(pack["base_searches"], base)
            self.assertEqual(pack["bonus_searches"], bonus)
            self.assertEqual(pack["total_searches"], total)
            self.assertEqual(pack["price"], price)
            self.assertEqual(topup_button_label(pack), label)

        plans_kb = plans_keyboard([], lambda k, **kw: k)
        plans_cbs = [(b.text, b.callback_data) for row in plans_kb.inline_keyboard for b in row]
        self.assertIn(("⚡ Search Top-Up", "menu:topup"), plans_cbs)

        quota_kb = quota_exceeded_keyboard(is_group=False)
        self.assertEqual(
            [(b.text, b.callback_data) for b in quota_kb.inline_keyboard[0]],
            [("💎 View Premium Plans", "menu:premium"), ("⚡ Search Top-Up", "menu:topup")],
        )

        tu_kb = topup_keyboard(TOPUP_PACKS)
        tu_buttons = [(b.text, b.callback_data) for row in tu_kb.inline_keyboard for b in row]
        self.assertEqual(len(tu_buttons), 9)
        self.assertIn(("🎧 Voice Guide", "voice:topup"), tu_buttons)
        self.assertEqual(tu_buttons[-1], ("⬅️ Back", "menu:premium"))

        async def run() -> None:
            repos = FakeRepos()
            wf = PaymentWorkflow(repos)  # type: ignore[arg-type]

            with self.assertRaises(ValueError):
                await wf.submit_request(user_id=5001, plan_id="topup_999", reference_id="UPITOPBAD1", payment_type="topup")

            # Submit & approve 10 (+1 Free) -> credits 11 total, no premium subscription
            p1 = await wf.submit_request(
                user_id=5001,
                plan_id="topup_10",
                reference_id="UPITOP0010",
                payment_type="topup",
            )
            self.assertEqual(p1["payment_type"], "topup")
            self.assertEqual(p1["amount"], 10)
            self.assertEqual(p1["duration_days"], 0)
            self.assertEqual(p1["topup_searches"], 11)
            self.assertEqual(repos.extra_searches.get(5001, 0), 0)

            updated1, res1 = await wf.approve_payment(payment_id=p1["payment_id"], admin_id=1001)
            self.assertEqual(updated1["status"], "approved")
            self.assertEqual(res1, {"payment_type": "topup", "added_searches": 11, "extra_searches": 11})
            self.assertNotIn(5001, repos.premium)

            # Submit & approve 100 (+10 Free) -> stacks cumulatively to 121
            p2 = await wf.submit_request(
                user_id=5001,
                plan_id="topup_100",
                reference_id="UPITOP0100",
                payment_type="topup",
            )
            _, res2 = await wf.approve_payment(payment_id=p2["payment_id"], admin_id=1001)
            self.assertEqual(res2, {"payment_type": "topup", "added_searches": 110, "extra_searches": 121})

        asyncio.run(run())

    def test_voice_guides_and_default_upi_qr(self) -> None:
        import os
        import types
        from unittest.mock import AsyncMock, MagicMock, patch

        from config import load_settings
        from database.collections import DEFAULT_PLANS
        from handlers.user.payments import (
            _PREMIUM_VOICE_PATH,
            _TOPUP_VOICE_PATH,
            _VOICE_FILE_ID_CACHE,
            _build_payment_caption,
            _build_topup_caption,
            _resolve_qr_source,
            _send_promo_audio,
            cb_premium_menu,
            cb_topup_menu,
        )
        from payments.plans import TOPUP_PACKS

        self.assertTrue(_PREMIUM_VOICE_PATH.is_file())
        self.assertGreater(_PREMIUM_VOICE_PATH.stat().st_size, 100_000)
        self.assertTrue(_TOPUP_VOICE_PATH.is_file())
        self.assertGreater(_TOPUP_VOICE_PATH.stat().st_size, 100_000)

        env = {
            "BOT_TOKEN": "123456:TESTTOKEN",
            "OWNER_ID": "12345",
            "MONGO_URI": "mongodb://localhost:27017",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = load_settings(validate=True)
        self.assertEqual(cfg.upi_id, "rajdev9101@oksbi")
        self.assertEqual(cfg.payment_upi_id, "rajdev9101@oksbi")
        self.assertEqual(cfg.payment_qr_url, "assets/upi_qr.png")

        kind, source = _resolve_qr_source(cfg.payment_qr_url)
        self.assertEqual(kind, "file")
        self.assertIsNotNone(source)

        for plan in DEFAULT_PLANS:
            cap = _build_payment_caption(
                plan,
                upi_id=cfg.upi_id,
                payment_note="",
                instructions=cfg.payment_instructions,
            )
            self.assertIn("rajdev9101@oksbi", cap)
            self.assertLessEqual(len(cap), 1020)

        for pack in TOPUP_PACKS:
            cap = _build_topup_caption(
                pack,
                upi_id=cfg.upi_id,
                payment_note="",
                instructions=cfg.payment_instructions,
            )
            self.assertIn("rajdev9101@oksbi", cap)
            self.assertLessEqual(len(cap), 1020)

        class _PayRepos:
            async def list_plans(self, active_only: bool = True) -> list[dict]:
                return list(DEFAULT_PLANS)

            async def get_setting(self, key: str, default=None):
                return {}

            async def get_extra_searches(self, user_id: int) -> int:
                return 0

        self.assertEqual(cfg.voice_guide_cooldown_seconds, 600)

        async def _run_audio() -> None:
            from handlers.user.payments import _VOICE_LAST_SENT_AT

            _VOICE_FILE_ID_CACHE.clear()
            _VOICE_LAST_SENT_AT.clear()
            sent_prem = types.SimpleNamespace(audio=types.SimpleNamespace(file_id="FID_RAJ"))
            sent_top = types.SimpleNamespace(audio=types.SimpleNamespace(file_id="FID_DEV"))

            msg_prem = MagicMock(answer_audio=AsyncMock(return_value=sent_prem))
            cb_prem = MagicMock(from_user=types.SimpleNamespace(id=1), message=msg_prem, answer=AsyncMock())
            msg_top = MagicMock(answer_audio=AsyncMock(return_value=sent_top))
            cb_top = MagicMock(from_user=types.SimpleNamespace(id=1), message=msg_top, answer=AsyncMock())

            with patch("handlers.user.payments.safe_edit_or_send", new=AsyncMock()), patch(
                "handlers.user.payments.render_screen", new=AsyncMock()
            ):
                # Opening Premium and Top-Up screens must NEVER auto-send audio
                await cb_premium_menu(cb_prem, cfg, _PayRepos(), lambda k, **kw: k)  # type: ignore[arg-type]
                await cb_topup_menu(cb_top, cfg, _PayRepos(), lambda k, **kw: k)  # type: ignore[arg-type]
                msg_prem.answer_audio.assert_not_awaited()
                msg_top.answer_audio.assert_not_awaited()

                # Direct _send_promo_audio calls still enforce independent 600s cooldowns and file_id cache
                await _send_promo_audio(cb_prem, path=_PREMIUM_VOICE_PATH, title="P", performer="Raj Dev", caption="c")
                await _send_promo_audio(cb_prem, path=_PREMIUM_VOICE_PATH, title="P", performer="Raj Dev", caption="c")
                await _send_promo_audio(cb_top, path=_TOPUP_VOICE_PATH, title="T", performer="Raj Dev", caption="c")
                await _send_promo_audio(cb_top, path=_TOPUP_VOICE_PATH, title="T", performer="Raj Dev", caption="c")
                self.assertEqual(msg_prem.answer_audio.await_count, 1)
                self.assertEqual(msg_top.answer_audio.await_count, 1)
                self.assertIn((1, "premium_guide.mp3"), _VOICE_LAST_SENT_AT)
                self.assertIn((1, "topup_guide.mp3"), _VOICE_LAST_SENT_AT)

                # Before 600s elapses, both remain blocked
                _VOICE_LAST_SENT_AT[(1, "premium_guide.mp3")] -= 590.0
                _VOICE_LAST_SENT_AT[(1, "topup_guide.mp3")] -= 590.0
                await _send_promo_audio(cb_prem, path=_PREMIUM_VOICE_PATH, title="P", performer="Raj Dev", caption="c")
                await _send_promo_audio(cb_top, path=_TOPUP_VOICE_PATH, title="T", performer="Raj Dev", caption="c")
                self.assertEqual(msg_prem.answer_audio.await_count, 1)
                self.assertEqual(msg_top.answer_audio.await_count, 1)

                # Once premium_guide.mp3 600s cooldown expires, Premium reuses cached FID_RAJ while Top-Up stays blocked
                _VOICE_LAST_SENT_AT[(1, "premium_guide.mp3")] -= 11.0
                await _send_promo_audio(cb_prem, path=_PREMIUM_VOICE_PATH, title="P", performer="Raj Dev", caption="c")
                await _send_promo_audio(cb_top, path=_TOPUP_VOICE_PATH, title="T", performer="Raj Dev", caption="c")
                self.assertEqual(msg_prem.answer_audio.await_count, 2)
                self.assertEqual(msg_top.answer_audio.await_count, 1)
                first_audio = msg_prem.answer_audio.call_args_list[0].kwargs["audio"]
                second_audio = msg_prem.answer_audio.call_args_list[1].kwargs["audio"]
                self.assertTrue(hasattr(first_audio, "path") and str(first_audio.path).endswith("premium_guide.mp3"))
                self.assertEqual(second_audio, "FID_RAJ")

                # Once topup_guide.mp3 600s cooldown expires, Top-Up reuses cached FID_DEV
                _VOICE_LAST_SENT_AT[(1, "topup_guide.mp3")] -= 11.0
                await _send_promo_audio(cb_top, path=_TOPUP_VOICE_PATH, title="T", performer="Raj Dev", caption="c")
                self.assertEqual(msg_top.answer_audio.await_count, 2)
                first_top = msg_top.answer_audio.call_args_list[0].kwargs["audio"]
                second_top = msg_top.answer_audio.call_args_list[1].kwargs["audio"]
                self.assertTrue(hasattr(first_top, "path") and str(first_top.path).endswith("topup_guide.mp3"))
                self.assertEqual(second_top, "FID_DEV")

                # Different user (id=2) is unaffected by user 1's cooldowns and immediately gets cached FID_RAJ/FID_DEV
                cb_prem_u2 = MagicMock(from_user=types.SimpleNamespace(id=2), message=msg_prem, answer=AsyncMock())
                cb_top_u2 = MagicMock(from_user=types.SimpleNamespace(id=2), message=msg_top, answer=AsyncMock())
                await _send_promo_audio(cb_prem_u2, path=_PREMIUM_VOICE_PATH, title="P", performer="Raj Dev", caption="c")
                await _send_promo_audio(cb_top_u2, path=_TOPUP_VOICE_PATH, title="T", performer="Raj Dev", caption="c")
                self.assertEqual(msg_prem.answer_audio.await_count, 3)
                self.assertEqual(msg_top.answer_audio.await_count, 3)
                self.assertEqual(msg_prem.answer_audio.call_args_list[2].kwargs["audio"], "FID_RAJ")
                self.assertEqual(msg_top.answer_audio.call_args_list[2].kwargs["audio"], "FID_DEV")

            # Make sure _send_promo_audio handles missing message cleanly
            await _send_promo_audio(
                MagicMock(message=None),
                path=_PREMIUM_VOICE_PATH,
                title="Test",
                performer="Raj Dev",
                caption="Test",
            )
            _VOICE_FILE_ID_CACHE.clear()
            _VOICE_LAST_SENT_AT.clear()

        asyncio.run(_run_audio())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
