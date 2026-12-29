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
            "plan_30d": {
                "plan_id": "plan_30d",
                "name": "Monthly Pro",
                "duration_days": 30,
                "price": 149,
                "currency": "INR",
                "daily_search_limit": 250,
                "active": True,
            }
        }
        self.payments: dict[str, dict] = {}
        self.premium: dict[int, dict] = {}
        self.logs: list[dict] = []

    async def is_admin(self, user_id: int) -> bool:
        return user_id in self.admins

    async def get_plan(self, plan_id: str):
        return self.plans.get(plan_id)

    async def create_payment_request(self, **kwargs):
        pid = "PAY-TEST0001"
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
            self.assertNotIn(2002, repos.premium)

            with self.assertRaises(PermissionError):
                await wf.approve_payment(payment_id=payment["payment_id"], admin_id=9999)

            approved, prem = await wf.approve_payment(payment_id=payment["payment_id"], admin_id=1001)
            self.assertEqual(approved["status"], "approved")
            self.assertEqual(prem["duration_days"], 30)

            with self.assertRaises(ValueError):
                await wf.reject_payment(payment_id=payment["payment_id"], admin_id=1001)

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

        plan = {
            "name": "Monthly — 30 Days",
            "emoji": "🔥",
            "badge": "Popular · Save ~18%",
            "duration_days": 30,
            "price": 35,
            "currency": "INR",
            "daily_search_limit": 250,
        }
        line = format_plan_line(plan)
        self.assertIn("Monthly — 30 Days", line)
        self.assertIn("₹35", line)
        self.assertIn("Popular · Save ~18%", line)
        self.assertEqual(plan_button_label(plan), "🔥 30 Days — ₹35")


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
