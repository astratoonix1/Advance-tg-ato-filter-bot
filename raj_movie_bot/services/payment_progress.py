# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Stylish 3-stage animated payment progress tracker for manual verification."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import LinkPreviewOptions

from utils.security import escape_html

logger = logging.getLogger(__name__)

_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)

PROGRESS_BAR_WIDTH = 20
STAGE_1_STEPS: tuple[int, ...] = (12, 25, 38, 50)
STAGE_1_STEP_DELAY_SECONDS: float = 1.0
STAGE_2_MILESTONES: tuple[int, ...] = (58, 66, 75, 83, 91, 99)
STAGE_2_TOTAL_SECONDS: float = 3600.0  # 1 hour spread across milestone edits
STAGE_2_INITIAL_PAUSE_SECONDS: float = 5.0

_STAGE_LABELS: list[tuple[int, str]] = [
    (1, "Payment screenshot received — initializing verification..."),
    (12, "Uploading proof to verification queue..."),
    (25, "Checking payment details..."),
    (38, "Queuing for manual review..."),
    (50, "Proof verified in queue — awaiting admin check..."),
    (58, "Processing verification request..."),
    (66, "Review in progress..."),
    (75, "Cross-checking transaction details..."),
    (83, "Preparing final confirmation..."),
    (91, "Almost done — waiting on final sign-off..."),
    (99, "Admin final verification pending..."),
    (100, "Payment verified and approved!"),
]

# In-memory registry of active progress animation tasks keyed by payment_id
_PROGRESS_TASKS: dict[str, asyncio.Task[None]] = {}


def format_block_progress_bar(percent: int, width: int = PROGRESS_BAR_WIDTH) -> str:
    """Render a stylish Unicode block progress bar clamped cleanly to [0, 100].

    Guarantees that 1% shows at least 1 block and 99% never appears full (width - 1),
    while 0% is empty and 100% is completely filled.
    """
    safe_width = max(4, int(width or PROGRESS_BAR_WIDTH))
    pct = max(0, min(100, int(percent)))
    if pct == 0:
        filled = 0
    elif pct == 100:
        filled = safe_width
    else:
        raw = int(round((pct / 100.0) * safe_width))
        filled = max(1, min(safe_width - 1, raw))
    return ("▓" * filled) + ("░" * (safe_width - filled))


def get_progress_stage_text(percent: int) -> str:
    """Return the clean status stage label for a given progress percentage."""
    pct = max(0, min(100, int(percent)))
    label = _STAGE_LABELS[0][1]
    for threshold, text in _STAGE_LABELS:
        if pct >= threshold:
            label = text
        else:
            break
    return label


def format_payment_progress_text(
    *,
    payment_id: str,
    percent: int = 1,
    status: str = "pending",
    stage_text: str = "",
    plan_label: str = "",
    amount_text: str = "",
    extra_note: str = "",
) -> str:
    """Format the stylish /start-matching HTML progress tracker message."""
    safe_pid = escape_html(str(payment_id or ""))
    safe_plan = escape_html(str(plan_label or "").strip())
    safe_amount = escape_html(str(amount_text or "").strip())
    safe_note = str(extra_note or "").strip()
    norm_status = str(status or "pending").strip().lower()

    if norm_status == "approved":
        bar = format_block_progress_bar(100)
        lines = [
            "<b>✅ Payment Approved — Plan Activated!</b>",
            "━━━━━━━━━━━━━━━━━━",
            f"<code>{bar}</code> <b>100%</b>",
            "",
            f"• <b>Payment ID:</b> <code>{safe_pid}</code>",
        ]
        if safe_plan:
            lines.append(f"• <b>Plan:</b> {safe_plan}")
        if safe_amount:
            lines.append(f"• <b>Amount:</b> {safe_amount}")
        lines.append("• <b>Status:</b> <b>Approved ✅</b>")
        if safe_note:
            lines.extend(["", safe_note])
        return "\n".join(lines)

    if norm_status == "rejected":
        lines = [
            "<b>❌ Payment Rejected</b>",
            "━━━━━━━━━━━━━━━━━━",
            f"• <b>Payment ID:</b> <code>{safe_pid}</code>",
        ]
        if safe_plan:
            lines.append(f"• <b>Plan:</b> {safe_plan}")
        if safe_amount:
            lines.append(f"• <b>Amount:</b> {safe_amount}")
        lines.append("• <b>Status:</b> <b>Rejected ❌</b>")
        lines.append("")
        if safe_note:
            lines.append(safe_note)
        else:
            lines.append(
                "Your payment request could not be verified. "
                "Please contact support with your transaction proof if needed."
            )
        return "\n".join(lines)

    pct = max(1, min(99, int(percent)))
    bar = format_block_progress_bar(pct)
    stage = escape_html(stage_text or get_progress_stage_text(pct))
    lines = [
        "<b>⚡ Your payment is currently processing...</b>",
        "━━━━━━━━━━━━━━━━━━",
        f"<code>{bar}</code> <b>{pct}%</b>",
        "",
        f"• <b>Payment ID:</b> <code>{safe_pid}</code>",
    ]
    if safe_plan:
        lines.append(f"• <b>Plan:</b> {safe_plan}")
    if safe_amount:
        lines.append(f"• <b>Amount:</b> {safe_amount}")
    lines.append(f"• <b>Status:</b> <i>{stage}</i>")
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
    stage1_delay: float = STAGE_1_STEP_DELAY_SECONDS,
    stage2_total_seconds: float = STAGE_2_TOTAL_SECONDS,
    stage2_initial_pause: float = STAGE_2_INITIAL_PAUSE_SECONDS,
    repos: Any | None = None,
) -> None:
    """Execute Stage 1 (12→50% fast) and Stage 2 (58→99% over 1 hour)."""
    try:
        # Stage 1: immediate smooth animation to 50%
        for pct in STAGE_1_STEPS:
            if stage1_delay > 0:
                await asyncio.sleep(stage1_delay)
            text = format_payment_progress_text(
                payment_id=payment_id,
                percent=pct,
                status="pending",
                plan_label=plan_label,
                amount_text=amount_text,
            )
            keep_going = await _safe_edit_progress_message(bot, chat_id, message_id, text)
            if not keep_going:
                return

        # Brief pause at 50% before slow 1-hour milestone progression
        if stage2_initial_pause > 0:
            await asyncio.sleep(stage2_initial_pause)

        # Stage 2: slow auto-progress 50% -> 99% over ~1 hour
        step_count = len(STAGE_2_MILESTONES)
        step_delay = (max(0.0, float(stage2_total_seconds)) / step_count) if step_count else 0.0
        for pct in STAGE_2_MILESTONES:
            if step_delay > 0:
                await asyncio.sleep(step_delay)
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
    stage1_delay: float = STAGE_1_STEP_DELAY_SECONDS,
    stage2_total_seconds: float = STAGE_2_TOTAL_SECONDS,
    stage2_initial_pause: float = STAGE_2_INITIAL_PAUSE_SECONDS,
    repos: Any | None = None,
) -> asyncio.Task[None] | None:
    """Launch (or replace) the background 3-stage progress animation task."""
    pid = str(payment_id or "")
    if not pid or not chat_id or not message_id or bot is None:
        return None
    cancel_payment_progress(pid)
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        logger.warning("No running event loop to start progress animation for %s", pid)
        return None
    task = loop.create_task(
        _run_payment_progress(
            bot,
            payment_id=pid,
            chat_id=int(chat_id),
            message_id=int(message_id),
            plan_label=plan_label,
            amount_text=amount_text,
            stage1_delay=stage1_delay,
            stage2_total_seconds=stage2_total_seconds,
            stage2_initial_pause=stage2_initial_pause,
            repos=repos,
        )
    )
    _PROGRESS_TASKS[pid] = task
    return task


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
    try:
        await bot.edit_message_text(
            chat_id=int(chat_id),
            message_id=int(message_id),
            text=text,
            link_preview_options=_NO_PREVIEW,
        )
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
