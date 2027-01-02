# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Low-credit box reminders (2 left / 1 left) and persistent Lucky Bonus Offer helpers."""

from __future__ import annotations

import asyncio
import logging
import math
from typing import Any

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions

from keyboards.styles import STYLE_BLUE, STYLE_GREEN
from services.auto_delete import LOW_CREDIT_AUTO_DELETE_SECONDS, schedule_object_delete
from utils.group_redirect import build_private_redirect_url, resolve_bot_username
from utils.time_utils import ensure_utc, utc_now

logger = logging.getLogger(__name__)
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
LOW_CREDIT_DELAY_SECONDS: float = 5.0
_bg_low_credit_tasks: set[asyncio.Task[Any]] = set()

LOW_CREDIT_2_TEXT = (
    "┌─ Low Credit Alert ──────┐\n"
    "⚠️ Only 2 searches left!\n"
    "Top up now to stay uninterrupted.\n"
    "└─────────────────────────┘"
)

LOW_CREDIT_1_TEXT = (
    "┌─ Final Credit Alert ────┐\n"
    "⏳ Last 1 search remaining!\n"
    "Grab your Lucky Bonus Offer below.\n"
    "└─────────────────────────┘"
)


LOW_CREDIT_0_TEXT = (
    "┌─ Credits Finished ──────┐\n"
    "⛔ You have 0 free credits left!\n"
    "Upgrade or grab Free Credits below to continue.\n"
    "└─────────────────────────┘"
)


def compute_total_remaining(tier_info: dict[str, Any] | None) -> int | None:
    """Return total remaining search+stream credits (daily + bonus + top-up), or None for unlimited admins."""
    if not isinstance(tier_info, dict):
        return None
    if str(tier_info.get("tier") or "") == "admin" or bool(tier_info.get("is_exempt")):
        return None
    daily_left = max(0, int(tier_info.get("remaining") or 0))
    bonus_left = max(0, int(tier_info.get("bonus_credits") or 0))
    top_up_raw = tier_info.get("top_up_credits")
    if top_up_raw is not None:
        top_up_left = max(0, int(top_up_raw or 0))
    else:
        top_up_left = max(0, int(tier_info.get("extra_searches") or 0))
    return daily_left + bonus_left + top_up_left


def get_remaining_offer_minutes(offer: dict[str, Any] | None) -> int:
    """Compute remaining validity minutes from expires_at (minimum 1 when active)."""
    if not isinstance(offer, dict):
        return 0
    expires_at = offer.get("expires_at")
    if expires_at is None:
        return max(1, int(offer.get("expiry_minutes") or 60))
    secs = (ensure_utc(expires_at) - utc_now()).total_seconds()
    if secs <= 0:
        return 0
    return max(1, int(math.ceil(secs / 60.0)))


def format_lucky_offer_card(offer: dict[str, Any]) -> str:
    """Render the sleek Lucky Bonus Offer card with bonus roll, discount, example & expiry."""
    lucky_bonus = max(0, int(offer.get("lucky_bonus") or 0))
    discount_pct = max(0, int(offer.get("discount_percent") or 0))
    valid_min = get_remaining_offer_minutes(offer) or max(1, int(offer.get("expiry_minutes") or 60))
    return (
        "╔══════════════════════╗\n"
        "   🎲 𝗟𝗨𝗖𝗞𝗬 𝗢𝗙𝗙𝗘𝗥 𝗨𝗡𝗟𝗢𝗖𝗞𝗘𝗗\n"
        "╚══════════════════════╝\n"
        f"▸ Lucky Roll   : +{lucky_bonus} FREE Searches\n"
        f"▸ Discount     : {discount_pct}% OFF\n"
        f"▸ Example      : Buy 10 → Get {11 + lucky_bonus} Total!\n"
        f"▸ Valid For    : {valid_min} min\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "📲 Tap below to claim before it expires."
    )


def apply_lucky_offer_to_pack(
    pack: dict[str, Any],
    offer: dict[str, Any] | None,
) -> dict[str, Any]:
    """Compute discounted price & total searches (including lucky_bonus) for a top-up pack.

    - Lowest tier ``topup_5`` (5 Searches) is strictly excluded from Lucky Offers (always ₹5, 5 total).
    - ``topup_10`` (10 Searches) keeps original display price ₹12 and never drops below ₹10 payable.
    - Packs 20+ keep standard percentage discount + Lucky Free bonus searches.
    """
    base_price = max(0, int(pack.get("price") or 0))
    display_orig_price = max(base_price, int(pack.get("original_price") or base_price))
    base_searches = max(0, int(pack.get("base_searches") or 0))
    pack_bonus = max(0, int(pack.get("bonus_searches") or 0))
    base_total = max(0, int(pack.get("total_searches") or (base_searches + pack_bonus)))
    pack_id = str(pack.get("pack_id") or "").strip().lower()
    eligible = bool(pack.get("lucky_offer_eligible", pack_id != "topup_5" and base_searches > 5))

    if (
        not eligible
        or not isinstance(offer, dict)
        or offer.get("claimed")
        or get_remaining_offer_minutes(offer) <= 0
    ):
        return {
            "applied": False,
            "original_price": display_orig_price,
            "final_price": base_price,
            "discount_percent": 0,
            "lucky_bonus": 0,
            "base_total": base_total,
            "total_searches": base_total,
        }

    discount_pct = max(0, min(90, int(offer.get("discount_percent") or 0)))
    lucky_bonus = max(0, int(offer.get("lucky_bonus") or 0))
    discounted = max(1, int(round(base_price * (100 - discount_pct) / 100))) if base_price > 0 else 0
    min_final = max(0, int(pack.get("min_final_price") or (10 if pack_id == "topup_10" else 0)))
    final_price = max(min_final, discounted) if base_price > 0 else 0
    return {
        "applied": True,
        "original_price": display_orig_price,
        "final_price": final_price,
        "discount_percent": discount_pct,
        "lucky_bonus": lucky_bonus,
        "base_total": base_total,
        "total_searches": base_total + lucky_bonus,
    }


def lucky_offer_keyboard(
    *,
    is_group: bool = False,
    bot_username: str = "",
) -> InlineKeyboardMarkup:
    """Build inline CTA keyboard for the Lucky Offer Card / low-credit alert."""
    label = "🎲 Buy with Lucky Offer"
    if is_group:
        url = build_private_redirect_url(bot_username, "wallet")
        if url:
            try:
                btn = InlineKeyboardButton(text=label, url=url, style=STYLE_GREEN)
            except TypeError:
                btn = InlineKeyboardButton(text=label, url=url)
            return InlineKeyboardMarkup(inline_keyboard=[[btn]])
    try:
        btn = InlineKeyboardButton(text=label, callback_data="menu:topup", style=STYLE_GREEN)
    except TypeError:
        btn = InlineKeyboardButton(text=label, callback_data="menu:topup")
    try:
        voice_btn = InlineKeyboardButton(text="🎧 Voice Guide", callback_data="voice:bonus", style=STYLE_BLUE)
    except TypeError:
        voice_btn = InlineKeyboardButton(text="🎧 Voice Guide", callback_data="voice:bonus")
    return InlineKeyboardMarkup(inline_keyboard=[[btn], [voice_btn]])


def _make_credits_cta_btn(label: str, *, callback_data: str, topic: str, is_group: bool, bot_username: str, style: str) -> InlineKeyboardButton:
    if is_group:
        url = build_private_redirect_url(bot_username, topic)
        if url:
            try:
                return InlineKeyboardButton(text=label, url=url, style=style)
            except TypeError:
                return InlineKeyboardButton(text=label, url=url)
    try:
        return InlineKeyboardButton(text=label, callback_data=callback_data, style=style)
    except TypeError:
        return InlineKeyboardButton(text=label, callback_data=callback_data)


PREMIUM_UPSELL_LINE = (
    "\n\n💎 Upgrade to <b>Premium</b> for <b>220 min file save</b>, "
    "<b>Watch Online streaming</b>, &amp; higher daily limit!"
)
TOPUP_UPSELL_LINE = (
    "\n\n⚡ Add <b>Top-Up Credits</b> — never resets at midnight, "
    "works after daily quota &amp; for Watch Online!"
)


def _premium_upsell_cta_keyboard(*, is_group: bool = False, bot_username: str = "") -> InlineKeyboardMarkup:
    prem_btn = _make_credits_cta_btn(
        "💎 Upgrade to Premium",
        callback_data="menu:premium",
        topic="premium",
        is_group=is_group,
        bot_username=bot_username,
        style=STYLE_GREEN,
    )
    free_btn = _make_credits_cta_btn(
        "🎁 Free Credits",
        callback_data="menu:free_credits",
        topic="credits",
        is_group=is_group,
        bot_username=bot_username,
        style=STYLE_BLUE,
    )
    return InlineKeyboardMarkup(inline_keyboard=[[prem_btn, free_btn]])


def _topup_cta_keyboard(*, is_group: bool = False, bot_username: str = "") -> InlineKeyboardMarkup:
    topup_btn = _make_credits_cta_btn(
        "⚡ Top-Up Searches",
        callback_data="menu:topup",
        topic="wallet",
        is_group=is_group,
        bot_username=bot_username,
        style=STYLE_GREEN,
    )
    free_btn = _make_credits_cta_btn(
        "🎁 Free Credits",
        callback_data="menu:free_credits",
        topic="credits",
        is_group=is_group,
        bot_username=bot_username,
        style=STYLE_BLUE,
    )
    return InlineKeyboardMarkup(inline_keyboard=[[topup_btn, free_btn]])


async def get_or_roll_lucky_offer(repos: Any, settings: Any, user_id: int) -> dict[str, Any] | None:
    """Fetch existing unexpired Lucky Offer from MongoDB or roll & persist a new one."""
    fn = getattr(repos, "get_or_create_lucky_offer", None)
    if not callable(fn):
        return None
    try:
        return await fn(
            int(user_id),
            bonus_min=int(getattr(settings, "lucky_offer_bonus_min", 1) or 1),
            bonus_max=int(getattr(settings, "lucky_offer_bonus_max", 10) or 10),
            discount_choices=tuple(getattr(settings, "lucky_offer_discounts", (10, 15, 20)) or (10, 15, 20)),
            expiry_minutes=int(getattr(settings, "lucky_offer_expiry_minutes", 60) or 60),
        )
    except Exception as exc:
        logger.debug("Lucky Offer lookup/roll failed for user_id=%s (%s).", user_id, type(exc).__name__)
        return None


async def get_existing_lucky_offer(repos: Any, user_id: int) -> dict[str, Any] | None:
    """Return active unexpired Lucky Offer without rolling a new one."""
    fn = getattr(repos, "get_active_lucky_offer", None)
    if not callable(fn):
        return None
    try:
        return await fn(int(user_id))
    except Exception as exc:
        logger.debug("Active Lucky Offer lookup failed for user_id=%s (%s).", user_id, type(exc).__name__)
        return None


def _is_active_premium_tier(tier_info: dict[str, Any] | None) -> bool:
    if not isinstance(tier_info, dict):
        return False
    if "is_premium_active" in tier_info:
        return bool(tier_info.get("is_premium_active"))
    return bool(tier_info.get("is_premium")) or str(tier_info.get("tier") or "") == "premium"


async def maybe_send_low_credit_reminder(
    bot: Any,
    *,
    chat_id: int,
    user_id: int,
    tier_info: dict[str, Any] | None,
    repos: Any,
    settings: Any,
    is_group: bool = False,
    auto_delete_seconds: float = float(LOW_CREDIT_AUTO_DELETE_SECONDS),
) -> Any:
    """Send smart 2-left, 1-left, or 0-left reminder: Premium for Free/Expired, Top-Up for Active Premium."""
    if bot is None or not chat_id or not user_id:
        return None
    total_left = compute_total_remaining(tier_info)
    if total_left is None or total_left > 2 or total_left < 0:
        return None

    bot_uname = await resolve_bot_username(bot) if is_group else ""
    is_prem_active = _is_active_premium_tier(tier_info)
    base_text = LOW_CREDIT_2_TEXT if total_left == 2 else (LOW_CREDIT_1_TEXT if total_left == 1 else LOW_CREDIT_0_TEXT)

    if not is_prem_active:
        text = f"{base_text}{PREMIUM_UPSELL_LINE}"
        kb = _premium_upsell_cta_keyboard(is_group=is_group, bot_username=bot_uname)
    elif total_left == 2:
        text = f"{base_text}{TOPUP_UPSELL_LINE}"
        kb = _topup_cta_keyboard(is_group=is_group, bot_username=bot_uname)
    else:
        offer = await get_or_roll_lucky_offer(repos, settings, user_id)
        if offer:
            text = f"{base_text}{TOPUP_UPSELL_LINE}\n\n{format_lucky_offer_card(offer)}"
            kb = lucky_offer_keyboard(is_group=is_group, bot_username=bot_uname)
        else:
            text = f"{base_text}{TOPUP_UPSELL_LINE}"
            kb = _topup_cta_keyboard(is_group=is_group, bot_username=bot_uname)

    try:
        sent = await bot.send_message(
            chat_id=chat_id,
            text=text,
            reply_markup=kb,
            link_preview_options=_NO_PREVIEW,
        )
    except Exception as exc:
        logger.warning(
            "[LOW_CREDIT] Reminder failed for user_id=%s chat_id=%s remaining=%s (%s).",
            user_id,
            chat_id,
            total_left,
            type(exc).__name__,
        )
        return None

    logger.info(
        "[LOW_CREDIT] Reminder sent user_id=%s chat_id=%s remaining=%s is_group=%s.",
        user_id,
        chat_id,
        total_left,
        bool(is_group),
    )
    if sent is not None and auto_delete_seconds > 0:
        schedule_object_delete(sent, delay_seconds=auto_delete_seconds, bot=bot)
    return sent


def schedule_low_credit_reminder(
    bot: Any,
    *,
    chat_id: int,
    user_id: int,
    tier_info: dict[str, Any] | None,
    repos: Any,
    settings: Any,
    is_group: bool = False,
    delay_seconds: float = LOW_CREDIT_DELAY_SECONDS,
    auto_delete_seconds: float = float(LOW_CREDIT_AUTO_DELETE_SECONDS),
) -> asyncio.Task[Any] | None:
    """Schedule a non-blocking low-credit reminder sent after ``delay_seconds`` (default 5s).

    Ensures the user receives their movie file and Important Warning first without blocking,
    then delivers the reminder below with a 5-minute (300s) auto-delete timer.
    """
    if bot is None or not chat_id or not user_id:
        return None
    total_left = compute_total_remaining(tier_info)
    if total_left is None or total_left > 2 or total_left < 0:
        return None
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return None

    async def _send_delayed() -> None:
        try:
            if delay_seconds > 0:
                await asyncio.sleep(float(delay_seconds))
            await maybe_send_low_credit_reminder(
                bot,
                chat_id=chat_id,
                user_id=user_id,
                tier_info=tier_info,
                repos=repos,
                settings=settings,
                is_group=is_group,
                auto_delete_seconds=auto_delete_seconds,
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning(
                "[LOW_CREDIT] Delayed reminder task failed for user_id=%s (%s).",
                user_id,
                type(exc).__name__,
            )

    task = loop.create_task(_send_delayed())
    _bg_low_credit_tasks.add(task)
    task.add_done_callback(_bg_low_credit_tasks.discard)
    return task


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
