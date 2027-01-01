# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Strict manual payment verification workflow.

Unverified payments are NEVER automatically approved. Every approval or
rejection requires an explicit server-side authorized admin action.
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, Any

from payments.plans import get_topup_pack, resolve_plan_daily_limit
from utils.security import is_valid_payment_reference

if TYPE_CHECKING:
    from database.repositories import DatabaseRepositories


class PaymentStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


ALLOWED_TRANSITIONS: dict[PaymentStatus, set[PaymentStatus]] = {
    PaymentStatus.PENDING: {PaymentStatus.APPROVED, PaymentStatus.REJECTED},
    PaymentStatus.APPROVED: set(),
    PaymentStatus.REJECTED: set(),
}


def can_transition(current: str, target: PaymentStatus) -> bool:
    """Validate that a payment state transition is permitted."""
    try:
        curr_enum = PaymentStatus(current)
    except ValueError:
        return False
    return target in ALLOWED_TRANSITIONS[curr_enum]


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class PaymentWorkflow:
    """Handles manual payment submission, admin approval, and rejection."""

    def __init__(self, repos: DatabaseRepositories) -> None:
        self._repos = repos

    async def submit_request(
        self,
        *,
        user_id: int,
        plan_id: str,
        reference_id: str = "",
        proof_file_id: str = "",
        payment_type: str = "premium",
    ) -> dict[str, Any]:
        clean_ref = (reference_id or "").strip()
        has_proof = bool(str(proof_file_id or "").strip())
        if clean_ref:
            if not is_valid_payment_reference(clean_ref):
                raise ValueError("Reference ID must be 4-64 valid characters (letters, digits, -._:/@).")
        elif not has_proof:
            raise ValueError("Please upload your payment screenshot (photo).")

        is_topup = payment_type == "topup" or get_topup_pack(plan_id) is not None
        if is_topup:
            pack = get_topup_pack(plan_id)
            if not pack:
                raise ValueError("Selected search top-up pack is not available.")
            amount = int(pack.get("price", 0))
            total_searches = int(pack.get("total_searches", 0))
            if amount <= 0 or total_searches <= 0:
                raise ValueError("Selected search top-up pack has invalid pricing configuration.")
            payment = await self._repos.create_payment_request(
                user_id=user_id,
                plan_id=str(pack["pack_id"]),
                duration_days=0,
                amount=amount,
                currency=str(pack.get("currency", "INR")),
                reference_id=clean_ref,
                proof_file_id=proof_file_id,
                payment_type="topup",
                topup_searches=total_searches,
            )
            await self._repos.log_activity(
                "payment_submitted",
                f"Top-up payment {payment['payment_id']} submitted for {pack['pack_id']} by user {user_id}.",
                actor_id=user_id,
                metadata={
                    "payment_id": payment["payment_id"],
                    "amount": payment["amount"],
                    "payment_type": "topup",
                    "topup_searches": total_searches,
                },
            )
            return payment

        plan = await self._repos.get_plan(plan_id)
        if not plan or not plan.get("active"):
            raise ValueError("Selected subscription plan is not available.")
        amount = int(plan.get("price", 0))
        duration_days = int(plan.get("duration_days", 0))
        if amount <= 0 or duration_days <= 0:
            raise ValueError("Selected subscription plan has invalid pricing configuration.")

        payment = await self._repos.create_payment_request(
            user_id=user_id,
            plan_id=plan_id,
            duration_days=duration_days,
            amount=amount,
            currency=str(plan.get("currency", "INR")),
            reference_id=clean_ref,
            proof_file_id=proof_file_id,
            payment_type="premium",
            topup_searches=0,
        )
        await self._repos.log_activity(
            "payment_submitted",
            f"Payment {payment['payment_id']} submitted for {plan_id} by user {user_id}.",
            actor_id=user_id,
            metadata={"payment_id": payment["payment_id"], "amount": payment["amount"]},
        )
        return payment

    async def approve_payment(
        self,
        *,
        payment_id: str,
        admin_id: int,
        note: str = "",
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Atomically approve a pending payment and activate the user's premium plan."""
        if not await self._repos.is_admin(admin_id):
            raise PermissionError("Admin authorization required to approve payments.")

        existing = await self._repos.get_payment(payment_id)
        if not existing:
            raise ValueError("Payment request not found.")
        if not can_transition(str(existing.get("status", "")), PaymentStatus.APPROVED):
            raise ValueError(f"Payment {payment_id} is already {existing.get('status')}.")

        updated = await self._repos.update_payment_status(
            payment_id=payment_id,
            new_status=PaymentStatus.APPROVED.value,
            reviewed_by=admin_id,
            review_note=note,
        )
        if not updated:
            raise ValueError("Payment was already processed concurrently.")

        pack = get_topup_pack(str(updated["plan_id"]))
        if str(updated.get("payment_type") or "") == "topup" or pack is not None:
            total_searches = int(pack["total_searches"]) if pack else int(updated.get("topup_searches", 0))
            if total_searches <= 0:
                raise ValueError("Invalid top-up search amount.")
            new_balance = await self._repos.add_extra_searches(int(updated["user_id"]), total_searches)
            await self._repos.log_activity(
                "topup_approved",
                f"Admin {admin_id} approved top-up {payment_id} (+{total_searches} searches) for user {updated['user_id']}.",
                actor_id=admin_id,
                metadata={
                    "payment_id": payment_id,
                    "added_searches": total_searches,
                    "extra_searches": new_balance,
                },
            )
            return updated, {
                "payment_type": "topup",
                "added_searches": total_searches,
                "extra_searches": new_balance,
            }

        plan = await self._repos.get_plan(str(updated["plan_id"]))
        daily_limit = resolve_plan_daily_limit(plan, plan_id=str(updated["plan_id"]))

        premium = await self._repos.grant_premium(
            user_id=int(updated["user_id"]),
            duration_days=int(updated["duration_days"]),
            plan_id=str(updated["plan_id"]),
            daily_search_limit=daily_limit,
            granted_by=admin_id,
        )
        await self._repos.log_activity(
            "payment_approved",
            f"Admin {admin_id} approved {payment_id} for user {updated['user_id']}.",
            actor_id=admin_id,
            metadata={"payment_id": payment_id, "duration_days": updated["duration_days"]},
        )
        return updated, premium

    async def reject_payment(
        self,
        *,
        payment_id: str,
        admin_id: int,
        note: str = "",
    ) -> dict[str, Any]:
        """Reject a pending payment request with audit trail."""
        if not await self._repos.is_admin(admin_id):
            raise PermissionError("Admin authorization required to reject payments.")

        existing = await self._repos.get_payment(payment_id)
        if not existing:
            raise ValueError("Payment request not found.")
        if not can_transition(str(existing.get("status", "")), PaymentStatus.REJECTED):
            raise ValueError(f"Payment {payment_id} is already {existing.get('status')}.")

        updated = await self._repos.update_payment_status(
            payment_id=payment_id,
            new_status=PaymentStatus.REJECTED.value,
            reviewed_by=admin_id,
            review_note=note or "Verification declined by admin.",
        )
        if not updated:
            raise ValueError("Payment was already processed concurrently.")

        await self._repos.log_activity(
            "payment_rejected",
            f"Admin {admin_id} rejected {payment_id} for user {updated['user_id']}.",
            actor_id=admin_id,
            metadata={"payment_id": payment_id},
        )
        return updated

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
