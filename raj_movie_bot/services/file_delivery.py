# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Shared Private-Chat movie/file delivery helper with delivery buttons and persistent auto-delete."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError
from aiogram.types import LinkPreviewOptions, Message

from config import Settings
from core.remote_guard import resolve_operator_identity
from database.repositories import DatabaseRepositories
from keyboards.user_kb import file_delivery_keyboard
from services.auto_delete import append_auto_delete_notice, schedule_message_deletion
from services.stream_links import build_watch_url
from utils.content_protect import get_protect_content_enabled, resolve_user_protect_content
from utils.pagination import build_callback_data
from utils.security import escape_html
from utils.telegram_ui import react_with_like
from utils.time_utils import utc_now
from utils.vip import is_user_vip, wrap_vip_royal_ui

logger = logging.getLogger(__name__)
Translator = Callable[..., str]
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
WARNING_NOTIFICATION_DELAY_SECONDS: float = 10.0
_bg_warning_tasks: set[asyncio.Task[Any]] = set()


def _format_duration_label(minutes: int) -> str:
    mins = max(0, int(minutes or 0))
    if mins <= 0:
        return ""
    unit = "minute" if mins == 1 else "minutes"
    if mins >= 60:
        hrs, rem = divmod(mins, 60)
        hr_text = f"{hrs}h {rem}m" if rem else f"{hrs}h"
        return f"{mins} {unit} ({hr_text})"
    return f"{mins} {unit}"


def format_file_warning_text(auto_delete_minutes: int) -> str:
    """Build separate Important Warning message synced with the file auto-delete timer."""
    label = _format_duration_label(auto_delete_minutes)
    if not label:
        return ""
    return (
        "<b>⚠️ 𝗜𝗠𝗣𝗢𝗥𝗧𝗔𝗡𝗧 𝗪𝗔𝗥𝗡𝗜𝗡𝗚</b>\n"
        "━━━━━━━━━━━━━━━━\n"
        f"⏳ This file will be automatically deleted after <b>{label}</b>.\n"
        "📥 Please forward it to your <b>Saved Messages</b> now so you don't lose it."
    )


async def send_file_warning_reply(
    bot: Bot,
    *,
    chat_id: int,
    file_message_id: int = 0,
    auto_delete_minutes: int = 0,
) -> int:
    """Send persistent Important Warning reply for a delivered file; returns warning message_id."""
    warning_text = format_file_warning_text(auto_delete_minutes)
    if not warning_text or bot is None or not chat_id:
        return 0
    send_fn = getattr(bot, "send_message", None)
    if not callable(send_fn):
        return 0
    sent_warn: Any = None
    try:
        kwargs: dict[str, Any] = {
            "chat_id": int(chat_id),
            "text": warning_text,
            "link_preview_options": _NO_PREVIEW,
        }
        if file_message_id > 0:
            kwargs["reply_to_message_id"] = int(file_message_id)
        sent_warn = await send_fn(**kwargs)
    except TypeError:
        try:
            sent_warn = await send_fn(
                chat_id=int(chat_id),
                text=warning_text,
                link_preview_options=_NO_PREVIEW,
            )
        except Exception as exc:
            logger.debug("Warning reply fallback skipped (chat=%s): %s", chat_id, type(exc).__name__)
            return 0
    except TelegramAPIError:
        if file_message_id > 0:
            try:
                sent_warn = await send_fn(
                    chat_id=int(chat_id),
                    text=warning_text,
                    link_preview_options=_NO_PREVIEW,
                )
            except Exception as exc:
                logger.debug("Warning reply retry skipped (chat=%s): %s", chat_id, type(exc).__name__)
                return 0
        else:
            return 0
    except Exception as exc:
        logger.debug("Warning reply skipped (chat=%s): %s", chat_id, type(exc).__name__)
        return 0
    return int(getattr(sent_warn, "message_id", 0) or 0)


def schedule_file_warning_reply(
    bot: Bot,
    *,
    chat_id: int,
    file_message_id: int,
    auto_delete_minutes: int,
    repos: DatabaseRepositories,
    shared_now: Any | None = None,
    delay_seconds: float = WARNING_NOTIFICATION_DELAY_SECONDS,
) -> asyncio.Task[int] | None:
    """Send Important Warning reply after ``delay_seconds`` (default 10s) in a non-blocking task.

    Persists the warning's ``pending_deletes`` entry with the exact same ``shared_now``
    timestamp as the delivered file so both delete together.
    """
    if bot is None or not chat_id or file_message_id <= 0 or auto_delete_minutes <= 0:
        return None
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return None

    ref_now = shared_now or utc_now()

    async def _send_delayed_warning() -> int:
        try:
            if delay_seconds > 0:
                await asyncio.sleep(float(delay_seconds))
            warn_id = await send_file_warning_reply(
                bot,
                chat_id=chat_id,
                file_message_id=file_message_id,
                auto_delete_minutes=auto_delete_minutes,
            )
            if warn_id > 0:
                try:
                    await schedule_message_deletion(
                        repos,
                        chat_id=chat_id,
                        message_id=warn_id,
                        minutes=auto_delete_minutes,
                        now=ref_now,
                    )
                except Exception as exc:
                    logger.warning(
                        "Failed to persist delayed warning auto-delete record (chat=%s msg=%s): %s",
                        chat_id,
                        warn_id,
                        type(exc).__name__,
                    )
            return warn_id
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug("Delayed warning reply skipped (chat=%s): %s", chat_id, type(exc).__name__)
            return 0

    task = loop.create_task(_send_delayed_warning())
    _bg_warning_tasks.add(task)
    task.add_done_callback(_bg_warning_tasks.discard)
    return task


def build_file_caption(doc: dict[str, Any], *, auto_delete_minutes: int = 0, is_vip: bool = False) -> str:
    """Build polished HTML caption for a delivered movie/file with optional auto-delete notice."""
    year_val = doc.get("year")
    year_suffix = f" ({year_val})" if year_val else ""
    langs_list = doc.get("languages") or []
    lang_text = ", ".join(str(lang).title() for lang in langs_list)
    lang_suffix = f" · Languages: {escape_html(lang_text)}" if lang_text else ""
    caption = (
        f"<b>🎬 {escape_html(doc.get('title', 'Movie'))}</b>{year_suffix}\n"
        "━━━━━━━━━━━━━━━━\n"
        f"▸ <b>Quality:</b> {escape_html(doc.get('quality', 'Unknown'))}{lang_suffix}\n"
        f"▸ <b>File:</b> <code>{escape_html(doc.get('file_name', ''))}</code>"
    )
    caption = append_auto_delete_notice(caption, auto_delete_minutes)
    if is_vip:
        return wrap_vip_royal_ui(caption, max_len=1020)
    return caption


async def resolve_auto_delete_minutes(
    repos: DatabaseRepositories,
    settings: Settings,
    user_id: int,
    *,
    is_privileged: bool = False,
) -> int:
    """Return delivered-file auto-delete minutes: 3 min for Free, 220 min for Premium/Admin."""
    free_minutes = max(0, int(getattr(settings, "auto_delete_minutes", 3) or 0))
    if free_minutes <= 0:
        return 0
    premium_minutes = int(getattr(settings, "premium_auto_delete_minutes", 220) or 0)
    if premium_minutes <= 0:
        return free_minutes
    if is_privileged:
        return premium_minutes
    try:
        prem = await repos.get_premium(int(user_id)) if hasattr(repos, "get_premium") else None
        if prem:
            return premium_minutes
    except Exception as exc:
        logger.debug("Auto-delete tier check failed for user=%s: %s", user_id, type(exc).__name__)
    return free_minutes


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def send_file_to_pm(
    bot: Bot,
    *,
    user_id: int,
    doc: dict[str, Any],
    settings: Settings,
    repos: DatabaseRepositories,
    cache: Any = None,
    protect_content: bool | None = None,
    warning_delay_seconds: float | None = None,
) -> dict[str, Any]:
    """Deliver an indexed movie/file strictly to a user's Private Chat (PM).

    Returns {"ok": bool, "reason": "sent" | "forbidden" | "failed", "message_id": int,
    "warning_msg_id": int, "warning_scheduled": bool, "warning_delay_seconds": float,
    "auto_delete_minutes": int}.
    Never dumps movie files into groups or leaks raw API errors.
    """
    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)
    target_uid = int(user_id)
    stream_url = ""
    stream_callback = ""
    fp = str(doc.get("fingerprint") or "").strip()[:56]
    file_token = fp[:32]
    owner_id = int(getattr(settings, "owner_id", 0) or 0)
    all_admins = {int(aid) for aid in (getattr(settings, "all_admin_ids", ()) or ())}
    is_privileged = (owner_id > 0 and target_uid == owner_id) or target_uid in all_admins
    if is_privileged:
        stream_url = build_watch_url(settings, doc=doc, user_id=target_uid)
    if not stream_url and fp:
        stream_callback = build_callback_data("stream", fp)

    stream_enabled = True
    try:
        u_doc = await repos.get_user(target_uid) if hasattr(repos, "get_user") and callable(repos.get_user) else None
        if isinstance(u_doc, dict) and "stream_online_enabled" in u_doc:
            stream_enabled = bool(u_doc.get("stream_online_enabled", True))
        elif hasattr(repos, "is_user_stream_online_enabled") and callable(repos.is_user_stream_online_enabled):
            s_val = await repos.is_user_stream_online_enabled(target_uid)
            if isinstance(s_val, bool):
                stream_enabled = s_val
    except Exception:
        stream_enabled = True

    if not stream_enabled:
        stream_url = ""
        stream_callback = ""

    vip = await is_user_vip(repos, target_uid)
    delivery_kb = file_delivery_keyboard(
        movie_group=ident["movie_group"],
        update_channel=ident["update_channel"],
        stream_url=stream_url,
        stream_callback=stream_callback,
        file_token=file_token,
        expanded=False,
        is_vip=vip,
    )
    auto_delete_minutes = await resolve_auto_delete_minutes(
        repos,
        settings,
        target_uid,
        is_privileged=is_privileged,
    )
    caption = build_file_caption(doc, auto_delete_minutes=auto_delete_minutes, is_vip=vip)

    user_protect = (
        bool(protect_content)
        if protect_content is not None
        else await resolve_user_protect_content(repos, target_uid, cache=cache)
    )
    effective_protect = bool(get_protect_content_enabled() or user_protect)
    extra_protect = {"protect_content": True} if effective_protect else {}
    sent_msg: Any = None
    try:
        sent_msg = await bot.copy_message(
            chat_id=target_uid,
            from_chat_id=int(doc["channel_id"]),
            message_id=int(doc["message_id"]),
            caption=caption,
            reply_markup=delivery_kb,
            **extra_protect,
        )
    except TelegramForbiddenError:
        logger.info("PM delivery blocked (user=%s has not started bot in PM).", target_uid)
        return {"ok": False, "reason": "forbidden", "message_id": 0, "warning_msg_id": 0, "auto_delete_minutes": auto_delete_minutes}
    except TelegramAPIError:
        try:
            if doc.get("media_type") == "video":
                sent_msg = await bot.send_video(
                    target_uid,
                    str(doc["file_id"]),
                    caption=caption,
                    reply_markup=delivery_kb,
                    **extra_protect,
                )
            else:
                sent_msg = await bot.send_document(
                    target_uid,
                    str(doc["file_id"]),
                    caption=caption,
                    reply_markup=delivery_kb,
                    **extra_protect,
                )
        except TelegramForbiddenError:
            logger.info("PM fallback delivery blocked (user=%s has not started bot in PM).", target_uid)
            return {"ok": False, "reason": "forbidden", "message_id": 0, "warning_msg_id": 0, "auto_delete_minutes": auto_delete_minutes}
        except TelegramAPIError as exc:
            logger.warning("PM file delivery failed for fp=%s: %s", doc.get("fingerprint"), type(exc).__name__)
            return {"ok": False, "reason": "failed", "message_id": 0, "warning_msg_id": 0, "auto_delete_minutes": auto_delete_minutes}

    await repos.increment_file_access(str(doc["fingerprint"]))
    if hasattr(repos, "increment_user_files_received") and callable(repos.increment_user_files_received):
        try:
            await repos.increment_user_files_received(target_uid)
        except Exception:
            pass

    msg_id = int(getattr(sent_msg, "message_id", 0) or 0)
    if msg_id > 0:
        await react_with_like(bot, target_uid, msg_id)

    warning_msg_id = 0
    warning_scheduled = False
    effective_warning_delay = 0.0
    if msg_id > 0 and auto_delete_minutes > 0:
        shared_now = utc_now()
        try:
            await schedule_message_deletion(
                repos,
                chat_id=target_uid,
                message_id=msg_id,
                minutes=auto_delete_minutes,
                now=shared_now,
            )
        except Exception as exc:
            logger.warning(
                "Failed to persist auto-delete record (chat=%s msg=%s): %s",
                target_uid,
                msg_id,
                type(exc).__name__,
            )
        resolved_delay = (
            WARNING_NOTIFICATION_DELAY_SECONDS
            if warning_delay_seconds is None
            else max(0.0, float(warning_delay_seconds))
        )
        if resolved_delay > 0:
            task = schedule_file_warning_reply(
                bot,
                chat_id=target_uid,
                file_message_id=msg_id,
                auto_delete_minutes=auto_delete_minutes,
                repos=repos,
                shared_now=shared_now,
                delay_seconds=resolved_delay,
            )
            if task is not None:
                warning_scheduled = True
                effective_warning_delay = resolved_delay
        if not warning_scheduled:
            warning_msg_id = await send_file_warning_reply(
                bot,
                chat_id=target_uid,
                file_message_id=msg_id,
                auto_delete_minutes=auto_delete_minutes,
            )
            if warning_msg_id > 0:
                try:
                    await schedule_message_deletion(
                        repos,
                        chat_id=target_uid,
                        message_id=warning_msg_id,
                        minutes=auto_delete_minutes,
                        now=shared_now,
                    )
                except Exception as exc:
                    logger.warning(
                        "Failed to persist warning auto-delete record (chat=%s msg=%s): %s",
                        target_uid,
                        warning_msg_id,
                        type(exc).__name__,
                    )
    return {
        "ok": True,
        "reason": "sent",
        "message_id": msg_id,
        "warning_msg_id": warning_msg_id,
        "warning_scheduled": warning_scheduled,
        "warning_delay_seconds": effective_warning_delay,
        "auto_delete_minutes": auto_delete_minutes,
    }


async def deliver_indexed_file(
    bot: Bot,
    *,
    chat_id: int,
    doc: dict[str, Any],
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
    fallback_message: Message | None = None,
) -> bool:
    """Backward-compatible wrapper delivering strictly to PM (chat_id should be user_id)."""
    res = await send_file_to_pm(
        bot,
        user_id=chat_id,
        doc=doc,
        settings=settings,
        repos=repos,
    )
    if not res["ok"] and res["reason"] == "failed" and fallback_message is not None:
        try:
            await fallback_message.answer(t("file_not_found"))
        except TelegramAPIError:
            pass
    return bool(res["ok"])

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
