# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""User Premium plan viewing and manual payment verification request flow."""

from __future__ import annotations

from typing import Callable

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from config import Settings
from database.repositories import DatabaseRepositories
from keyboards.admin_kb import admin_payment_review_keyboard
from keyboards.user_kb import plans_keyboard
from payments.plans import format_plan_line
from payments.workflow import PaymentWorkflow
from utils.pagination import parse_callback_data
from utils.security import escape_html
from utils.telegram_ui import safe_edit_or_send

router = Router(name="user_payments")
Translator = Callable[..., str]


class PaymentForm(StatesGroup):
    waiting_reference = State()


async def _render_plans(repos: DatabaseRepositories, t: Translator) -> tuple[str, object]:
    plans = await repos.list_plans(active_only=True)
    pay_cfg = await repos.get_setting("payment_config", {}) or {}
    lines = ["<b>💎 Premium Subscription Plans</b>\n"]
    for plan in plans:
        lines.append(format_plan_line(plan))
    lines.append("")
    lines.append(f"<i>{escape_html(t('payment_pending_note'))}</i>")
    if pay_cfg.get("upi_id"):
        lines.append(f"\nAuthorized UPI: <code>{escape_html(pay_cfg['upi_id'])}</code>")
    kb = plans_keyboard(plans, t)
    return "\n".join(lines), kb


@router.message(Command("plans"))
@router.message(Command("myplan"))
async def cmd_myplan(message: Message, repos: DatabaseRepositories, t: Translator) -> None:
    text, kb = await _render_plans(repos, t)
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data == "menu:premium")
async def cb_premium_menu(callback: CallbackQuery, repos: DatabaseRepositories, t: Translator) -> None:
    text, kb = await _render_plans(repos, t)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("plan:"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cb_select_plan(
    callback: CallbackQuery,
    state: FSMContext,
    repos: DatabaseRepositories,
) -> None:
    parts = parse_callback_data(callback.data, "plan")
    if not parts:
        await callback.answer()
        return
    plan = await repos.get_plan(parts[0])
    if not plan or not plan.get("active"):
        await callback.answer("Plan is unavailable.", show_alert=True)
        return

    pay_cfg = await repos.get_setting("payment_config", {}) or {}
    instructions = escape_html(pay_cfg.get("instructions") or "Send your transaction reference ID for manual review.")
    await state.set_state(PaymentForm.waiting_reference)
    await state.update_data(plan_id=plan["plan_id"])

    text = (
        f"<b>Selected Plan: {escape_html(plan['name'])}</b>\n"
        f"Duration: <b>{int(plan['duration_days'])} days</b>\n"
        f"Amount: <b>{escape_html(plan.get('currency', 'INR'))} {int(plan['price'])}</b>\n\n"
        f"{instructions}\n\n"
        "Reply with your <b>Transaction Reference ID</b> (or send a receipt photo with the reference ID in caption).\n"
        "Send /cancel to abort."
    )
    if callback.message:
        await callback.message.answer(text)
    await callback.answer()


@router.message(PaymentForm.waiting_reference, Command("cancel"))
async def cmd_cancel_payment(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Payment request cancelled.")


@router.message(PaymentForm.waiting_reference)
async def handle_payment_reference(
    message: Message,
    state: FSMContext,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    payment_workflow: PaymentWorkflow,
    t: Translator,
) -> None:
    data = await state.get_data()
    plan_id = str(data.get("plan_id", ""))
    ref_text = (message.caption or message.text or "").strip()
    proof_id = message.photo[-1].file_id if message.photo else ""

    try:
        payment = await payment_workflow.submit_request(
            user_id=message.from_user.id,
            plan_id=plan_id,
            reference_id=ref_text,
            proof_file_id=proof_id,
        )
    except ValueError as exc:
        await message.answer(f"Invalid input: {escape_html(exc)}\nPlease try again or send /cancel.")
        return

    await state.clear()
    await message.answer(t("payment_submitted", payment_id=payment["payment_id"]))

    # Notify configured admins for manual review (never auto-approve)
    admin_alert = (
        f"💳 <b>New Payment Verification Request</b>\n\n"
        f"• Request ID: <code>{payment['payment_id']}</code>\n"
        f"• User ID: <code>{message.from_user.id}</code>\n"
        f"• Plan: <b>{escape_html(plan_id)}</b> ({payment['duration_days']} days)\n"
        f"• Amount: <b>{escape_html(payment['currency'])} {payment['amount']}</b>\n"
        f"• Reference: <code>{escape_html(payment['reference_id'])}</code>\n"
        f"• Status: <b>PENDING MANUAL REVIEW</b>"
    )
    kb = admin_payment_review_keyboard(payment["payment_id"])
    for admin_id in settings.all_admin_ids:
        try:
            if proof_id:
                await bot.send_photo(admin_id, photo=proof_id, caption=admin_alert, reply_markup=kb)
            else:
                await bot.send_message(admin_id, admin_alert, reply_markup=kb)
        except TelegramAPIError:
            pass

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
