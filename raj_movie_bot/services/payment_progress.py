# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Advanced gateway-style 10-block animated payment progress tracker."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Sequence

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions

from keyboards.styles import STYLE_BLUE, STYLE_GREEN
from utils.security import escape_html

logger = logging.getLogger(__name__)

_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)

PROGRESS_BAR_WIDTH = 10

HEADER_PROCESSING = "⚡ 𝗣𝗔𝗬𝗠𝗘𝗡𝗧 𝗩𝗘𝗥𝗜𝗙𝗜𝗖𝗔𝗧𝗜𝗢𝗡"
HEADER_FINAL_HOLD = "⏳ 𝗙𝗜𝗡𝗔𝗟 𝗔𝗣𝗣𝗥𝗢𝗩𝗔𝗟"
HEADER_APPROVED = "✅ 𝗣𝗔𝗬𝗠𝗘𝗡𝗧 𝗔𝗣𝗣𝗥𝗢𝗩𝗘𝗗"
HEADER_REJECTED = "❌ 𝗣𝗔𝗬𝗠𝗘𝗡𝗧 𝗥𝗘𝗝𝗘𝗖𝗧𝗘𝗗"

INITIAL_PERCENT = 0
INITIAL_STAGE_TEXT = "Initializing request..."

# Exact gateway schedule: (delay_seconds_before_edit, percent, stage_label)
PROGRESS_SCHEDULE: tuple[tuple[float, int, str], ...] = (
    (10.0, 10, "Screenshot received"),
    (30.0, 20, "Scanning payment proof"),
    (60.0, 30, "Checking receiver details"),
    (180.0, 40, "Matching transaction"),
    (300.0, 50, "Cross-checking reference"),
    (300.0, 60, "Syncing payment ledger"),
    (600.0, 70, "Security audit check"),
    (600.0, 80, "Queueing admin desk"),
    (600.0, 90, "Almost ready for approval"),
    (600.0, 99, "Admin final verification pending..."),
)

_STAGE_LOOKUP: list[tuple[int, str]] = [
    (INITIAL_PERCENT, INITIAL_STAGE_TEXT),
    *[(pct, label) for _, pct, label in PROGRESS_SCHEDULE],
    (100, "Payment verified and plan activated!"),
]

# In-memory registry of active progress animation tasks keyed by payment_id
_PROGRESS_TASKS: dict[str, asyncio.Task[None]] = {}


def format_block_progress_bar(percent: int, width: int = PROGRESS_BAR_WIDTH) -> str:
    """Render an exact 10-block Unicode progress bar clamped cleanly to [0, 100].

    0% -> empty (0 blocks), 10%-90% -> pct // 10 blocks, 99% -> width - 1 blocks
    (never appears full before 100%), and 100% -> full width blocks.
    """
    safe_width = max(4, int(width or PROGRESS_BAR_WIDTH))
    pct = max(0, min(100, int(percent)))
    if pct == 0:
        filled = 0
    elif pct == 100:
        filled = safe_width
    else:
        raw = int((pct / 100.0) * safe_width)
        filled = max(1, min(safe_width - 1, raw))
    return ("▓" * filled) + ("░" * (safe_width - filled))


def get_progress_stage_text(percent: int) -> str:
    """Return the exact status stage label for a given progress percentage."""
    pct = max(0, min(100, int(percent)))
    label = INITIAL_STAGE_TEXT
    for threshold, text in _STAGE_LOOKUP:
        if pct >= threshold:
            label = text
        else:
            break
    return label


def format_payment_progress_text(
    *,
    payment_id: str,
    percent: int = 0,
    status: str = "pending",
    stage_text: str = "",
    plan_label: str = "",
    amount_text: str = "",
    extra_note: str = "",
) -> str:
    """Format the advanced gateway-style HTML progress tracker message."""
    safe_pid = escape_html(str(payment_id or ""))
    safe_plan = escape_html(str(plan_label or "").strip())
    safe_amount = escape_html(str(amount_text or "").strip())
    safe_note = str(extra_note or "").strip()
    norm_status = str(status or "pending").strip().lower()

    if norm_status == "approved":
        bar = format_block_progress_bar(100)
        lines = [
            f"╔══ <b>{HEADER_APPROVED}</b> ══╗",
            "━━━━━━━━━━━━━━━━━━━━",
            f"<code>{bar}  100%</code>",
            "",
            f"▸ <b>Payment ID:</b> <code>{safe_pid}</code>",
        ]
        if safe_plan:
            lines.append(f"▸ <b>Plan:</b> {safe_plan}")
        if safe_amount:
            lines.append(f"▸ <b>Amount:</b> {safe_amount}")
        lines.append("▸ <b>Status:</b> <b>Approved — Plan Live ✅</b>")
        if safe_note:
            lines.extend(["", safe_note])
        return "\n".join(lines)

    if norm_status == "rejected":
        lines = [
            f"╔══ <b>{HEADER_REJECTED}</b> ══╗",
            "━━━━━━━━━━━━━━━━━━━━",
            f"▸ <b>Payment ID:</b> <code>{safe_pid}</code>",
        ]
        if safe_plan:
            lines.append(f"▸ <b>Plan:</b> {safe_plan}")
        if safe_amount:
            lines.append(f"▸ <b>Amount:</b> {safe_amount}")
        lines.append("▸ <b>Status:</b> <b>Rejected ❌</b>")
        lines.append("")
        if safe_note:
            lines.append(safe_note)
        else:
            lines.append(
                "Your payment request could not be verified. "
                "Please contact support with your transaction proof if needed."
            )
        return "\n".join(lines)

    pct = max(0, min(99, int(percent)))
    bar = format_block_progress_bar(pct)
    header = HEADER_FINAL_HOLD if pct >= 99 else HEADER_PROCESSING
    stage = escape_html(stage_text or get_progress_stage_text(pct))
    lines = [
        f"╔══ <b>{header}</b> ══╗",
        "━━━━━━━━━━━━━━━━━━━━",
        f"<code>{bar}  {pct}%</code>",
        "",
        f"▸ <b>Payment ID:</b> <code>{safe_pid}</code>",
    ]
    if safe_plan:
        lines.append(f"▸ <b>Plan:</b> {safe_plan}")
    if safe_amount:
        lines.append(f"▸ <b>Amount:</b> {safe_amount}")
    lines.append(f"▸ <b>Stage:</b> <i>{stage}</i>")
    if safe_note:
        lines.extend(["", safe_note])
    return "\n".join(lines)


def has_active_progress(payment_id: str) -> bool:
    """Return True if a background animation task is currently active for payment_id."""
    task = _PROGRESS_TASKS.get(str(payment_id))
    return task is not None and not task.done()


def cancel_payment_progress(payment_id: str) -> bool:
    """Cancel and remove any running background progress task for payment_id."""
    pid = str(payment_id or "")
    task = _PROGRESS_TASKS.pop(pid, None)
    if task is None:
        return False
    if not task.done():
        task.cancel()
        return True
    return False


def _is_permanent_edit_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    permanent_markers = (
        "message to edit not found",
        "message can't be edited",
        "chat not found",
        "bot was blocked",
        "user is deactivated",
        "message_id_invalid",
    )
    return any(marker in msg for marker in permanent_markers)


async def _safe_edit_progress_message(
    bot: Bot,
    chat_id: int,
    message_id: int,
    text: str,
    *,
    retry_on_flood: bool = True,
) -> bool:
    """Edit the user's progress message safely.

    Returns False if the message is gone/uneditable (stop loop), True otherwise.
    """
    if not chat_id or not message_id or bot is None:
        return False
    try:
        await bot.edit_message_text(
            chat_id=int(chat_id),
            message_id=int(message_id),
            text=text,
            link_preview_options=_NO_PREVIEW,
        )
        return True
    except TelegramRetryAfter as exc:
        if not retry_on_flood:
            logger.warning("Payment progress edit hit FloodWait (%ss); skipping step.", exc.retry_after)
            return True
        wait_s = max(1.0, min(float(getattr(exc, "retry_after", 5) or 5), 60.0))
        logger.warning("Payment progress edit hit FloodWait; sleeping %.1fs and retrying once.", wait_s)
        await asyncio.sleep(wait_s)
        try:
            await bot.edit_message_text(
                chat_id=int(chat_id),
                message_id=int(message_id),
                text=text,
                link_preview_options=_NO_PREVIEW,
            )
            return True
        except TelegramBadRequest as inner_exc:
            if "message is not modified" in str(inner_exc).lower():
                return True
            if _is_permanent_edit_error(inner_exc):
                return False
            logger.warning("Payment progress retry edit failed: %s", inner_exc)
            return True
        except (TelegramForbiddenError, TelegramAPIError) as inner_exc:
            logger.warning("Payment progress retry edit stopped: %s", inner_exc)
            return False
    except TelegramBadRequest as exc:
        msg = str(exc).lower()
        if "message is not modified" in msg:
            return True
        if _is_permanent_edit_error(exc):
            logger.info("Payment progress message %s/%s no longer editable (%s); stopping.", chat_id, message_id, exc)
            return False
        logger.warning("Payment progress edit bad request: %s", exc)
        return True
    except TelegramForbiddenError as exc:
        logger.info("Payment progress chat %s forbidden (%s); stopping.", chat_id, exc)
        return False
    except TelegramAPIError as exc:
        logger.warning("Payment progress edit API error: %s", exc)
        return True
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning("Unexpected error editing payment progress message: %s", exc)
        return False


async def _run_payment_progress(
    bot: Bot,
    *,
    payment_id: str,
    chat_id: int,
    message_id: int,
    plan_label: str = "",
    amount_text: str = "",
    schedule: Sequence[tuple[float, int, str]] = PROGRESS_SCHEDULE,
    delay_scale: float = 1.0,
    repos: Any | None = None,
) -> None:
    """Walk the exact 10-block schedule and hold at 99% until admin action."""
    try:
        scale = max(0.0, float(delay_scale))
        for delay_seconds, pct, stage_label in schedule:
            wait_s = max(0.0, float(delay_seconds)) * scale
            if wait_s > 0:
                await asyncio.sleep(wait_s)
            if repos is not None and hasattr(repos, "get_payment"):
                try:
                    current = await repos.get_payment(payment_id)
                    if current and str(current.get("status", "pending")).lower() != "pending":
                        return
                except Exception as exc:
                    logger.debug("Progress status poll skipped for %s: %s", payment_id, exc)
            text = format_payment_progress_text(
                payment_id=payment_id,
                percent=pct,
                status="pending",
                stage_text=stage_label,
                plan_label=plan_label,
                amount_text=amount_text,
            )
            keep_going = await _safe_edit_progress_message(bot, chat_id, message_id, text)
            if not keep_going:
                return
    except asyncio.CancelledError:
        return
    except Exception:
        logger.exception("Payment progress background task crashed for payment_id=%s", payment_id)
    finally:
        current_task = asyncio.current_task()
        if _PROGRESS_TASKS.get(payment_id) is current_task:
            _PROGRESS_TASKS.pop(payment_id, None)


def start_payment_progress_animation(
    bot: Bot,
    *,
    payment_id: str,
    chat_id: int,
    message_id: int,
    plan_label: str = "",
    amount_text: str = "",
    schedule: Sequence[tuple[float, int, str]] | None = None,
    delay_scale: float = 1.0,
    repos: Any | None = None,
) -> asyncio.Task[None] | None:
    """Launch (or replace) the background 10-block progress animation task."""
    pid = str(payment_id or "")
    if not pid or not chat_id or not message_id or bot is None:
        return None
    cancel_payment_progress(pid)
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        logger.warning("No running event loop to start progress animation for %s", pid)
        return None
    active_schedule = tuple(schedule) if schedule is not None else PROGRESS_SCHEDULE
    task = loop.create_task(
        _run_payment_progress(
            bot,
            payment_id=pid,
            chat_id=int(chat_id),
            message_id=int(message_id),
            plan_label=plan_label,
            amount_text=amount_text,
            schedule=active_schedule,
            delay_scale=delay_scale,
            repos=repos,
        )
    )
    _PROGRESS_TASKS[pid] = task
    return task


def resolve_approval_tier(duration_days: int) -> str:
    """Classify an approved premium subscription by duration in days."""
    days = int(duration_days or 0)
    if days >= 32:
        return "ROYAL_ELITE"
    if days >= 28:
        return "DIAMOND_VIP"
    return "SILVER_PREMIUM"


def payment_approved_keyboard() -> InlineKeyboardMarkup:
    """Inline buttons attached below every payment approval notification."""
    try:
        search_btn = InlineKeyboardButton(text="🔍 Search Now", callback_data="menu:search", style=STYLE_BLUE)
    except TypeError:
        search_btn = InlineKeyboardButton(text="🔍 Search Now", callback_data="menu:search")
    try:
        profile_btn = InlineKeyboardButton(text="👤 My Profile", callback_data="menu:account", style=STYLE_GREEN)
    except TypeError:
        profile_btn = InlineKeyboardButton(text="👤 My Profile", callback_data="menu:account")
    return InlineKeyboardMarkup(inline_keyboard=[[search_btn, profile_btn]])


def format_tiered_approval_notification(
    *,
    duration_days: int,
    plan_label: str,
    expiry_date: str,
    daily_limit: int | None = None,
) -> tuple[str, str]:
    """Build the HTML-safe tiered approval notification matching plan duration."""
    tier = resolve_approval_tier(duration_days)
    safe_label = escape_html(str(plan_label or f"{int(duration_days or 0)} Days").strip())
    safe_expiry = escape_html(str(expiry_date or "").strip())
    if daily_limit is not None and int(daily_limit) > 0:
        resolved_limit = int(daily_limit)
    else:
        from payments.plans import resolve_plan_daily_limit

        resolved_limit = resolve_plan_daily_limit(None, duration_days=duration_days)

    if tier == "ROYAL_ELITE":
        return tier, (
            "╔══════════════════════╗\n"
            "   👑 𝗥𝗢𝗬𝗔𝗟 𝗘𝗟𝗜𝗧𝗘 𝗨𝗡𝗟𝗢𝗖𝗞𝗘𝗗\n"
            "╚══════════════════════╝\n"
            f"▸ Tier     : 👑 ROYAL ELITE ({safe_label})\n"
            f"▸ Expires  : {safe_expiry}\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"👑 Daily Limit  : {resolved_limit} Searches\n"
            "👑 File Safety  : 220 Min (3+ hrs)\n"
            "👑 Streaming    : 4GB+ Priority Stream\n"
            "👑 Delivery     : Top Priority Speed\n"
            "👑 Top-Up Ready : Eligible\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "🎉 Congrats! You unlocked the highest VIP tier!"
        )
    if tier == "DIAMOND_VIP":
        return tier, (
            "╔══════════════════════╗\n"
            "   💎 𝗗𝗜𝗔𝗠𝗢𝗡𝗗 𝗩𝗜𝗣 𝗨𝗡𝗟𝗢𝗖𝗞𝗘𝗗\n"
            "╚══════════════════════╝\n"
            f"▸ Tier     : 💎 DIAMOND VIP ({safe_label})\n"
            f"▸ Expires  : {safe_expiry}\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"🔥 Daily Limit  : {resolved_limit} Searches\n"
            "🔥 File Safety  : 220 Min (3+ hrs)\n"
            "🔥 Streaming    : 4GB+ Fast Stream\n"
            "🔥 Priority     : Fastest Delivery\n"
            "🔥 Top-Up Ready : Eligible\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "🎉 Welcome to the VIP club!"
        )
    return tier, (
        "╔══════════════════════╗\n"
        "   🥇 𝗦𝗜𝗟𝗩𝗘𝗥 𝗣𝗥𝗘𝗠𝗜𝗨𝗠 𝗢𝗡\n"
        "╚══════════════════════╝\n"
        f"▸ Tier     : ⭐ STAR PASS ({safe_label})\n"
        f"▸ Expires  : {safe_expiry}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"✅ Daily Limit  : {resolved_limit} Searches\n"
        "✅ File Safety  : 220 Min (3+ hrs)\n"
        "✅ Streaming    : Watch Online ON\n"
        "✅ Top-Up Ready : Eligible\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🎉 Enjoy uninterrupted movies!"
    )


def format_topup_approval_notification(
    *,
    credits: int,
    new_balance: int,
) -> str:
    """Build the HTML-safe Search Top-Up approval notification."""
    safe_credits = int(credits or 0)
    safe_balance = int(new_balance or 0)
    return (
        "╔══════════════════════╗\n"
        "   ⚡ 𝗧𝗢𝗣-𝗨𝗣 𝗦𝗨𝗖𝗖𝗘𝗦𝗦𝗙𝗨𝗟\n"
        "╚══════════════════════╝\n"
        f"▸ Credited : +{safe_credits} Searches\n"
        f"▸ Balance  : {safe_balance} Total Extra\n"
        "▸ Validity : Never Resets at Midnight\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "✅ Ready to use after daily quota &amp; for Watch Online!"
    )


async def finalize_payment_progress_message(
    bot: Bot,
    *,
    payment_id: str,
    chat_id: int,
    message_id: int,
    approved: bool,
    plan_label: str = "",
    amount_text: str = "",
    extra_note: str = "",
    reply_markup: Any | None = None,
) -> bool:
    """Cancel active progress task and edit the tracker message to Approved (100%) or Rejected."""
    cancel_payment_progress(payment_id)
    if not chat_id or not message_id or bot is None:
        return False
    text = format_payment_progress_text(
        payment_id=payment_id,
        percent=100 if approved else 0,
        status="approved" if approved else "rejected",
        plan_label=plan_label,
        amount_text=amount_text,
        extra_note=extra_note,
    )
    edit_kwargs: dict[str, Any] = {
        "chat_id": int(chat_id),
        "message_id": int(message_id),
        "text": text,
        "link_preview_options": _NO_PREVIEW,
    }
    if reply_markup is not None:
        edit_kwargs["reply_markup"] = reply_markup
    try:
        await bot.edit_message_text(**edit_kwargs)
        return True
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc).lower():
            return True
        logger.info("Could not finalize payment progress message for %s (%s)", payment_id, exc)
        return False
    except (TelegramForbiddenError, TelegramAPIError) as exc:
        logger.info("Could not finalize payment progress message for %s (%s)", payment_id, exc)
        return False
    except Exception as exc:
        logger.warning("Unexpected error finalizing payment progress for %s: %s", payment_id, exc)
        return False

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
