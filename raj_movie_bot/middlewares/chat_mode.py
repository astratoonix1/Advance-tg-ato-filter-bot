# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Outer middleware & helpers enforcing Admin Bot Settings: Group & Private Chat Mode."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware, Bot
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, Message, TelegramObject

from database.repositories import DatabaseRepositories
from keyboards.styles import STYLE_BLUE
from services.auto_delete import TEMP_ALERT_AUTO_DELETE_SECONDS, schedule_object_delete
from services.cache import CacheService
from utils.group_redirect import build_private_redirect_url

logger = logging.getLogger(__name__)

GROUP_ONLY_BANNER_PATH = Path(__file__).resolve().parents[1] / "assets" / "group_only_banner.jpg"
_cached_group_only_file_id: str = ""

CHAT_MODE_GROUP_ONLY_NOTICE = (
    "┌────────────────────┐\n"
    "  👥 𝗚𝗥𝗢𝗨𝗣 𝗢𝗡𝗟𝗬 𝗠𝗢𝗗𝗘\n"
    "└────────────────────┘\n"
    "▸ Movie search is currently OFF in Private Chat.\n"
    "▸ Please join and search in our official group to get instant movies!\n\n"
    "👇 <b>Tap below to continue:</b>"
)
CHAT_MODE_PRIVATE_ONLY_NOTICE = (
    "┌────────────────────┐\n"
    "  💬 𝗣𝗥𝗜𝗩𝗔𝗧𝗘 𝗖𝗛𝗔𝗧 𝗢𝗡𝗟𝗬\n"
    "└────────────────────┘\n"
    "▸ Group movie search is currently OFF.\n"
    "▸ Please message me personally in DM to search and get movies!\n\n"
    "👇 <b>Tap below to open Private Chat:</b>"
)
CHAT_MODE_GROUP_ONLY_ALERT = "👥 Movie search is OFF in Private Chat. Please search in our official group!"
CHAT_MODE_PRIVATE_ONLY_ALERT = "💬 Group search is OFF. Please message me personally in DM!"

_DM_SEARCH_CALLBACK_PREFIXES = ("reqadm:", "reqmv:")
_EXEMPT_START_PAYLOADS = frozenset(
    {
        "premium",
        "plans",
        "myplan",
        "wallet",
        "topup",
        "redeem",
        "credits",
        "freecredits",
        "free_credits",
        "buy",
        "pay",
    }
)
_EXEMPT_COMMANDS = frozenset(
    {
        "/redeem",
        "/plans",
        "/myplan",
        "/premium",
        "/buy",
        "/wallet",
        "/topup",
        "/freecredits",
        "/credits",
    }
)
_EXEMPT_CALLBACK_EXACT = frozenset(
    {
        "menu:premium",
        "menu:topup",
        "menu:wallet",
        "menu:redeem",
        "menu:credits",
        "menu:free_credits",
        "menu:free_credits_info",
        "menu:freecredits",
        "menu:plans",
        "menu:referral",
        "menu:claim",
        "fsm:cancel",
        "fsub:verify",
    }
)
_EXEMPT_CALLBACK_PREFIXES = (
    "pay:",
    "plan:",
    "payproof:",
    "topup:",
    "topupproof:",
    "payadm:",
    "redeem:",
    "credits:",
    "checkin:",
    "invite:",
    "admin:",
)
_EXEMPT_FSM_PREFIXES = ("PaymentForm:", "RedeemForm:")


def clear_chat_mode_media_cache() -> None:
    """Reset cached Telegram file_id for the Group Only banner (useful for tests)."""
    global _cached_group_only_file_id
    _cached_group_only_file_id = ""


def resolve_chat_mode(flags: dict[str, Any] | None) -> tuple[bool, bool, str]:
    """Return (group_enabled, private_enabled, label). Never leaves both modes disabled."""
    data = flags if isinstance(flags, dict) else {}
    group_on = bool(data.get("group_chat_mode", True))
    private_on = bool(data.get("private_chat_mode", True))
    if not group_on and not private_on:
        return True, True, "Both (Group + PM)"
    if group_on and private_on:
        return True, True, "Both (Group + PM)"
    if group_on:
        return True, False, "Group Only"
    return False, True, "Private Only"


def is_group_only_mode(flags: dict[str, Any] | None) -> bool:
    """Return True when runtime_flags configures Group Only mode (Group=ON, Private=OFF)."""
    group_on, private_on, _ = resolve_chat_mode(flags)
    return bool(group_on and not private_on)


def is_private_only_mode(flags: dict[str, Any] | None) -> bool:
    """Return True when runtime_flags configures Private Only mode (Group=OFF, Private=ON)."""
    group_on, private_on, _ = resolve_chat_mode(flags)
    return bool(private_on and not group_on)


def _is_valid_url(raw: str) -> bool:
    s = (raw or "").strip()
    return s.startswith(("https://", "http://"))


def _clean_bot_username(raw: str) -> str:
    return (raw or "").strip().lstrip("@")


def _extract_command_and_arg(text: str) -> tuple[str, str]:
    stripped = (text or "").strip()
    if not stripped.startswith("/"):
        return "", ""
    parts = stripped.split(maxsplit=1)
    cmd = parts[0].split("@", 1)[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""
    return cmd, arg


def _normalize_group_url(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    if s.startswith(("https://", "http://")):
        return s
    if s.startswith("@") and len(s) > 1 and " " not in s:
        return f"https://t.me/{s[1:]}"
    if s.startswith(("t.me/", "telegram.me/")):
        return f"https://{s}"
    return ""


def build_group_only_keyboard(settings: Any) -> InlineKeyboardMarkup | None:
    """Build Official Group CTA inline keyboard when settings.movie_group resolves to a valid URL."""
    group_url = _normalize_group_url(str(getattr(settings, "movie_group", "") or ""))
    if not group_url:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="👥 Open Official Group", url=group_url, style=STYLE_BLUE)]
        ]
    )


async def build_private_only_keyboard(bot: Bot | None) -> InlineKeyboardMarkup | None:
    """Build a direct DM button so group users can message the bot personally."""
    if bot is None:
        return None
    try:
        me = await bot.get_me()
        uname = _clean_bot_username(str(getattr(me, "username", "") or ""))
        if not uname:
            return None
        url = build_private_redirect_url(uname, "premium").split("?start=", 1)[0]
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="💬 Message Me in DM", url=url, style=STYLE_BLUE)]
            ]
        )
    except Exception:
        return None


def _extract_sent_photo_file_id(sent: Any) -> str:
    photos = getattr(sent, "photo", None)
    if isinstance(photos, (list, tuple)) and photos:
        fid = getattr(photos[-1], "file_id", None)
        if isinstance(fid, str) and fid.strip():
            return fid.strip()
    return ""


async def send_group_only_notice(
    message: Any,
    *,
    settings: Any,
    bot: Bot | None = None,
) -> Any:
    """Send the bundled Group Only Mode banner photo + English caption (with text fallback)."""
    global _cached_group_only_file_id
    kb = build_group_only_keyboard(settings)
    sent = None

    answer_photo = getattr(message, "answer_photo", None)
    if callable(answer_photo) and GROUP_ONLY_BANNER_PATH.is_file():
        attempts: list[Any] = []
        if _cached_group_only_file_id:
            attempts.append(_cached_group_only_file_id)
        attempts.append(FSInputFile(str(GROUP_ONLY_BANNER_PATH)))
        for idx, photo_src in enumerate(attempts):
            try:
                sent = await answer_photo(
                    photo=photo_src,
                    caption=CHAT_MODE_GROUP_ONLY_NOTICE,
                    reply_markup=kb,
                )
                fid = _extract_sent_photo_file_id(sent)
                if fid:
                    _cached_group_only_file_id = fid
                break
            except Exception as exc:
                if idx == 0 and isinstance(photo_src, str):
                    _cached_group_only_file_id = ""
                    continue
                logger.warning(
                    "Group Only banner photo send failed (%s); falling back to text.",
                    type(exc).__name__,
                )
                sent = None

    if sent is None:
        sent = await message.answer(CHAT_MODE_GROUP_ONLY_NOTICE, reply_markup=kb)

    if sent is not None:
        schedule_object_delete(
            sent,
            delay_seconds=TEMP_ALERT_AUTO_DELETE_SECONDS,
            bot=bot,
        )
    return sent


async def send_private_only_notice(
    message: Any,
    *,
    bot: Bot | None = None,
) -> Any:
    """Send the English DM redirect notice in groups when Group Mode is OFF."""
    kb = await build_private_only_keyboard(bot)
    sent = await message.answer(CHAT_MODE_PRIVATE_ONLY_NOTICE, reply_markup=kb)
    if sent is not None:
        schedule_object_delete(
            sent,
            delay_seconds=TEMP_ALERT_AUTO_DELETE_SECONDS,
            bot=bot,
        )
    return sent


def is_chat_mode_exempt(
    event: Any,
    *,
    is_admin: bool = False,
    is_owner: bool = False,
    state_name: str | None = None,
) -> bool:
    """Return True for safety exceptions that must never be locked out by chat mode."""
    if is_admin or is_owner:
        return True

    if state_name and any(state_name.startswith(prefix) for prefix in _EXEMPT_FSM_PREFIXES):
        return True

    cb_data = getattr(event, "data", None)
    if isinstance(cb_data, str):
        if cb_data in _EXEMPT_CALLBACK_EXACT:
            return True
        if any(cb_data.startswith(prefix) for prefix in _EXEMPT_CALLBACK_PREFIXES):
            return True
        return False

    text = str(getattr(event, "text", None) or "").strip()
    if text:
        cmd, arg = _extract_command_and_arg(text)
        if cmd == "/start" and arg:
            payload_low = arg.split()[0].strip().lower()
            if payload_low in _EXEMPT_START_PAYLOADS:
                return True
        if cmd in _EXEMPT_COMMANDS:
            return True

    return False


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class ChatModeMiddleware(BaseMiddleware):
    """Enforces Group Only / Private Only / Both chat modes from MongoDB runtime_flags.

    - Group Only mode (Group=ON, Private=OFF): ALL private features (/start, AI chat,
      profile, plans, payments, wallet, credits, redeem, inline menus, admin commands)
      stay open. ONLY DM movie search (/search, plain-text search) and movie requests
      (reqadm:, reqmv:) send the Group Only banner photo + English notice.
    - Private Only mode (Group=OFF, Private=ON): Group movie searches & requests are
      blocked with an English notice asking the user to message the bot personally in DM.
    """

    def __init__(
        self,
        repos: DatabaseRepositories,
        settings: Any,
        cache: CacheService | None = None,
    ) -> None:
        self._repos = repos
        self._settings = settings
        self._cache = cache

    async def _get_flags(self) -> dict[str, Any]:
        if self._cache is not None:
            try:
                cached = await self._cache.get_json("runtime_flags")
                if isinstance(cached, dict):
                    return cached
            except Exception:
                pass
        try:
            flags = await self._repos.get_setting("runtime_flags", {}) or {}
        except Exception as exc:
            logger.debug("ChatModeMiddleware failed reading runtime_flags (%s).", type(exc).__name__)
            return {}
        if self._cache is not None and isinstance(flags, dict):
            try:
                await self._cache.set_json("runtime_flags", flags, ttl=30)
            except Exception:
                pass
        return flags if isinstance(flags, dict) else {}

    async def _get_state_name(self, data: Dict[str, Any]) -> str | None:
        state = data.get("state")
        if state is None:
            return None
        get_state = getattr(state, "get_state", None)
        if not callable(get_state):
            return None
        try:
            val = await get_state()
            return str(val) if val else None
        except Exception:
            return None

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        is_cb = isinstance(event, CallbackQuery) or isinstance(getattr(event, "data", None), str)
        if is_cb:
            chat = getattr(getattr(event, "message", None), "chat", None)
        else:
            chat = getattr(event, "chat", None) or getattr(getattr(event, "message", None), "chat", None)
        chat_type = str(getattr(chat, "type", "") or "")
        if chat_type == "channel" or not chat_type:
            return await handler(event, data)

        flags = await self._get_flags()
        group_on, private_on, _ = resolve_chat_mode(flags)
        if group_on and private_on:
            return await handler(event, data)

        # Check safety exceptions (admin/owner, active payment/redeem FSM, deep-links)
        is_admin = bool(data.get("is_admin"))
        is_owner = bool(data.get("is_owner"))
        state_name = await self._get_state_name(data)
        if is_chat_mode_exempt(event, is_admin=is_admin, is_owner=is_owner, state_name=state_name):
            return await handler(event, data)

        bot: Bot | None = data.get("bot") or getattr(event, "bot", None)
        is_msg = (not is_cb) and (
            isinstance(event, Message) or (hasattr(event, "chat") and hasattr(event, "answer"))
        )

        # 1. Group Only mode (Group=ON, Private=OFF):
        #    ONLY restrict DM movie search (/search) and movie request callbacks (reqadm:/reqmv:).
        if group_on and not private_on and chat_type == "private":
            if is_cb:
                cb_data = str(getattr(event, "data", "") or "")
                if any(cb_data.startswith(prefix) for prefix in _DM_SEARCH_CALLBACK_PREFIXES):
                    await event.answer(CHAT_MODE_GROUP_ONLY_ALERT, show_alert=True)
                    msg = getattr(event, "message", None)
                    if msg is not None and hasattr(msg, "answer"):
                        await send_group_only_notice(msg, settings=self._settings, bot=bot)
                    return None
                return await handler(event, data)
            if is_msg:
                cmd, _ = _extract_command_and_arg(str(getattr(event, "text", None) or ""))
                if cmd == "/search":
                    await send_group_only_notice(event, settings=self._settings, bot=bot)
                    return None
                return await handler(event, data)
            return await handler(event, data)

        # 2. Private Only mode (Group=OFF, Private=ON): redirect group searches to personal DM
        if private_on and not group_on and chat_type in ("group", "supergroup"):
            if is_cb:
                await event.answer(CHAT_MODE_PRIVATE_ONLY_ALERT, show_alert=True)
                return None
            if is_msg:
                text = str(getattr(event, "text", None) or "").strip()
                if not text:
                    return None
                await send_private_only_notice(event, bot=bot)
                return None

        return await handler(event, data)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
