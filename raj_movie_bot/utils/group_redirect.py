# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Reusable Group -> Private Chat redirect helper for Premium, Payments, Wallet, Redeem & Credits."""

from __future__ import annotations

import logging
import re
from typing import Any, Callable

from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, Message

from keyboards.styles import STYLE_GREEN
from localization.manager import tr
from services.auto_delete import TEMP_ALERT_AUTO_DELETE_SECONDS, schedule_object_delete

logger = logging.getLogger(__name__)

Translator = Callable[..., str]
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
_BOT_USERNAME_CACHE: dict[int, str] = {}

GROUP_REDIRECT_AUTO_DELETE_SECONDS = max(15, int(TEMP_ALERT_AUTO_DELETE_SECONDS or 30))

_REDEEM_RE = re.compile(
    r"(?i)\b(?:redeem(?:\s+code)?|promo(?:\s*code)?|coupon(?:\s*code)?|voucher)\b"
)
_WALLET_RE = re.compile(
    r"(?i)\b(?:top[\s-]*up|wallet|extra\s+search(?:es)?|search\s+pack)\b"
)
_CREDITS_RE = re.compile(
    r"(?i)\b(?:free\s*credits?|earn\s*credits?|daily\s*(?:bonus|check[\s-]*in)|credits?)\b"
)
_PREMIUM_RE = re.compile(
    r"(?i)\b(?:premium|myplan|subscription|subscribe|membership|upi|pay\s*now|payment(?:s)?|plans?|buy\s+(?:premium|plan|credits?|searches?|now|subscription|access)|purchase\s+(?:premium|plan|credits?|searches?))\b"
)

_REDIRECT_MESSAGES: dict[str, tuple[str, str]] = {
    "premium": (
        "group_redirect_premium",
        "💎 <b>Premium plans &amp; payments are handled privately for your security.</b>\n"
        "Tap below to open your Private Chat.",
    ),
    "wallet": (
        "group_redirect_wallet",
        "⚡ <b>Top-up wallet &amp; payments are handled privately for your security.</b>\n"
        "Tap below to open your Private Chat.",
    ),
    "redeem": (
        "group_redirect_redeem",
        "🎟 <b>Promo code redemption is handled privately for your security.</b>\n"
        "Tap below to open your Private Chat.",
    ),
    "credits": (
        "group_redirect_credits",
        "🎁 <b>Free credits &amp; rewards are handled privately for your security.</b>\n"
        "Tap below to open your Private Chat.",
    ),
}

_TOPIC_NORMALIZE: dict[str, str] = {
    "premium": "premium",
    "plan": "premium",
    "plans": "premium",
    "myplan": "premium",
    "payment": "premium",
    "pay": "premium",
    "wallet": "wallet",
    "topup": "wallet",
    "redeem": "redeem",
    "promo": "redeem",
    "credits": "credits",
    "freecredits": "credits",
    "free_credits": "credits",
}


def is_group_chat(chat: Any) -> bool:
    """Return True when chat is a group or supergroup."""
    return getattr(chat, "type", "") in ("group", "supergroup")


def _is_callback_event(event: Any) -> bool:
    if isinstance(event, CallbackQuery):
        return True
    if isinstance(event, Message):
        return False
    chat = getattr(event, "chat", None)
    if is_group_chat(chat) or getattr(chat, "type", "") == "private":
        return False
    msg = getattr(event, "message", None)
    return msg is not None and getattr(msg, "answer", None) is not None


def is_group_event(event: Any) -> bool:
    """Return True when a Message or CallbackQuery originated inside a group/supergroup."""
    if event is None:
        return False
    if is_group_chat(getattr(event, "chat", None)):
        return True
    msg = getattr(event, "message", None)
    return msg is not None and is_group_chat(getattr(msg, "chat", None))


def detect_private_redirect_topic(text: str) -> str | None:
    """Detect whether a group text message refers to premium/payment/wallet/redeem/credits."""
    cleaned = str(text or "").strip()
    if not cleaned:
        return None
    if _REDEEM_RE.search(cleaned):
        return "redeem"
    if _WALLET_RE.search(cleaned):
        return "wallet"
    if _CREDITS_RE.search(cleaned):
        return "credits"
    if _PREMIUM_RE.search(cleaned):
        return "premium"
    return None


def build_private_redirect_url(bot_username: str, topic: str = "premium") -> str:
    """Build https://t.me/<bot>?start=<topic> deep-link URL."""
    uname = (bot_username or "").strip().lstrip("@")
    norm_topic = _TOPIC_NORMALIZE.get((topic or "premium").strip().lower(), "premium")
    if not uname:
        return ""
    return f"https://t.me/{uname}?start={norm_topic}"


def private_redirect_text(topic: str = "premium", *, t: Translator | None = None) -> str:
    """Return short stylish redirect text for group chats."""
    norm_topic = _TOPIC_NORMALIZE.get((topic or "premium").strip().lower(), "premium")
    key, default_text = _REDIRECT_MESSAGES[norm_topic]
    return tr(t, key, default_text)


def private_redirect_keyboard(
    bot_username: str,
    topic: str = "premium",
    *,
    t: Translator | None = None,
) -> InlineKeyboardMarkup | None:
    """Build inline button opening the exact target screen in Private Chat."""
    url = build_private_redirect_url(bot_username, topic)
    if not url:
        return None
    label = tr(t, "btn_open_private_chat", "🔒 Open in Private Chat")
    try:
        btn = InlineKeyboardButton(text=label, url=url, style=STYLE_GREEN)
    except TypeError:
        btn = InlineKeyboardButton(text=label, url=url)
    return InlineKeyboardMarkup(inline_keyboard=[[btn]])


async def resolve_bot_username(bot: Any) -> str:
    """Resolve and cache bot username for deep-link generation."""
    if bot is None:
        return ""
    key = id(bot)
    cached = _BOT_USERNAME_CACHE.get(key)
    if cached:
        return cached
    try:
        me = await bot.get_me()
        uname = str(getattr(me, "username", "") or "").strip().lstrip("@")
        if uname:
            _BOT_USERNAME_CACHE[key] = uname
        return uname
    except Exception as exc:
        logger.debug("Could not resolve bot username for PM redirect (%s).", type(exc).__name__)
        return ""


async def send_group_private_redirect(
    event: Message | CallbackQuery,
    *,
    topic: str = "premium",
    bot: Any = None,
    t: Translator | None = None,
    delay_seconds: int = GROUP_REDIRECT_AUTO_DELETE_SECONDS,
) -> Any:
    """Send a short auto-deleting redirect card in a group pointing users to Private Chat."""
    is_cb = _is_callback_event(event)
    target_msg = getattr(event, "message", None) if is_cb else event
    resolved_bot = bot or getattr(event, "bot", None) or getattr(target_msg, "bot", None)
    bot_username = await resolve_bot_username(resolved_bot)

    text = private_redirect_text(topic, t=t)
    kb = private_redirect_keyboard(bot_username, topic, t=t)

    if is_cb:
        try:
            await event.answer(
                tr(t, "group_redirect_toast", "Please continue in Private Chat for your security."),
                show_alert=False,
            )
        except Exception:
            pass

    if target_msg is None:
        return None

    sent = None
    try:
        sent = await target_msg.answer(
            text,
            reply_markup=kb,
            link_preview_options=_NO_PREVIEW,
        )
    except Exception as exc:
        logger.debug("Group PM redirect send failed (%s).", type(exc).__name__)
        return None

    if sent is not None:
        schedule_object_delete(sent, delay_seconds=delay_seconds, bot=resolved_bot)
    return sent


def clear_redirect_cache() -> None:
    """Clear in-memory bot username cache (useful for unit tests)."""
    _BOT_USERNAME_CACHE.clear()


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
