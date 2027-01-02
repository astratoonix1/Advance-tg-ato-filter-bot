# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""User INR (₹) Premium plans, env-based Payment QR card, and manual review submission."""

from __future__ import annotations

import hashlib
import logging
import re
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
from keyboards.styles import cancel_inline_keyboard
from keyboards.user_kb import payment_qr_keyboard, plans_keyboard, topup_keyboard, topup_qr_keyboard
from utils.group_redirect import is_group_event, send_group_private_redirect
from localization.manager import tr
from payments.plans import (
    TOPUP_PACKS,
    format_amount,
    format_plan_line,
    format_plan_showcase_line,
    format_topup_line,
    format_topup_showcase_line,
    get_topup_pack,
    plan_per_day_text,
    resolve_plan_benefits,
    resolve_plan_daily_limit,
)
from payments.workflow import PaymentWorkflow
from services.auto_delete import (
    AUDIO_AUTO_DELETE_SECONDS,
    START_IDLE_RESET_SECONDS,
    reset_if_sliding_active,
    schedule_ephemeral_delete,
    schedule_object_delete,
)
from services.payment_progress import (
    format_payment_progress_text,
    start_payment_progress_animation,
)
from services.premium import PremiumService
from utils.fonts import (
    SHOWCASE_ANIMATION_STYLES,
    cancel_font_animation,
    start_font_cycle,
    swap_text_font_style,
)
from utils.log_channel import LogChannelService
from utils.pagination import parse_callback_data
from utils.security import escape_html, is_valid_payment_reference
from utils.telegram_ui import safe_edit_callback, safe_edit_or_send
from utils.ui import render_screen

logger = logging.getLogger(__name__)
router = Router(name="user_payments")
Translator = Callable[..., str]
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
_BOT_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_UPI_ID = "rajdev9101@oksbi"
_DEFAULT_QR_PATH = "assets/upi_qr.png"
_AUDIO_DIR = _BOT_ROOT / "assets" / "audio"
_PREMIUM_VOICE_PATH = _AUDIO_DIR / "premium_guide.mp3"
_TOPUP_VOICE_PATH = _AUDIO_DIR / "topup_guide.mp3"
_FREE_CREDITS_VOICE_PATH = _AUDIO_DIR / "bonus_redeem_offer.mp3"
_VOICE_UNAVAILABLE_ALERT = "Audio guide abhi available nahi hai."
TOPUP_PREMIUM_LOCK_NOTICE = (
    "🔒 <b>Top-Up Locked — Active Premium Required</b>\n"
    "Top-Up Credits aur Watch Online sirf active Premium Plan ke saath hi kaam karte hain.\n"
    "Aapke maujooda credits wallet mein safe hain — use karne ya naya Top-Up lene ke liye pehle <b>/plans</b> se Premium active ya renew karein."
)
TOPUP_PREMIUM_LOCK_ALERT = (
    "📺 Watch Online aur Top-Up Credits sirf active Premium Plan ke saath hi kaam karte hain. "
    "Pehle /plans se Premium active ya renew karein."
)
TOPUP_PLANS_LOCK_PREFIX = (
    "🔒 <b>Top-Up Locked:</b> Active Premium Plan ke bina Top-Up use nahi ho sakta. "
    "Pehle neeche se apna Premium Plan chunein:\n\n"
)


async def _route_locked_topup_to_plans(
    callback: CallbackQuery,
    repos: DatabaseRepositories | None,
    settings: Settings | None,
    t: Translator | None,
) -> None:
    """Silently acknowledge callback and edit directly to the Premium Plans screen with a lock note."""
    await callback.answer()
    plans_text = TOPUP_PREMIUM_LOCK_NOTICE
    plans_kb = None
    if repos is not None and settings is not None and hasattr(repos, "list_plans"):
        safe_t = t if callable(t) else (lambda key, /, **kw: tr(None, key, **kw))
        try:
            rendered_text, rendered_kb = await _render_plans(repos, settings, safe_t)
            plans_text = f"{TOPUP_PLANS_LOCK_PREFIX}{rendered_text}"
            plans_kb = rendered_kb
        except Exception:
            logger.exception("Failed to render Premium Plans for locked top-up redirect")
    if plans_kb is None:
        from keyboards.user_kb import stream_access_keyboard

        plans_kb = stream_access_keyboard(is_premium_active=False, t=t)
    await safe_edit_callback(callback, plans_text, reply_markup=plans_kb)


async def _is_active_premium_for_topup(
    repos: DatabaseRepositories | None,
    settings: Settings | None,
    user_id: int,
    *,
    is_admin: bool = False,
) -> bool:
    """Return True only for Owner/Admin, active paid Premium, or active Free Trial."""
    if is_admin:
        return True
    uid = int(user_id or 0)
    if settings is not None and uid > 0:
        try:
            owner_id = int(getattr(settings, "owner_id", 0) or 0)
            if owner_id > 0 and uid == owner_id:
                return True
            all_admins = getattr(settings, "all_admin_ids", ()) or ()
            if uid in {int(aid) for aid in all_admins}:
                return True
        except (TypeError, ValueError):
            pass
    if repos is None or uid <= 0:
        return False
    get_prem = getattr(repos, "get_premium", None)
    if callable(get_prem):
        try:
            if await get_prem(uid):
                return True
        except Exception:
            pass
    try:
        from services.stream_links import get_active_trial_record

        if await get_active_trial_record(repos, uid) is not None:
            return True
    except Exception:
        pass
    return False
_VOICE_DB_SETTINGS_KEY = "voice_guide_file_ids"
_VOICE_FILE_ID_CACHE: dict[str, str] = {}
_VOICE_FILE_ID_SIGS: dict[str, str] = {}
_VOICE_SIG_MEMO: dict[tuple[str, int, int], str] = {}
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


def _compute_audio_sig(path: Path) -> str:
    """Return a stable signature for an audio file so replaced files invalidate stale file_ids."""
    resolved = str(path.resolve())
    st = path.stat()
    memo_key = (resolved, int(st.st_mtime_ns), int(st.st_size))
    memo = _VOICE_SIG_MEMO.get(memo_key)
    if memo:
        return memo
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    sig = f"{path.name}:{int(st.st_size)}:{digest.hexdigest()[:16]}"
    _VOICE_SIG_MEMO[memo_key] = sig
    return sig


async def _get_cached_voice_file_id(
    cache_key: str,
    file_sig: str,
    repos: DatabaseRepositories | None = None,
) -> str | None:
    mem_id = _VOICE_FILE_ID_CACHE.get(cache_key)
    if mem_id and _VOICE_FILE_ID_SIGS.get(cache_key) in (None, file_sig):
        return mem_id
    if mem_id and _VOICE_FILE_ID_SIGS.get(cache_key) != file_sig:
        _VOICE_FILE_ID_CACHE.pop(cache_key, None)
        _VOICE_FILE_ID_SIGS.pop(cache_key, None)

    get_setting = getattr(repos, "get_setting", None)
    if callable(get_setting):
        try:
            stored = await get_setting(_VOICE_DB_SETTINGS_KEY, {}) or {}
            if isinstance(stored, dict):
                entry = stored.get(Path(cache_key).name)
                if isinstance(entry, dict) and entry.get("sig") == file_sig:
                    fid = entry.get("file_id")
                    if isinstance(fid, str) and fid:
                        _VOICE_FILE_ID_CACHE[cache_key] = fid
                        _VOICE_FILE_ID_SIGS[cache_key] = file_sig
                        return fid
        except Exception:
            pass
    return None


async def _save_cached_voice_file_id(
    cache_key: str,
    file_sig: str,
    file_id: str,
    repos: DatabaseRepositories | None = None,
) -> None:
    _VOICE_FILE_ID_CACHE[cache_key] = file_id
    _VOICE_FILE_ID_SIGS[cache_key] = file_sig
    get_setting = getattr(repos, "get_setting", None)
    set_setting = getattr(repos, "set_setting", None)
    if callable(get_setting) and callable(set_setting):
        try:
            stored = await get_setting(_VOICE_DB_SETTINGS_KEY, {}) or {}
            updated = dict(stored) if isinstance(stored, dict) else {}
            updated[Path(cache_key).name] = {"file_id": file_id, "sig": file_sig}
            await set_setting(_VOICE_DB_SETTINGS_KEY, updated)
        except Exception:
            pass


async def _evict_cached_voice_file_id(
    cache_key: str,
    repos: DatabaseRepositories | None = None,
) -> None:
    _VOICE_FILE_ID_CACHE.pop(cache_key, None)
    _VOICE_FILE_ID_SIGS.pop(cache_key, None)
    get_setting = getattr(repos, "get_setting", None)
    set_setting = getattr(repos, "set_setting", None)
    if callable(get_setting) and callable(set_setting):
        try:
            stored = await get_setting(_VOICE_DB_SETTINGS_KEY, {}) or {}
            if isinstance(stored, dict) and Path(cache_key).name in stored:
                updated = dict(stored)
                updated.pop(Path(cache_key).name, None)
                await set_setting(_VOICE_DB_SETTINGS_KEY, updated)
        except Exception:
            pass


async def _send_promo_audio(
    target: CallbackQuery | Message,
    *,
    path: Path,
    title: str,
    performer: str,
    caption: str,
    user_id: int = 0,
    cooldown_seconds: int = _VOICE_COOLDOWN_SECONDS,
    audio_key: str = "",
    repos: DatabaseRepositories | None = None,
) -> bool:
    """Send a bundled MP3 voice guide with per-(user_id, audio_key) cooldown and memory+DB file_id caching."""
    msg = target if isinstance(target, Message) else getattr(target, "message", target)
    if msg is None or not hasattr(msg, "answer_audio"):
        return False
    if not path.is_file() or path.stat().st_size <= 0:
        logger.warning("Promo audio missing at %s; skipping voice send.", path)
        return False

    from_user = getattr(target, "from_user", None)
    uid = int(user_id or getattr(from_user, "id", 0) or 0)
    audio_name = str(audio_key or path.name)
    if _is_voice_on_cooldown(uid, audio_name, cooldown_seconds):
        logger.debug("Skipping promo audio %s for user=%s (cooldown active).", audio_name, uid)
        return False

    cache_key = str(path.resolve())
    try:
        file_sig = _compute_audio_sig(path)
    except OSError:
        return False
    cached_id = await _get_cached_voice_file_id(cache_key, file_sig, repos=repos)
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
            await _save_cached_voice_file_id(cache_key, file_sig, sent_file_id, repos=repos)
        if uid > 0 and cooldown_seconds > 0:
            _VOICE_LAST_SENT_AT[(uid, audio_name)] = time.monotonic()
        sent_chat = getattr(sent, "chat", None) or getattr(msg, "chat", None)
        sent_chat_id = int(getattr(sent_chat, "id", 0) or uid or 0)
        sent_msg_id = int(getattr(sent, "message_id", 0) or 0)
        bot_ref = getattr(sent, "bot", None) or getattr(target, "bot", None) or getattr(msg, "bot", None)
        if sent_chat_id != 0 and sent_msg_id > 0 and bot_ref is not None:
            schedule_ephemeral_delete(
                bot_ref,
                sent_chat_id,
                sent_msg_id,
                delay_seconds=AUDIO_AUTO_DELETE_SECONDS,
            )
        elif sent is not None and callable(getattr(sent, "delete", None)):
            schedule_object_delete(sent, delay_seconds=AUDIO_AUTO_DELETE_SECONDS, bot=bot_ref)
        return True
    except (TelegramAPIError, OSError) as exc:
        if cached_id:
            await _evict_cached_voice_file_id(cache_key, repos=repos)
        logger.warning("Failed to send promo audio %s (%s: %s)", audio_name, type(exc).__name__, exc)
        return False
    except Exception as exc:
        logger.warning("Unexpected error sending promo audio %s (%s: %s)", audio_name, type(exc).__name__, exc)
        return False


def _resolve_voice_guide(guide_key: str, t: Translator | None) -> tuple[Path, str, str, str] | None:
    key = (guide_key or "").strip().lower()
    if key == "premium":
        return (
            _PREMIUM_VOICE_PATH,
            "Premium Plans & Stream Online Guide",
            tr(t, "voice_guide_premium_caption"),
            "premium_guide.mp3",
        )
    if key == "topup":
        return (
            _TOPUP_VOICE_PATH,
            "Search Top-Up Wallet Guide",
            tr(t, "voice_guide_topup_caption"),
            "topup_guide.mp3",
        )
    if key in ("bonus", "free_credits", "redeem", "offer"):
        return (
            _FREE_CREDITS_VOICE_PATH,
            "Bonus Credits, Redeem & Lucky Offer Guide",
            tr(t, "voice_guide_free_credits_caption"),
            "bonus_redeem_offer.mp3",
        )
    return None


@router.callback_query(F.data.startswith("voice:"))
async def cb_voice_guide(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    t: Translator | None = None,
) -> None:
    """On-demand Voice Guide button handler with memory+DB file_id cache and safe missing-file alert."""
    parts = parse_callback_data(callback.data, "voice")
    guide_key = parts[0] if parts else ""
    spec = _resolve_voice_guide(guide_key, t)
    if spec is None:
        await callback.answer(_VOICE_UNAVAILABLE_ALERT, show_alert=False)
        return
    path, title, caption, audio_key = spec
    if not path.is_file() or path.stat().st_size <= 0:
        logger.warning("Requested voice guide missing: %s", path)
        await callback.answer(_VOICE_UNAVAILABLE_ALERT, show_alert=False)
        return
    ok = await _send_promo_audio(
        callback,
        path=path,
        title=title,
        performer="Raj Dev",
        caption=caption,
        cooldown_seconds=0,
        audio_key=audio_key,
        repos=repos,
    )
    if ok:
        await callback.answer("🎧 Voice Guide bhej raha hoon...")
    else:
        await callback.answer(_VOICE_UNAVAILABLE_ALERT, show_alert=False)


OPTIONAL_UTR_FOLLOWUP_TEXT = (
    "┌─ Optional Step ─────────┐\n"
    "You haven't sent your UTR number yet.\n"
    "Please send it to speed up verification.\n"
    "└─────────────────────────┘"
)
_UTR_PREFIX_RE = re.compile(r"^(?:utr|ref|txn|reference)(?:\s*(?:id|no|number|#))?\s*[:\-]?\s*", re.IGNORECASE)


class PaymentForm(StatesGroup):
    waiting_reference = State()
    waiting_optional_utr = State()


def _extract_optional_utr(raw_text: str) -> str:
    """Extract a clean UTR/reference token if the text looks like one; else return empty string."""
    text = (raw_text or "").strip()
    if not text or text.startswith("/"):
        return ""
    stripped = _UTR_PREFIX_RE.sub("", text).strip()
    # Must be a single token (no internal spaces), 6-64 chars, valid ref chars, with at least 4 digits
    if not stripped or any(ch.isspace() for ch in stripped):
        return ""
    if len(stripped) < 6 or len(stripped) > 64:
        return ""
    if sum(ch.isdigit() for ch in stripped) < 4:
        return ""
    if not is_valid_payment_reference(stripped):
        return ""
    return stripped


def _is_optional_utr_message(message: Message) -> bool:
    """Filter so waiting_optional_utr only intercepts likely UTR texts (never movie searches)."""
    chat = getattr(message, "chat", None)
    if chat is not None and getattr(chat, "type", "private") != "private":
        return False
    if message.photo:
        return False
    return bool(_extract_optional_utr(message.text or ""))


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
    t: Translator | None = None,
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
        tr(
            t,
            "payment_caption_body",
            name=name,
            days=days,
            amount=amount_text,
            per_day=per_day,
            limit=limit,
        ),
        *[f"▸ {escape_html(benefit)}" for benefit in benefits],
    ]
    if upi_id:
        lines.append("\n" + tr(t, "upi_id_copy_label", upi_id=escape_html(upi_id)))
    if payment_note:
        lines.append(f"📝 <i>{escape_html(payment_note)}</i>")

    lines.append(f"\n{escape_html(instructions)}")
    lines.append(tr(t, "payment_after_pay_note"))
    return "\n".join(lines)


def _build_topup_caption(
    pack: dict,
    *,
    upi_id: str,
    payment_note: str,
    instructions: str,
    t: Translator | None = None,
    lucky_offer: dict | None = None,
) -> str:
    """Build clean HTML caption for the Search Top-Up INR QR code card."""
    from services.lucky_offer import apply_lucky_offer_to_pack

    priced = apply_lucky_offer_to_pack(pack, lucky_offer)
    base = int(pack.get("base_searches", 0))
    bonus = int(pack.get("bonus_searches", 0))
    total = int(priced["total_searches"])
    currency = str(pack.get("currency", "INR"))
    amount_text = escape_html(format_amount(int(priced["final_price"]), currency))
    bonus_line = tr(t, "topup_bonus_suffix", bonus=bonus) if bonus > 0 else ""

    lines = [
        tr(
            t,
            "topup_caption_body",
            label=escape_html(pack.get("label", "")),
            total=total,
            bonus_line=escape_html(bonus_line),
            amount=amount_text,
        ),
    ]
    if priced.get("applied"):
        orig_text = escape_html(format_amount(int(priced["original_price"]), currency))
        lines.append(
            f"🎲 <b>Lucky Offer Applied:</b> <code>+{int(priced['lucky_bonus'])} FREE</code> searches · "
            f"<b>{int(priced['discount_percent'])}% OFF</b> (<s>{orig_text}</s> → <b>{amount_text}</b>)"
        )
    if upi_id:
        lines.append("\n" + tr(t, "upi_id_copy_label", upi_id=escape_html(upi_id)))
    if payment_note:
        lines.append(f"📝 <i>{escape_html(payment_note)}</i>")

    lines.append(f"\n{escape_html(instructions)}")
    lines.append(tr(t, "payment_after_pay_note"))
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


def _maybe_start_font_animation(
    event: CallbackQuery | Message,
    sent_msg: object | None,
    *,
    base_text: str,
    reply_markup: object | None,
    header_only: bool = True,
    target_line_contains: str | None = None,
) -> None:
    target = sent_msg if sent_msg is not None else getattr(event, "message", None)
    if target is None:
        return
    chat_obj = getattr(target, "chat", None)
    chat_id = getattr(chat_obj, "id", None)
    msg_id = getattr(target, "message_id", None)
    if (
        not isinstance(chat_id, int)
        or isinstance(chat_id, bool)
        or not isinstance(msg_id, int)
        or isinstance(msg_id, bool)
        or chat_id == 0
        or msg_id <= 0
    ):
        return
    bot_ref = getattr(event, "bot", None) or getattr(target, "bot", None)
    if bot_ref is None:
        return
    is_caption = bool(getattr(target, "photo", None))
    render_fn = (
        (lambda style_label: swap_text_font_style(base_text, style_label, target_line_contains=target_line_contains))
        if target_line_contains
        else None
    )
    start_font_cycle(
        bot_ref,
        chat_id,
        msg_id,
        base_text=base_text,
        reply_markup=reply_markup,
        styles=SHOWCASE_ANIMATION_STYLES,
        interval_seconds=5.0,
        max_cycles=len(SHOWCASE_ANIMATION_STYLES),
        is_caption=is_caption,
        header_only=header_only,
        render_fn=render_fn,
    )


def _cancel_msg_font_animation(event: CallbackQuery | Message) -> None:
    target = event if isinstance(event, Message) else getattr(event, "message", None)
    if target is None:
        return
    chat_id = getattr(getattr(target, "chat", None), "id", None)
    msg_id = getattr(target, "message_id", None)
    if (
        isinstance(chat_id, int)
        and not isinstance(chat_id, bool)
        and isinstance(msg_id, int)
        and not isinstance(msg_id, bool)
    ):
        cancel_font_animation(chat_id, msg_id)


async def _render_plans(
    repos: DatabaseRepositories,
    settings: Settings,
    t: Translator,
) -> tuple[str, object]:
    plans = await repos.list_plans(active_only=True)
    pay_cfg = await repos.get_setting("payment_config", {}) or {}
    upi_display = str(settings.upi_id or pay_cfg.get("upi_id") or _DEFAULT_UPI_ID).strip()

    lines = [
        tr(
            t,
            "plans_header_text",
            prem_del=int(getattr(settings, "premium_auto_delete_minutes", 220) or 220),
            free_del=int(getattr(settings, "auto_delete_minutes", 10) or 10),
        ),
    ]
    for plan in plans:
        lines.append(format_plan_showcase_line(plan))
    lines.append("━━━━━━━━━━━━━━━━━━")
    if upi_display:
        lines.append(tr(t, "upi_id_label", upi_id=escape_html(upi_display)))
    lines.append(f"🔒 <i>{escape_html(t('payment_pending_note'))}</i>")
    kb = plans_keyboard(plans, t)
    return "\n".join(lines), kb


@router.message(Command("plans"))
@router.message(Command("myplan"))
async def cmd_myplan(
    message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
    premium: PremiumService | None = None,
    is_admin: bool = False,
) -> None:
    if is_group_event(message):
        await send_group_private_redirect(message, topic="premium", bot=getattr(message, "bot", None), t=t)
        return
    text, kb = await _render_plans(repos, settings, t)
    plans_header_line = text.split("\n", 1)[0] if text else ""
    if (
        premium is not None
        and message.from_user is not None
        and (message.text or "").strip().lower().startswith("/myplan")
    ):
        try:
            tier = await premium.get_user_tier_info(message.from_user.id, is_admin=is_admin)
            plan_name = escape_html(str(tier.get("plan_name") or "Free Plan"))
            used = max(0, int(tier.get("used_today") or 0))
            limit = max(0, int(tier.get("daily_limit") or 0))
            if tier.get("tier") == "admin":
                limit_str = "Unlimited"
            else:
                limit_str = f"{used}/{limit} searches/day"
            badge = "🎁 " if tier.get("is_trial") else ("💎 " if tier.get("is_premium") else "👤 ")
            summary = (
                f"<b>{badge}Your Current Plan: {plan_name}</b>\n"
                f"▸ Daily Search Limit: <b>{limit_str}</b>\n"
                "━━━━━━━━━━━━━━━━━━\n\n"
            )
            text = summary + text
        except Exception:
            logger.exception("Failed building current plan summary for /myplan")
    sent_msg = await message.answer(text, reply_markup=kb, link_preview_options=_NO_PREVIEW)
    _maybe_start_font_animation(
        message,
        sent_msg,
        base_text=text,
        reply_markup=kb,
        header_only=True,
        target_line_contains=plans_header_line or None,
    )


@router.callback_query(F.data == "menu:premium")
async def cb_premium_menu(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    _cancel_msg_font_animation(callback)
    if is_group_event(callback):
        await send_group_private_redirect(callback, topic="premium", bot=getattr(callback, "bot", None), t=t)
        return
    text, kb = await _render_plans(repos, settings, t)
    reset_if_sliding_active(callback, delay_seconds=START_IDLE_RESET_SECONDS)
    sent_msg = await safe_edit_or_send(callback, text, reply_markup=kb)
    _maybe_start_font_animation(
        callback,
        sent_msg,
        base_text=text,
        reply_markup=kb,
        header_only=True,
    )
    await callback.answer()


@router.callback_query(F.data == "menu:topup")
async def cb_topup_menu(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
    is_admin: bool = False,
) -> None:
    _cancel_msg_font_animation(callback)
    if is_group_event(callback):
        await send_group_private_redirect(callback, topic="wallet", bot=getattr(callback, "bot", None), t=t)
        return
    balance = await repos.get_extra_searches(callback.from_user.id)
    has_active_premium = await _is_active_premium_for_topup(
        repos,
        settings,
        callback.from_user.id,
        is_admin=is_admin,
    )
    pay_cfg = await repos.get_setting("payment_config", {}) or {}
    upi_display = str(settings.upi_id or pay_cfg.get("upi_id") or _DEFAULT_UPI_ID).strip()

    from services.lucky_offer import apply_lucky_offer_to_pack, format_lucky_offer_card, get_or_roll_lucky_offer

    active_offer = await get_or_roll_lucky_offer(repos, settings, callback.from_user.id)
    lines: list[str] = []
    if not has_active_premium:
        lines.append(TOPUP_PREMIUM_LOCK_NOTICE)
        lines.append("")
    if active_offer:
        lines.append(format_lucky_offer_card(active_offer))
        lines.append("")
    lines.append(tr(t, "topup_header_text", balance=balance))
    for pack in TOPUP_PACKS:
        priced = apply_lucky_offer_to_pack(pack, active_offer)
        if priced.get("applied"):
            orig_amt = escape_html(format_amount(int(priced["original_price"]), str(pack.get("currency", "INR"))))
            new_amt = escape_html(format_amount(int(priced["final_price"]), str(pack.get("currency", "INR"))))
            lines.append(
                f"▸ ⚡ <b>{int(pack['base_searches'])} Searches</b> — <s>{orig_amt}</s> <b>{new_amt}</b>"
                f" 🎲 <i>(+{int(priced['lucky_bonus'])} Lucky Free)</i> · <b>{int(priced['total_searches'])} total</b>"
            )
        else:
            lines.append(format_topup_showcase_line(pack))
    lines.append("━━━━━━━━━━━━━━━━━━")
    if upi_display:
        lines.append(tr(t, "upi_id_label", upi_id=escape_html(upi_display)))
    lines.append(f"🔒 <i>{escape_html(t('payment_pending_note'))}</i>")
    rendered_text = "\n".join(lines)
    topup_kb = topup_keyboard(TOPUP_PACKS, t=t)
    reset_if_sliding_active(callback, delay_seconds=START_IDLE_RESET_SECONDS)
    sent_msg = await render_screen(
        callback,
        text=rendered_text,
        reply_markup=topup_kb,
        photo=None,
        preserve_media=True,
    )
    _maybe_start_font_animation(
        callback,
        sent_msg if sent_msg is not None else callback.message,
        base_text=rendered_text,
        reply_markup=topup_kb,
        header_only=True,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("topup:"))
async def cb_select_topup(
    callback: CallbackQuery,
    state: FSMContext,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator | None = None,
    is_admin: bool = False,
) -> None:
    _cancel_msg_font_animation(callback)
    if is_group_event(callback):
        await send_group_private_redirect(callback, topic="wallet", bot=getattr(callback, "bot", None), t=t)
        return
    has_active_premium = await _is_active_premium_for_topup(
        repos,
        settings,
        callback.from_user.id,
        is_admin=is_admin,
    )
    if not has_active_premium:
        await _route_locked_topup_to_plans(callback, repos, settings, t)
        return
    parts = parse_callback_data(callback.data, "topup")
    if not parts:
        await callback.answer()
        return
    pack = get_topup_pack(parts[0])
    if not pack:
        await callback.answer(tr(t, "topup_pack_unavailable", "Top-up pack is unavailable."), show_alert=False)
        return

    pay_cfg = await repos.get_setting("payment_config", {}) or {}
    upi_id = str(settings.upi_id or pay_cfg.get("upi_id") or _DEFAULT_UPI_ID).strip()
    payment_note = str(settings.payment_note or "").strip()
    instructions = str(
        pay_cfg.get("instructions")
        or settings.payment_instructions
        or "Scan the QR code and pay the exact amount, then send your payment screenshot (photo) here for verification."
    ).strip()

    await state.set_state(PaymentForm.waiting_reference)
    await state.update_data(plan_id=pack["pack_id"], payment_type="topup")

    from services.lucky_offer import get_existing_lucky_offer

    active_offer = await get_existing_lucky_offer(repos, callback.from_user.id)
    caption = _build_topup_caption(
        pack,
        upi_id=upi_id,
        payment_note=payment_note,
        instructions=instructions,
        t=t,
        lucky_offer=active_offer,
    )
    kb = topup_qr_keyboard(str(pack["pack_id"]), t=t)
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
    t: Translator | None = None,
    repos: DatabaseRepositories | None = None,
    settings: Settings | None = None,
    is_admin: bool = False,
) -> None:
    if is_group_event(callback):
        await send_group_private_redirect(callback, topic="wallet", bot=getattr(callback, "bot", None), t=t)
        return
    if repos is not None:
        uid = int(getattr(getattr(callback, "from_user", None), "id", 0) or 0)
        has_active_premium = await _is_active_premium_for_topup(
            repos,
            settings,
            uid,
            is_admin=is_admin,
        )
        if not has_active_premium:
            await _route_locked_topup_to_plans(callback, repos, settings, t)
            return
    parts = parse_callback_data(callback.data, "topupproof")
    if not parts:
        await callback.answer()
        return
    pack = get_topup_pack(parts[0])
    if not pack:
        await callback.answer(tr(t, "topup_pack_not_found", "Top-up pack not found. Please select a pack again."), show_alert=False)
        return

    await state.set_state(PaymentForm.waiting_reference)
    await state.update_data(plan_id=pack["pack_id"], payment_type="topup")
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            tr(
                t,
                "payproof_topup_prompt",
                label=escape_html(pack["label"]),
                amount=escape_html(format_amount(pack["price"], pack.get("currency", "INR"))),
                total=int(pack["total_searches"]),
            ),
            reply_markup=cancel_inline_keyboard(),
            link_preview_options=_NO_PREVIEW,
        )


@router.callback_query(F.data.startswith("plan:"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cb_select_plan(
    callback: CallbackQuery,
    state: FSMContext,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator | None = None,
) -> None:
    _cancel_msg_font_animation(callback)
    if is_group_event(callback):
        await send_group_private_redirect(callback, topic="premium", bot=getattr(callback, "bot", None), t=t)
        return
    parts = parse_callback_data(callback.data, "plan")
    if not parts:
        await callback.answer()
        return
    plan = await repos.get_plan(parts[0])
    if not plan or not plan.get("active"):
        await callback.answer(tr(t, "plan_unavailable", "Plan is unavailable."), show_alert=False)
        return

    pay_cfg = await repos.get_setting("payment_config", {}) or {}
    upi_id = str(settings.upi_id or pay_cfg.get("upi_id") or _DEFAULT_UPI_ID).strip()
    payment_note = str(settings.payment_note or "").strip()
    instructions = str(
        pay_cfg.get("instructions")
        or settings.payment_instructions
        or "Scan the QR code and pay the exact amount, then send your payment screenshot (photo) here for verification."
    ).strip()

    await state.set_state(PaymentForm.waiting_reference)
    await state.update_data(plan_id=plan["plan_id"], payment_type="premium")

    caption = _build_payment_caption(
        plan,
        upi_id=upi_id,
        payment_note=payment_note,
        instructions=instructions,
        t=t,
    )
    kb = payment_qr_keyboard(str(plan["plan_id"]), t=t)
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
    t: Translator | None = None,
) -> None:
    if is_group_event(callback):
        await send_group_private_redirect(callback, topic="premium", bot=getattr(callback, "bot", None), t=t)
        return
    parts = parse_callback_data(callback.data, "payproof")
    if not parts:
        await callback.answer()
        return
    plan = await repos.get_plan(parts[0])
    if not plan:
        await callback.answer(tr(t, "plan_not_found", "Plan not found. Please select a plan again."), show_alert=False)
        return

    await state.set_state(PaymentForm.waiting_reference)
    await state.update_data(plan_id=plan["plan_id"], payment_type="premium")
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            tr(
                t,
                "payproof_plan_prompt",
                name=escape_html(plan["name"]),
                amount=escape_html(format_amount(plan["price"], plan.get("currency", "INR"))),
            ),
            reply_markup=cancel_inline_keyboard(),
            link_preview_options=_NO_PREVIEW,
        )


@router.message(PaymentForm.waiting_reference, Command("cancel"))
async def cmd_cancel_payment(
    message: Message,
    state: FSMContext,
    t: Translator | None = None,
) -> None:
    await state.clear()
    await message.answer(tr(t, "payment_cancelled", "Payment request cancelled."), link_preview_options=_NO_PREVIEW)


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
    proof_id = message.photo[-1].file_id if message.photo else ""
    raw_caption = (message.caption or "").strip() if message.photo else ""
    ref_text = _extract_optional_utr(raw_caption) if raw_caption else ""

    if not proof_id:
        await message.answer(
            "📸 Please send your <b>payment screenshot (photo)</b> to submit your payment.\nSend /cancel to abort.",
            reply_markup=cancel_inline_keyboard(),
            link_preview_options=_NO_PREVIEW,
        )
        return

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
            tr(t, "payment_invalid_input", error=escape_html(exc)),
            reply_markup=cancel_inline_keyboard(),
            link_preview_options=_NO_PREVIEW,
        )
        return

    amount_text = format_amount(payment["amount"], payment.get("currency", "INR"))
    if payment.get("payment_type") == "topup":
        plan_label = f"Search Top-Up (+{int(payment.get('topup_searches', 0))} searches)"
        detail_line = (
            f"▸ Type: <b>Search Top-Up</b> (+{int(payment.get('topup_searches', 0))} searches)\n"
        )
    else:
        plan_label = f"{plan_id} ({payment['duration_days']} days)"
        detail_line = f"▸ Plan: <b>{escape_html(plan_id)}</b> ({payment['duration_days']} days)\n"

    # Send gateway-style 10-block animated progress tracker (starts at 0%, holds at 99% until admin action)
    initial_progress = format_payment_progress_text(
        payment_id=payment["payment_id"],
        percent=0,
        status="pending",
        plan_label=plan_label,
        amount_text=amount_text,
    )
    tracker_msg = await message.answer(initial_progress, link_preview_options=_NO_PREVIEW)
    tracker_chat_id = int(
        getattr(getattr(tracker_msg, "chat", None), "id", 0)
        or getattr(getattr(message, "chat", None), "id", 0)
        or message.from_user.id
    )
    tracker_msg_id = int(getattr(tracker_msg, "message_id", 0) or 0)
    if tracker_chat_id and tracker_msg_id and hasattr(repos, "update_payment_tracker"):
        try:
            await repos.update_payment_tracker(
                payment_id=payment["payment_id"],
                status_chat_id=tracker_chat_id,
                status_message_id=tracker_msg_id,
            )
            payment["status_chat_id"] = tracker_chat_id
            payment["status_message_id"] = tracker_msg_id
        except Exception as exc:
            logger.warning("Failed saving payment tracker coords for %s: %s", payment["payment_id"], exc)

    if tracker_chat_id and tracker_msg_id:
        start_payment_progress_animation(
            bot,
            payment_id=payment["payment_id"],
            chat_id=tracker_chat_id,
            message_id=tracker_msg_id,
            plan_label=plan_label,
            amount_text=amount_text,
            repos=repos,
        )

    # Optional UTR follow-up (English, non-blocking)
    if not ref_text:
        await state.set_state(PaymentForm.waiting_optional_utr)
        await state.update_data(pending_payment_id=payment["payment_id"])
        await message.answer(
            OPTIONAL_UTR_FOLLOWUP_TEXT,
            reply_markup=cancel_inline_keyboard(),
            link_preview_options=_NO_PREVIEW,
        )
    else:
        await state.clear()

    ref_display = escape_html(payment["reference_id"]) if payment.get("reference_id") else "Not provided yet (optional)"
    admin_alert = (
        f"<b>💳 𝗡𝗘𝗪 𝗣𝗔𝗬𝗠𝗘𝗡𝗧 𝗩𝗘𝗥𝗜𝗙𝗜𝗖𝗔𝗧𝗜𝗢𝗡</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ Request ID: <code>{payment['payment_id']}</code>\n"
        f"▸ User ID: <code>{message.from_user.id}</code>\n"
        f"{detail_line}"
        f"▸ Amount: <b>{escape_html(amount_text)}</b>\n"
        f"▸ UTR / Reference: <code>{ref_display}</code>\n"
        f"▸ Status: <b>PENDING MANUAL REVIEW</b>"
    )
    kb = admin_payment_review_keyboard(payment["payment_id"])
    for admin_id in settings.all_admin_ids:
        try:
            await bot.send_photo(admin_id, photo=proof_id, caption=admin_alert, reply_markup=kb)
        except TelegramAPIError:
            pass

    if log_channel.enabled:
        await log_channel.log_event(
            bot,
            "💳 Payment Proof Submitted",
            payment_id=payment["payment_id"],
            user_id=message.from_user.id,
            plan=plan_id,
            amount=amount_text,
            reference=payment.get("reference_id") or "Not provided (screenshot-only)",
        )


@router.message(PaymentForm.waiting_optional_utr, Command("cancel"))
async def cmd_cancel_optional_utr(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Okay, no UTR added. Your payment screenshot is already in review.", link_preview_options=_NO_PREVIEW)


@router.message(PaymentForm.waiting_optional_utr, _is_optional_utr_message)
async def handle_optional_utr(
    message: Message,
    state: FSMContext,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    log_channel: LogChannelService | None = None,
) -> None:
    utr = _extract_optional_utr(message.text or "")
    if not utr:
        return
    data = await state.get_data()
    payment_id = str(data.get("pending_payment_id") or "").strip()
    user_id = message.from_user.id
    if not payment_id and hasattr(repos, "get_latest_pending_payment_without_utr"):
        latest = await repos.get_latest_pending_payment_without_utr(user_id)
        if latest:
            payment_id = str(latest.get("payment_id") or "")
    if not payment_id:
        await state.clear()
        return

    updated = None
    if hasattr(repos, "update_payment_utr"):
        updated = await repos.update_payment_utr(
            payment_id=payment_id,
            user_id=user_id,
            reference_id=utr,
        )
    await state.clear()
    if not updated:
        return

    await message.answer(
        f"✅ UTR received and added to payment <code>{escape_html(payment_id)}</code>!\n"
        f"▸ UTR: <code>{escape_html(utr)}</code>",
        link_preview_options=_NO_PREVIEW,
    )
    admin_update = (
        f"<b>🔄 𝗣𝗔𝗬𝗠𝗘𝗡𝗧 𝗨𝗧𝗥 𝗨𝗣𝗗𝗔𝗧𝗘</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ Request ID: <code>{escape_html(payment_id)}</code>\n"
        f"▸ User ID: <code>{user_id}</code>\n"
        f"▸ UTR / Reference: <code>{escape_html(utr)}</code>"
    )
    for admin_id in settings.all_admin_ids:
        try:
            await bot.send_message(admin_id, admin_update, link_preview_options=_NO_PREVIEW)
        except TelegramAPIError:
            pass
    if log_channel is not None and log_channel.enabled:
        await log_channel.log_event(
            bot,
            "🔄 Payment UTR Updated",
            payment_id=payment_id,
            user_id=user_id,
            reference=utr,
        )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
