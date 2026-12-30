# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for manual payment verification workflow rules."""

from __future__ import annotations

import asyncio
import unittest

from payments.plans import format_plan_line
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


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
