# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""User INR (₹) Premium plans, env-based Payment QR card, and manual review submission."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Callable

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, FSInputFile, LinkPreviewOptions, Message

from config import Settings
from database.repositories import DatabaseRepositories
from keyboards.admin_kb import admin_payment_review_keyboard
from keyboards.user_kb import payment_qr_keyboard, plans_keyboard, topup_keyboard, topup_qr_keyboard
from payments.plans import (
    TOPUP_PACKS,
    format_amount,
    format_plan_line,
    format_topup_line,
    get_topup_pack,
    plan_per_day_text,
    resolve_plan_benefits,
    resolve_plan_daily_limit,
)
from payments.workflow import PaymentWorkflow
from utils.log_channel import LogChannelService
from utils.pagination import parse_callback_data
from utils.security import escape_html
from utils.telegram_ui import safe_edit_or_send
from utils.ui import render_screen

logger = logging.getLogger(__name__)
router = Router(name="user_payments")
Translator = Callable[..., str]
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
_BOT_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_UPI_ID = "rajdev9101@oksbi"
_DEFAULT_QR_PATH = "assets/upi_qr.png"
_PREMIUM_VOICE_PATH = _BOT_ROOT / "assets" / "raj.mp3"
_TOPUP_VOICE_PATH = _BOT_ROOT / "assets" / "dev.mp3"
_VOICE_FILE_ID_CACHE: dict[str, str] = {}
_VOICE_COOLDOWN_SECONDS = 600
_VOICE_LAST_SENT_AT: dict[tuple[int, str], float] = {}


def _is_voice_on_cooldown(
    user_id: int,
    audio_name: str,
    cooldown_seconds: int = _VOICE_COOLDOWN_SECONDS,
) -> bool:
    """Return True if user_id received audio_name within cooldown_seconds."""
    uid = int(user_id or 0)
    if uid <= 0 or not audio_name or cooldown_seconds <= 0:
        return False
    last_ts = _VOICE_LAST_SENT_AT.get((uid, audio_name))
    if last_ts is None:
        return False
    return (time.monotonic() - last_ts) < float(cooldown_seconds)


async def _send_promo_audio(
    target: CallbackQuery | Message,
    *,
    path: Path,
    title: str,
    performer: str,
    caption: str,
    user_id: int = 0,
    cooldown_seconds: int = _VOICE_COOLDOWN_SECONDS,
) -> None:
    """Send a bundled MP3 voice guide with per-(user_id, audio_name) cooldown and file_id caching."""
    msg = target if isinstance(target, Message) else getattr(target, "message", target)
    if msg is None or not hasattr(msg, "answer_audio"):
        return
    if not path.is_file() or path.stat().st_size <= 0:
        logger.warning("Promo audio missing at %s; skipping voice send.", path)
        return

    from_user = getattr(target, "from_user", None)
    uid = int(user_id or getattr(from_user, "id", 0) or 0)
    audio_name = path.name
    if _is_voice_on_cooldown(uid, audio_name, cooldown_seconds):
        logger.debug("Skipping promo audio %s for user=%s (cooldown active).", audio_name, uid)
        return

    cache_key = str(path.resolve())
    cached_id = _VOICE_FILE_ID_CACHE.get(cache_key)
    audio_source: str | FSInputFile = cached_id if cached_id else FSInputFile(cache_key)
    try:
        sent = await msg.answer_audio(
            audio=audio_source,
            title=title,
            performer=performer,
            caption=caption,
        )
        sent_audio = getattr(sent, "audio", None)
        sent_file_id = getattr(sent_audio, "file_id", None)
        if not cached_id and isinstance(sent_file_id, str) and sent_file_id:
            _VOICE_FILE_ID_CACHE[cache_key] = sent_file_id
        if uid > 0 and cooldown_seconds > 0:
            _VOICE_LAST_SENT_AT[(uid, audio_name)] = time.monotonic()
    except (TelegramAPIError, OSError) as exc:
        if cached_id:
            _VOICE_FILE_ID_CACHE.pop(cache_key, None)
        logger.warning("Failed to send promo audio %s (%s: %s)", audio_name, type(exc).__name__, exc)


class PaymentForm(StatesGroup):
    waiting_reference = State()


def _resolve_qr_source(raw_qr: str) -> tuple[str, object]:
    """Classify PAYMENT_QR_URL as ('url', str), ('file', FSInputFile), ('file_id', str), or ('none', None)."""
    cleaned = (raw_qr or "").strip()
    if not cleaned:
        return "none", None
    if cleaned.startswith(("http://", "https://")):
        return "url", cleaned

    candidate = Path(cleaned)
    if not candidate.is_absolute():
        root_candidate = (_BOT_ROOT / cleaned).resolve()
        if root_candidate.is_file() and root_candidate.stat().st_size > 0:
            return "file", FSInputFile(str(root_candidate))
    if candidate.is_file() and candidate.stat().st_size > 0:
        return "file", FSInputFile(str(candidate.resolve()))

    if cleaned.endswith((".jpg", ".jpeg", ".png", ".webp")):
        return "missing_local", str(candidate)
    return "file_id", cleaned


def _build_payment_caption(
    plan: dict,
    *,
    upi_id: str,
    payment_note: str,
    instructions: str,
) -> str:
    """Build clean HTML caption for the INR QR code / payment instruction card."""
    name = escape_html(plan.get("name", "Premium Plan"))
    days = int(plan.get("duration_days", 30))
    price = int(plan.get("price", 0))
    currency = str(plan.get("currency", "INR"))
    limit = resolve_plan_daily_limit(plan)
    benefits = resolve_plan_benefits(plan)
    amount_text = escape_html(format_amount(price, currency))
    per_day = escape_html(plan_per_day_text(price, days, currency))

    lines = [
        f"💎 <b>{name}</b>",
        f"• Duration: <b>{days} Days</b>",
        f"• Exact Amount: <b>{amount_text}</b> ({per_day})",
        "",
        "<b>Benefits Included:</b>",
        f"• {limit} Searches/Day",
        f"• 📺 Stream Online: Up to {limit}/day (uses your daily quota — 1 stream = 1 quota)",
        *[f"• {escape_html(benefit)}" for benefit in benefits],
    ]
    if upi_id:
        lines.append(f"\n📲 <b>UPI ID (tap to copy):</b> <code>{escape_html(upi_id)}</code>")
    if payment_note:
        lines.append(f"📝 <i>{escape_html(payment_note)}</i>")

    lines.append(f"\n{escape_html(instructions)}")
    lines.append(
        "\nAfter paying, tap <b>✅ I've Paid — Submit Proof</b> or reply directly with your "
        "<b>UTR / Transaction Reference ID</b> (screenshot optional).\n"
        "Send /cancel to abort."
    )
    return "\n".join(lines)


def _build_topup_caption(
    pack: dict,
    *,
    upi_id: str,
    payment_note: str,
    instructions: str,
) -> str:
    """Build clean HTML caption for the Search Top-Up INR QR code card."""
    base = int(pack.get("base_searches", 0))
    bonus = int(pack.get("bonus_searches", 0))
    total = int(pack.get("total_searches", base + bonus))
    amount_text = escape_html(format_amount(int(pack.get("price", 0)), str(pack.get("currency", "INR"))))
    bonus_line = f" (+{bonus} Free bonus)" if bonus > 0 else ""

    lines = [
        f"⚡ <b>Search Top-Up — {escape_html(pack.get('label', ''))}</b>",
        f"• Searches Credited: <b>{total} searches</b>{escape_html(bonus_line)}",
        "• Stream Online: <b>Included</b> (uses 1 extra balance per stream)",
        f"• Exact Amount: <b>{amount_text}</b>",
        "• Validity: <b>Never expires</b> (used after your daily quota resets)",
    ]
    if upi_id:
        lines.append(f"\n📲 <b>UPI ID (tap to copy):</b> <code>{escape_html(upi_id)}</code>")
    if payment_note:
        lines.append(f"📝 <i>{escape_html(payment_note)}</i>")

    lines.append(f"\n{escape_html(instructions)}")
    lines.append(
        "\nAfter paying, tap <b>✅ I've Paid — Submit Proof</b> or reply directly with your "
        "<b>UTR / Transaction Reference ID</b> (screenshot optional).\n"
        "Send /cancel to abort."
    )
    return "\n".join(lines)


async def _send_payment_qr_card(
    target_event: CallbackQuery | Message,
    *,
    caption: str,
    reply_markup: object,
    payment_qr_url: str,
) -> None:
    """Render payment QR photo in-place if configured; otherwise fall back silently to text."""
    kind, source = _resolve_qr_source(payment_qr_url)
    if kind in ("url", "file", "file_id") and source is not None:
        try:
            await render_screen(
                target_event,
                text=caption[:1020],
                reply_markup=reply_markup,
                photo=source,
                preserve_media=True,
            )
            return
        except Exception as exc:
            logger.warning(
                "PAYMENT_QR_URL photo failed (%s: %s) for %r; falling back to text payment card.",
                type(exc).__name__,
                exc,
                payment_qr_url,
            )
    elif kind == "missing_local":
        logger.warning(
            "PAYMENT_QR_URL local file missing at %s; falling back to text payment card.",
            source,
        )

    await render_screen(
        target_event,
        text=caption,
        reply_markup=reply_markup,
        photo=None,
        preserve_media=True,
    )


async def _render_plans(
    repos: DatabaseRepositories,
    settings: Settings,
    t: Translator,
) -> tuple[str, object]:
    plans = await repos.list_plans(active_only=True)
    pay_cfg = await repos.get_setting("payment_config", {}) or {}
    upi_display = str(settings.upi_id or pay_cfg.get("upi_id") or _DEFAULT_UPI_ID).strip()

    lines = [
        "<b>💎 Premium Subscription Plans (INR ₹)</b>\n",
        "Upgrade for higher daily quota, fast direct delivery, priority movie requests, and <b>Stream Online</b>.\n",
        "<i>📺 Note: Stream Online is for paid members only (not available for Free users) and counts toward your plan's daily quota (1 stream = 1 quota).</i>\n",
        f"<i>⏳ Delivered files stay in chat for <b>{int(getattr(settings, 'premium_auto_delete_minutes', 220) or 220)} min</b> (Free: {int(getattr(settings, 'auto_delete_minutes', 10) or 10)} min).</i>\n",
    ]
    for plan in plans:
        lines.append(format_plan_line(plan))
    lines.append("")
    lines.append(f"<i>{escape_html(t('payment_pending_note'))}</i>")
    if upi_display:
        lines.append(f"\n📲 UPI ID: <code>{escape_html(upi_display)}</code>")
    kb = plans_keyboard(plans, t)
    return "\n".join(lines), kb


@router.message(Command("plans"))
@router.message(Command("myplan"))
async def cmd_myplan(
    message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    text, kb = await _render_plans(repos, settings, t)
    await message.answer(text, reply_markup=kb, link_preview_options=_NO_PREVIEW)
    await _send_promo_audio(
        message,
        path=_PREMIUM_VOICE_PATH,
        title="Premium Plans & Stream Online Guide",
        performer="Raj Dev",
        caption="🎧 <b>Premium Plans Voice Guide</b> — suniye kaise milega Stream Online aur Daily Quota!",
        cooldown_seconds=int(getattr(settings, "voice_guide_cooldown_seconds", _VOICE_COOLDOWN_SECONDS)),
    )


@router.callback_query(F.data == "menu:premium")
async def cb_premium_menu(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    text, kb = await _render_plans(repos, settings, t)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()
    await _send_promo_audio(
        callback,
        path=_PREMIUM_VOICE_PATH,
        title="Premium Plans & Stream Online Guide",
        performer="Raj Dev",
        caption="🎧 <b>Premium Plans Voice Guide</b> — suniye kaise milega Stream Online aur Daily Quota!",
        cooldown_seconds=int(getattr(settings, "voice_guide_cooldown_seconds", _VOICE_COOLDOWN_SECONDS)),
    )


@router.callback_query(F.data == "menu:topup")
async def cb_topup_menu(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    balance = await repos.get_extra_searches(callback.from_user.id)
    pay_cfg = await repos.get_setting("payment_config", {}) or {}
    upi_display = str(settings.upi_id or pay_cfg.get("upi_id") or _DEFAULT_UPI_ID).strip()

    lines = [
        "<b>⚡ Search Top-Up Wallet</b>\n",
        f"• Extra Top-Up Balance: <b>{balance}</b> searches\n",
        "Extra searches never reset at midnight IST, are used after your daily quota ends, and also unlock <b>Stream Online</b> (1 stream = 1 balance).\n",
    ]
    for pack in TOPUP_PACKS:
        lines.append(format_topup_line(pack))
    lines.append("")
    lines.append(f"<i>{escape_html(t('payment_pending_note'))}</i>")
    if upi_display:
        lines.append(f"\n📲 UPI ID: <code>{escape_html(upi_display)}</code>")
    await render_screen(
        callback,
        text="\n".join(lines),
        reply_markup=topup_keyboard(TOPUP_PACKS),
        photo=None,
        preserve_media=True,
    )
    await callback.answer()
    await _send_promo_audio(
        callback,
        path=_TOPUP_VOICE_PATH,
        title="Search Top-Up Wallet Guide",
        performer="Raj Dev",
        caption="🎧 <b>Top-Up Wallet Voice Guide</b> — extra searches kabhi expire nahi hote, Stream Online ke sath!",
        cooldown_seconds=int(getattr(settings, "voice_guide_cooldown_seconds", _VOICE_COOLDOWN_SECONDS)),
    )


@router.callback_query(F.data.startswith("topup:"))
async def cb_select_topup(
    callback: CallbackQuery,
    state: FSMContext,
    settings: Settings,
    repos: DatabaseRepositories,
) -> None:
    parts = parse_callback_data(callback.data, "topup")
    if not parts:
        await callback.answer()
        return
    pack = get_topup_pack(parts[0])
    if not pack:
        await callback.answer("Top-up pack is unavailable.", show_alert=True)
        return

    pay_cfg = await repos.get_setting("payment_config", {}) or {}
    upi_id = str(settings.upi_id or pay_cfg.get("upi_id") or _DEFAULT_UPI_ID).strip()
    payment_note = str(settings.payment_note or "").strip()
    instructions = str(
        pay_cfg.get("instructions")
        or settings.payment_instructions
        or "Scan the QR code and pay the exact amount, then submit your UTR/screenshot for manual verification."
    ).strip()

    await state.set_state(PaymentForm.waiting_reference)
    await state.update_data(plan_id=pack["pack_id"], payment_type="topup")

    caption = _build_topup_caption(
        pack,
        upi_id=upi_id,
        payment_note=payment_note,
        instructions=instructions,
    )
    kb = topup_qr_keyboard(str(pack["pack_id"]))
    await _send_payment_qr_card(
        callback,
        caption=caption,
        reply_markup=kb,
        payment_qr_url=settings.payment_qr_url or _DEFAULT_QR_PATH,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("topupproof:"))
async def cb_submit_topup_proof(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    parts = parse_callback_data(callback.data, "topupproof")
    if not parts:
        await callback.answer()
        return
    pack = get_topup_pack(parts[0])
    if not pack:
        await callback.answer("Top-up pack not found. Please select a pack again.", show_alert=True)
        return

    await state.set_state(PaymentForm.waiting_reference)
    await state.update_data(plan_id=pack["pack_id"], payment_type="topup")
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            f"📤 <b>Submit Payment Proof — {escape_html(pack['label'])}</b>\n\n"
            f"Exact Amount: <b>{escape_html(format_amount(pack['price'], pack.get('currency', 'INR')))}</b>\n"
            f"Searches Credited: <b>{int(pack['total_searches'])} searches</b>\n"
            "Send your <b>12-digit UTR / Transaction Reference ID</b> or upload a payment screenshot with the UTR in caption.\n"
            "Send /cancel to abort.",
            link_preview_options=_NO_PREVIEW,
        )


@router.callback_query(F.data.startswith("plan:"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cb_select_plan(
    callback: CallbackQuery,
    state: FSMContext,
    settings: Settings,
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
    upi_id = str(settings.upi_id or pay_cfg.get("upi_id") or _DEFAULT_UPI_ID).strip()
    payment_note = str(settings.payment_note or "").strip()
    instructions = str(
        pay_cfg.get("instructions")
        or settings.payment_instructions
        or "Scan the QR code and pay the exact amount, then submit your UTR/screenshot for manual verification."
    ).strip()

    await state.set_state(PaymentForm.waiting_reference)
    await state.update_data(plan_id=plan["plan_id"], payment_type="premium")

    caption = _build_payment_caption(
        plan,
        upi_id=upi_id,
        payment_note=payment_note,
        instructions=instructions,
    )
    kb = payment_qr_keyboard(str(plan["plan_id"]))
    await _send_payment_qr_card(
        callback,
        caption=caption,
        reply_markup=kb,
        payment_qr_url=settings.payment_qr_url or _DEFAULT_QR_PATH,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("payproof:"))
async def cb_submit_payment_proof(
    callback: CallbackQuery,
    state: FSMContext,
    repos: DatabaseRepositories,
) -> None:
    parts = parse_callback_data(callback.data, "payproof")
    if not parts:
        await callback.answer()
        return
    plan = await repos.get_plan(parts[0])
    if not plan:
        await callback.answer("Plan not found. Please select a plan again.", show_alert=True)
        return

    await state.set_state(PaymentForm.waiting_reference)
    await state.update_data(plan_id=plan["plan_id"], payment_type="premium")
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            f"📤 <b>Submit Payment Proof — {escape_html(plan['name'])}</b>\n\n"
            f"Exact Amount: <b>{escape_html(format_amount(plan['price'], plan.get('currency', 'INR')))}</b>\n"
            "Send your <b>12-digit UTR / Transaction Reference ID</b> or upload a payment screenshot with the UTR in caption.\n"
            "Send /cancel to abort.",
            link_preview_options=_NO_PREVIEW,
        )


@router.message(PaymentForm.waiting_reference, Command("cancel"))
async def cmd_cancel_payment(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Payment request cancelled.", link_preview_options=_NO_PREVIEW)


@router.message(PaymentForm.waiting_reference)
async def handle_payment_reference(
    message: Message,
    state: FSMContext,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    payment_workflow: PaymentWorkflow,
    log_channel: LogChannelService,
    t: Translator,
) -> None:
    data = await state.get_data()
    plan_id = str(data.get("plan_id", ""))
    payment_type = str(data.get("payment_type", "premium"))
    ref_text = (message.caption or message.text or "").strip()
    proof_id = message.photo[-1].file_id if message.photo else ""

    try:
        payment = await payment_workflow.submit_request(
            user_id=message.from_user.id,
            plan_id=plan_id,
            reference_id=ref_text,
            proof_file_id=proof_id,
            payment_type=payment_type,
        )
    except ValueError as exc:
        await message.answer(
            f"Invalid input: {escape_html(exc)}\nPlease try again or send /cancel.",
            link_preview_options=_NO_PREVIEW,
        )
        return

    await state.clear()
    await message.answer(
        t("payment_submitted", payment_id=payment["payment_id"]),
        link_preview_options=_NO_PREVIEW,
    )

    amount_text = escape_html(format_amount(payment["amount"], payment.get("currency", "INR")))
    if payment.get("payment_type") == "topup":
        detail_line = (
            f"• Type: <b>Search Top-Up</b> (+{int(payment.get('topup_searches', 0))} searches)\n"
        )
    else:
        detail_line = f"• Plan: <b>{escape_html(plan_id)}</b> ({payment['duration_days']} days)\n"
    admin_alert = (
        f"💳 <b>New Payment Verification Request</b>\n\n"
        f"• Request ID: <code>{payment['payment_id']}</code>\n"
        f"• User ID: <code>{message.from_user.id}</code>\n"
        f"{detail_line}"
        f"• Amount: <b>{amount_text}</b>\n"
        f"• Reference: <code>{escape_html(payment['reference_id'])}</code>\n"
        f"• Status: <b>PENDING MANUAL REVIEW</b>"
    )
    kb = admin_payment_review_keyboard(payment["payment_id"])
    for admin_id in settings.all_admin_ids:
        try:
            if proof_id:
                await bot.send_photo(admin_id, photo=proof_id, caption=admin_alert, reply_markup=kb)
            else:
                await bot.send_message(
                    admin_id,
                    admin_alert,
                    reply_markup=kb,
                    link_preview_options=_NO_PREVIEW,
                )
        except TelegramAPIError:
            pass

    if log_channel.enabled:
        await log_channel.log_event(
            bot,
            "💳 Payment Proof Submitted",
            payment_id=payment["payment_id"],
            user_id=message.from_user.id,
            plan=plan_id,
            amount=format_amount(payment["amount"], payment.get("currency", "INR")),
            reference=payment["reference_id"],
        )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
