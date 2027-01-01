# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""VIP user royal UI helpers, safe VIP lookups, and non-blocking group reactions."""

from __future__ import annotations

import asyncio
import inspect
import logging
from typing import Any

logger = logging.getLogger(__name__)

VIP_HEADER_BOX = (
    "╔══════════════════╗\n"
    "👑  𝗩𝗜𝗣  𝗨𝗦𝗘𝗥  👑\n"
    "╚══════════════════╝"
)
VIP_LOCK_ALERT = "🔒 Only for VIP Users! This result belongs to a VIP member."
VIP_WATCH_LABEL = "👑 Watch Online (VIP)"
_VIP_GROUP_EMOJIS = ("👑", "🔥")
_bg_vip_reaction_tasks: set[asyncio.Task[Any]] = set()


async def is_user_vip(repos: Any, user_id: int) -> bool:
    """Safely check whether ``user_id`` has ``is_vip=True`` in the database.

    Backward compatible with legacy user documents (default ``False``) and
    safe with lightweight test doubles that omit ``get_user`` / ``is_vip_user``.
    """
    uid = int(user_id or 0)
    if repos is None or uid <= 0:
        return False
    get_user_fn = getattr(repos, "get_user", None)
    if callable(get_user_fn):
        try:
            res = get_user_fn(uid)
            doc = await res if inspect.isawaitable(res) else res
            if isinstance(doc, dict):
                return bool(doc.get("is_vip", False))
        except Exception as exc:
            logger.debug("VIP lookup via get_user failed for user=%s: %s", uid, type(exc).__name__)
    vip_fn = getattr(repos, "is_vip_user", None)
    if callable(vip_fn):
        try:
            res = vip_fn(uid)
            val = await res if inspect.isawaitable(res) else res
            if isinstance(val, bool):
                return val
        except Exception as exc:
            logger.debug("VIP lookup via is_vip_user failed for user=%s: %s", uid, type(exc).__name__)
    return False


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---


def wrap_vip_royal_ui(text: str, *, max_len: int | None = None) -> str:
    """Apply royal box header + ``<blockquote>`` styling for VIP users."""
    body = str(text or "").strip()
    if VIP_HEADER_BOX in body:
        styled = body
    elif body:
        if "<blockquote>" in body:
            styled = f"{VIP_HEADER_BOX}\n{body}"
        else:
            styled = f"{VIP_HEADER_BOX}\n<blockquote>{body}</blockquote>"
    else:
        styled = VIP_HEADER_BOX
    if max_len is not None and len(styled) > max_len:
        return styled[:max_len]
    return styled


def _build_vip_reaction_payload(emoji: str) -> list[Any]:
    try:
        from aiogram.types import ReactionTypeEmoji

        return [ReactionTypeEmoji(emoji=emoji)]
    except (ImportError, AttributeError):
        return [{"type": "emoji", "emoji": emoji}]


async def _send_vip_reaction(bot: Any, chat_id: int, message_id: int) -> None:
    set_rx = getattr(bot, "set_message_reaction", None)
    if not callable(set_rx):
        return
    for emoji in _VIP_GROUP_EMOJIS:
        try:
            await set_rx(
                chat_id=int(chat_id),
                message_id=int(message_id),
                reaction=_build_vip_reaction_payload(emoji),
            )
            return
        except Exception as exc:
            logger.debug("VIP group reaction %r failed (chat=%s msg=%s): %s", emoji, chat_id, message_id, type(exc).__name__)


def schedule_vip_group_reaction(bot: Any, chat_id: int, message_id: int) -> asyncio.Task[None] | None:
    """Fire a non-blocking special VIP reaction (``👑`` / ``🔥``) on a group message."""
    if bot is None or not chat_id or int(message_id or 0) <= 0:
        return None
    if not callable(getattr(bot, "set_message_reaction", None)):
        return None
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return None

    async def _runner() -> None:
        try:
            await _send_vip_reaction(bot, int(chat_id), int(message_id))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug("VIP group reaction task skipped: %s", type(exc).__name__)

    task = loop.create_task(_runner())
    _bg_vip_reaction_tasks.add(task)
    task.add_done_callback(_bg_vip_reaction_tasks.discard)
    return task

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
