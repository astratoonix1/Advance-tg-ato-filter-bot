# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Admin manual payment review queue with strict server-side verification."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery

from database.repositories import DatabaseRepositories
from keyboards.admin_kb import admin_payment_review_keyboard
from payments.workflow import PaymentWorkflow
from utils.pagination import parse_callback_data
from utils.security import escape_html
from utils.time_utils import format_datetime

router = Router(name="admin_payments")


@router.callback_query(F.data == "adm:payments")
async def cb_pending_payments(callback: CallbackQuery, repos: DatabaseRepositories) -> None:
    pending = await repos.list_payments(status="pending", limit=10)
    await callback.answer()
    if not pending:
        if callback.message:
            await callback.message.answer("No pending payment verification requests.")
        return
    for pay in pending:
        text = (
            f"💳 <b>{escape_html(pay['payment_id'])}</b>\n"
            f"• User: <code>{pay['user_id']}</code>\n"
            f"• Plan: <b>{escape_html(pay['plan_id'])}</b> ({pay['duration_days']}d)\n"
            f"• Amount: <b>{escape_html(pay['currency'])} {pay['amount']}</b>\n"
            f"• Reference: <code>{escape_html(pay.get('reference_id', ''))}</code>\n"
            f"• Status: <b>PENDING</b>"
        )
        if callback.message:
            await callback.message.answer(
                text,
                reply_markup=admin_payment_review_keyboard(pay["payment_id"]),
            )


@router.callback_query(F.data.startswith("payadm:"))
async def cb_review_payment(
    callback: CallbackQuery,
    bot: Bot,
    payment_workflow: PaymentWorkflow,
) -> None:
    parts = parse_callback_data(callback.data, "payadm")
    if not parts or len(parts) < 2:
        await callback.answer()
        return
    decision, payment_id = parts[0], parts[1]
    admin_id = callback.from_user.id

    try:
        if decision == "ok":
            updated, premium = await payment_workflow.approve_payment(
                payment_id=payment_id,
                admin_id=admin_id,
            )
            expiry = format_datetime(premium.get("expires_at"))
            await callback.answer("Payment approved.")
            if callback.message:
                await callback.message.edit_text(
                    f"✅ Approved <code>{payment_id}</code> for user <code>{updated['user_id']}</code>.\n"
                    f"Premium active until <b>{expiry}</b>."
                )
            try:
                await bot.send_message(
                    int(updated["user_id"]),
                    f"🎉 Your payment <b>{payment_id}</b> has been verified and approved!\n"
                    f"Premium is now active until <b>{expiry}</b>.",
                )
            except TelegramAPIError:
                pass
        else:
            updated = await payment_workflow.reject_payment(
                payment_id=payment_id,
                admin_id=admin_id,
            )
            await callback.answer("Payment rejected.")
            if callback.message:
                await callback.message.edit_text(
                    f"❌ Rejected <code>{payment_id}</code> for user <code>{updated['user_id']}</code>."
                )
            try:
                await bot.send_message(
                    int(updated["user_id"]),
                    f"Your payment request <b>{payment_id}</b> could not be verified. "
                    "Please contact support with your transaction proof if needed.",
                )
            except TelegramAPIError:
                pass
    except (ValueError, PermissionError) as exc:
        await callback.answer(str(exc)[:180], show_alert=True)
