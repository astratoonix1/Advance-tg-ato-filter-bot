# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin manual payment review queue with strict server-side verification."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery

from database.repositories import DatabaseRepositories
from keyboards.admin_kb import admin_back_keyboard, admin_payment_review_keyboard
from payments.plans import format_amount
from payments.workflow import PaymentWorkflow
from services.payment_progress import finalize_payment_progress_message
from utils.pagination import parse_callback_data
from utils.security import escape_html
from utils.telegram_ui import safe_edit_caption_or_text, safe_edit_or_send
from utils.time_utils import format_datetime

router = Router(name="admin_payments")


@router.callback_query(F.data == "admin:payments")
async def cb_pending_payments(callback: CallbackQuery, repos: DatabaseRepositories) -> None:
    pending = await repos.list_payments(status="pending", limit=10)
    await callback.answer()
    if not pending:
        await safe_edit_or_send(
            callback,
            "No pending payment verification requests.",
            reply_markup=admin_back_keyboard(),
        )
        return
    for pay in pending:
        if pay.get("payment_type") == "topup":
            plan_line = f"▸ Type: <b>Search Top-Up</b> (+{int(pay.get('topup_searches', 0))} searches)\n"
        else:
            plan_line = f"▸ Plan: <b>{escape_html(pay['plan_id'])}</b> ({pay['duration_days']}d)\n"
        ref_val = str(pay.get("reference_id") or pay.get("utr") or "").strip()
        ref_display = escape_html(ref_val) if ref_val else "Not provided"
        text = (
            f"<b>💳 𝗣𝗘𝗡𝗗𝗜𝗡𝗚 𝗣𝗔𝗬𝗠𝗘𝗡𝗧</b> · <code>{escape_html(pay['payment_id'])}</code>\n━━━━━━━━━━━━━━━━\n"
            f"▸ User: <code>{pay['user_id']}</code>\n"
            f"{plan_line}"
            f"▸ Amount: <b>{escape_html(pay['currency'])} {pay['amount']}</b>\n"
            f"▸ UTR / Reference: <code>{ref_display}</code>\n"
            f"▸ Status: <b>PENDING</b>"
        )
        if callback.message:
            await callback.message.answer(
                text,
                reply_markup=admin_payment_review_keyboard(pay["payment_id"]),
            )


@router.callback_query(F.data.startswith("payadm:"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cb_review_payment(
    callback: CallbackQuery,
    bot: Bot,
    payment_workflow: PaymentWorkflow,
    cache=None,
) -> None:
    parts = parse_callback_data(callback.data, "payadm")
    if not parts or len(parts) < 2:
        await callback.answer()
        return
    decision, payment_id = parts[0], parts[1]
    admin_id = callback.from_user.id

    try:
        if decision == "ok":
            updated, result = await payment_workflow.approve_payment(
                payment_id=payment_id,
                admin_id=admin_id,
            )
            from services.cache import invalidate_user_caches

            await invalidate_user_caches(cache, int(updated["user_id"]))
            await callback.answer("Payment approved.")
            status_chat_id = int(updated.get("status_chat_id") or 0)
            status_msg_id = int(updated.get("status_message_id") or 0)
            amount_text = format_amount(int(updated.get("amount", 0)), str(updated.get("currency", "INR")))

            if result.get("payment_type") == "topup":
                added = int(result.get("added_searches", 0))
                new_balance = int(result.get("extra_searches", 0))
                plan_label = f"Search Top-Up (+{added} searches)"
                extra_note = (
                    f"🎉 Added <b>+{added}</b> searches to your wallet.\n"
                    f"▸ Extra Top-Up Balance: <b>{new_balance}</b> searches\n"
                    "▸ 📺 Stream Online: Unlocked (uses 1 balance per stream)"
                )
                await safe_edit_caption_or_text(
                    callback,
                    f"✅ Approved top-up <code>{payment_id}</code> for user <code>{updated['user_id']}</code>.\n"
                    f"Added <b>+{added}</b> searches (new balance: <b>{new_balance}</b>).",
                    reply_markup=admin_back_keyboard(),
                )
                edited_tracker = await finalize_payment_progress_message(
                    bot,
                    payment_id=payment_id,
                    chat_id=status_chat_id,
                    message_id=status_msg_id,
                    approved=True,
                    plan_label=plan_label,
                    amount_text=amount_text,
                    extra_note=extra_note,
                )
                if not edited_tracker:
                    try:
                        await bot.send_message(
                            int(updated["user_id"]),
                            f"🎉 Your payment <b>{payment_id}</b> has been verified and approved!\n"
                            f"Added <b>+{added}</b> searches to your wallet.\n"
                            f"▸ Extra Top-Up Balance: <b>{new_balance}</b> searches\n"
                            "▸ 📺 Stream Online: Unlocked (uses 1 balance per stream)",
                        )
                    except TelegramAPIError:
                        pass
            else:
                expiry = format_datetime(result.get("expires_at"))
                daily_limit = int(result.get("daily_search_limit", 0) or 0)
                plan_label = f"{updated.get('plan_id', 'Premium')} ({updated.get('duration_days', 0)} days)"
                stream_note = (
                    f"\n▸ 📺 Stream Online: Up to <b>{daily_limit}/day</b> (uses your daily quota)"
                    if daily_limit > 0
                    else "\n▸ 📺 Stream Online: Unlocked (uses your daily quota)"
                )
                extra_note = f"🎉 Premium is now active until <b>{expiry}</b>.{stream_note}"
                await safe_edit_caption_or_text(
                    callback,
                    f"✅ Approved <code>{payment_id}</code> for user <code>{updated['user_id']}</code>.\n"
                    f"Premium active until <b>{expiry}</b>.",
                    reply_markup=admin_back_keyboard(),
                )
                edited_tracker = await finalize_payment_progress_message(
                    bot,
                    payment_id=payment_id,
                    chat_id=status_chat_id,
                    message_id=status_msg_id,
                    approved=True,
                    plan_label=plan_label,
                    amount_text=amount_text,
                    extra_note=extra_note,
                )
                if not edited_tracker:
                    try:
                        await bot.send_message(
                            int(updated["user_id"]),
                            f"🎉 Your payment <b>{payment_id}</b> has been verified and approved!\n"
                            f"Premium is now active until <b>{expiry}</b>.{stream_note}",
                        )
                    except TelegramAPIError:
                        pass
        else:
            updated = await payment_workflow.reject_payment(
                payment_id=payment_id,
                admin_id=admin_id,
            )
            await callback.answer("Payment rejected.")
            status_chat_id = int(updated.get("status_chat_id") or 0)
            status_msg_id = int(updated.get("status_message_id") or 0)
            amount_text = format_amount(int(updated.get("amount", 0)), str(updated.get("currency", "INR")))
            plan_label = (
                f"Search Top-Up (+{int(updated.get('topup_searches', 0))} searches)"
                if updated.get("payment_type") == "topup"
                else f"{updated.get('plan_id', 'Premium')} ({updated.get('duration_days', 0)} days)"
            )
            await safe_edit_caption_or_text(
                callback,
                f"❌ Rejected <code>{payment_id}</code> for user <code>{updated['user_id']}</code>.",
                reply_markup=admin_back_keyboard(),
            )
            edited_tracker = await finalize_payment_progress_message(
                bot,
                payment_id=payment_id,
                chat_id=status_chat_id,
                message_id=status_msg_id,
                approved=False,
                plan_label=plan_label,
                amount_text=amount_text,
            )
            if not edited_tracker:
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

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
