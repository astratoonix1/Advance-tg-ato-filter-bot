# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin Interactive Broadcast Wizard (FSM) with Users + Groups support and legacy reply mode."""

from __future__ import annotations

import logging
import re
from typing import Any

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from keyboards.admin_kb import (
    broadcast_after_button_keyboard,
    broadcast_button_prompt_keyboard,
    broadcast_cancel_only_keyboard,
    broadcast_preview_keyboard,
    broadcast_skip_cancel_keyboard,
    broadcast_target_keyboard,
    build_broadcast_markup,
)
from services.broadcaster import BroadcasterService
from utils.security import escape_html

logger = logging.getLogger(__name__)
router = Router(name="admin_broadcast")

_TARGET_LABELS: dict[str, str] = {
    "users": "Users Only",
    "groups": "Groups Only",
    "both": "Both (Users + Groups)",
}

_URL_RE = re.compile(r"^(https?://|tg://)\S+$", re.IGNORECASE)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class BroadcastWizard(StatesGroup):
    choosing_target = State()
    waiting_media = State()
    waiting_text = State()
    button_prompt = State()
    waiting_button_title = State()
    waiting_button_url = State()
    after_button = State()
    preview = State()


def is_valid_broadcast_url(raw_url: str) -> bool:
    """Allow only well-formed http://, https://, or tg:// links with no spaces."""
    url = (raw_url or "").strip()
    return bool(_URL_RE.match(url))


def format_broadcast_summary(report: dict[str, Any]) -> str:
    """Format final broadcast report with separate Users and Groups counters."""
    target_label = _TARGET_LABELS.get(str(report.get("target") or "users"), "Users Only")
    users_sent = int(report.get("users_sent", report.get("sent", 0)) or 0)
    users_failed = int(report.get("users_failed", report.get("failed", 0)) or 0)
    users_blocked = int(report.get("users_blocked", report.get("blocked", 0)) or 0)
    groups_sent = int(report.get("groups_sent", 0) or 0)
    groups_failed = int(report.get("groups_failed", 0) or 0)
    groups_blocked = int(report.get("groups_blocked", 0) or 0)
    return (
        f"<b>✅ 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧 𝗖𝗢𝗠𝗣𝗟𝗘𝗧𝗘</b> (<code>{report['broadcast_id']}</code>)\n━━━━━━━━━━━━━━━━\n"
        f"▸ Target: <b>{target_label}</b>\n"
        f"▸ Users: <b>{users_sent} sent / {users_failed} failed</b> (blocked: {users_blocked})\n"
        f"▸ Groups: <b>{groups_sent} sent / {groups_failed} failed</b> (kicked/blocked: {groups_blocked})"
    )


async def _start_wizard_message(target: Message | CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(BroadcastWizard.choosing_target)
    await state.update_data(
        target="users",
        photo_file_id=None,
        video_file_id=None,
        text="",
        buttons=[],
        pending_button_title="",
    )
    prompt = (
        "<b>📣 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧 𝗪𝗜𝗭𝗔𝗥𝗗 — 𝗦𝗧𝗘𝗣 𝟭/𝟲</b>\n━━━━━━━━━━━━━━━━\n"
        "Broadcast kisko bhejna hai?"
    )
    kb = broadcast_target_keyboard()
    if isinstance(target, CallbackQuery):
        await target.answer()
        if target.message:
            await target.message.answer(prompt, reply_markup=kb)
    else:
        await target.answer(prompt, reply_markup=kb)


async def _send_text_step(message: Message, state: FSMContext) -> None:
    await state.set_state(BroadcastWizard.waiting_text)
    await message.answer(
        "<b>📝 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧 𝗪𝗜𝗭𝗔𝗥𝗗 — 𝗦𝗧𝗘𝗣 𝟯/𝟲</b>\n━━━━━━━━━━━━━━━━\n"
        "Ab broadcast ka message/caption likh kar bhejo (ya Skip dabao).",
        reply_markup=broadcast_skip_cancel_keyboard("text"),
    )


async def _send_button_prompt_step(message: Message, state: FSMContext) -> None:
    await state.set_state(BroadcastWizard.button_prompt)
    await message.answer(
        "<b>🔘 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧 𝗪𝗜𝗭𝗔𝗥𝗗 — 𝗦𝗧𝗘𝗣 𝟰/𝟲</b>\n━━━━━━━━━━━━━━━━\n"
        "Kya aap is broadcast mein koi Inline Button add karna chahte ho?",
        reply_markup=broadcast_button_prompt_keyboard(),
    )


async def _send_preview_media_or_text(
    message: Message,
    *,
    photo_id: str | None,
    video_id: str | None,
    text: str,
    markup: Any | None,
    use_plain_fallback: bool = False,
) -> None:
    kwargs: dict[str, Any] = {"reply_markup": markup}
    if use_plain_fallback:
        kwargs["parse_mode"] = None
    if photo_id:
        await message.answer_photo(photo=photo_id, caption=text or None, **kwargs)
    elif video_id:
        await message.answer_video(video=video_id, caption=text or None, **kwargs)
    else:
        await message.answer(text=text, **kwargs)


async def _show_preview(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    target = str(data.get("target") or "users")
    photo_id = data.get("photo_file_id")
    video_id = data.get("video_file_id")
    text = str(data.get("text") or "")
    buttons = list(data.get("buttons") or [])
    markup = build_broadcast_markup(buttons)

    if not photo_id and not video_id and not text.strip():
        await state.set_state(BroadcastWizard.waiting_text)
        await message.answer(
            "⚠️ Kam se kam <b>photo/video</b> ya <b>text</b> zaroori hai! "
            "Kripya broadcast ka message bhejo.",
            reply_markup=broadcast_skip_cancel_keyboard("text"),
        )
        return

    await state.set_state(BroadcastWizard.preview)
    target_label = _TARGET_LABELS.get(target, "Users Only")
    await message.answer(
        f"<b>👀 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧 𝗣𝗥𝗘𝗩𝗜𝗘𝗪 — 𝗦𝗧𝗘𝗣 𝟲/𝟲</b>\n━━━━━━━━━━━━━━━━\n"
        f"Target: <b>{target_label}</b>\n"
        f"Buttons: <b>{len(buttons)}</b>\n\n"
        "Neeche exact preview hai 👇"
    )

    preview_error: str | None = None
    try:
        try:
            await _send_preview_media_or_text(
                message,
                photo_id=photo_id,
                video_id=video_id,
                text=text,
                markup=markup,
                use_plain_fallback=False,
            )
        except Exception as first_exc:
            logger.warning("Broadcast preview failed (%s); retrying with parse_mode=None.", first_exc)
            try:
                await _send_preview_media_or_text(
                    message,
                    photo_id=photo_id,
                    video_id=video_id,
                    text=text,
                    markup=markup,
                    use_plain_fallback=True,
                )
            except Exception as second_exc:
                logger.error("Broadcast preview fallback also failed: %s", second_exc)
                preview_error = f"{type(second_exc).__name__}: {second_exc}"
    finally:
        if preview_error:
            await message.answer(
                f"⚠️ Preview render error:\n<code>{escape_html(preview_error[:500])}</code>\n\n"
                "Aap phir bhi broadcast bhej sakte ho ya Cancel kar sakte ho:",
                reply_markup=broadcast_preview_keyboard(),
            )
        else:
            await message.answer(
                "Confirm karne ke liye <b>Send Broadcast</b> dabao:",
                reply_markup=broadcast_preview_keyboard(),
            )


@router.message(Command("broadcast"))
async def cmd_broadcast(
    message: Message,
    bot: Bot,
    broadcaster: BroadcasterService,
    state: FSMContext,
) -> None:
    """Start the interactive Broadcast Wizard (or copy/forward when replying to a message)."""
    if message.reply_to_message:
        parts = (message.text or "").split()
        forward = len(parts) >= 2 and parts[1].lower() in ("forward", "fwd")
        status_msg = await message.answer("📣 Broadcast started...")
        report = await broadcaster.broadcast_message(
            bot=bot,
            source_message=message.reply_to_message,
            admin_id=message.from_user.id,
            forward=forward,
        )
        await status_msg.edit_text(
            f"<b>✅ 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧 𝗖𝗢𝗠𝗣𝗟𝗘𝗧𝗘</b> (<code>{report['broadcast_id']}</code>)\n━━━━━━━━━━━━━━━━\n"
            f"▸ Targets: <b>{report['total']}</b>\n"
            f"▸ Delivered: <b>{report['sent']}</b>\n"
            f"▸ Blocked: <b>{report['blocked']}</b>\n"
            f"▸ Failed: <b>{report['failed']}</b>"
        )
        return

    await _start_wizard_message(message, state)


@router.callback_query(F.data == "admin:broadcast")
async def cb_open_broadcast_wizard(callback: CallbackQuery, state: FSMContext) -> None:
    """Launch the interactive Broadcast Wizard from the Admin Panel."""
    await _start_wizard_message(callback, state)


@router.callback_query(F.data == "bc:cancel")
async def cb_broadcast_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer("Broadcast cancelled.")
    if callback.message:
        await callback.message.answer("❌ Broadcast cancelled.")


@router.message(Command("cancel"), BroadcastWizard.choosing_target)
@router.message(Command("cancel"), BroadcastWizard.waiting_media)
@router.message(Command("cancel"), BroadcastWizard.waiting_text)
@router.message(Command("cancel"), BroadcastWizard.button_prompt)
@router.message(Command("cancel"), BroadcastWizard.waiting_button_title)
@router.message(Command("cancel"), BroadcastWizard.waiting_button_url)
@router.message(Command("cancel"), BroadcastWizard.after_button)
@router.message(Command("cancel"), BroadcastWizard.preview)
async def cmd_broadcast_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("❌ Broadcast cancelled.")


@router.callback_query(F.data.startswith("bc:tgt:"))
async def cb_broadcast_target(callback: CallbackQuery, state: FSMContext) -> None:
    parts = (callback.data or "").split(":")
    target = parts[2] if len(parts) >= 3 else ""
    if target not in _TARGET_LABELS:
        await callback.answer("Invalid target.", show_alert=True)
        return
    await state.update_data(target=target)
    await state.set_state(BroadcastWizard.waiting_media)
    await callback.answer(f"Target: {_TARGET_LABELS[target]}")
    if callback.message:
        await callback.message.answer(
            f"✅ Target selected: <b>{_TARGET_LABELS[target]}</b>\n\n"
            "<b>📸 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧 𝗪𝗜𝗭𝗔𝗥𝗗 — 𝗦𝗧𝗘𝗣 𝟮/𝟲</b>\n━━━━━━━━━━━━━━━━\n"
            "Broadcast ke liye photo ya video bhejo (ya bina photo ke bhejne ke liye Skip dabao).",
            reply_markup=broadcast_skip_cancel_keyboard("media"),
        )


@router.callback_query(F.data == "bc:skip:media")
async def cb_broadcast_skip_media(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(photo_file_id=None, video_file_id=None)
    await callback.answer("Media skipped.")
    if callback.message:
        await _send_text_step(callback.message, state)


@router.message(BroadcastWizard.waiting_media, F.photo)
async def msg_broadcast_photo(message: Message, state: FSMContext) -> None:
    file_id = message.photo[-1].file_id
    await state.update_data(photo_file_id=file_id, video_file_id=None)
    await message.answer("✅ Photo saved!")
    await _send_text_step(message, state)


@router.message(BroadcastWizard.waiting_media, F.video)
async def msg_broadcast_video(message: Message, state: FSMContext) -> None:
    file_id = message.video.file_id
    await state.update_data(video_file_id=file_id, photo_file_id=None)
    await message.answer("✅ Video saved!")
    await _send_text_step(message, state)


@router.message(BroadcastWizard.waiting_media)
async def msg_broadcast_media_invalid(message: Message) -> None:
    await message.answer(
        "⚠️ Kripya ek <b>photo</b> ya <b>video</b> bhejo, ya <b>Skip</b> dabao.",
        reply_markup=broadcast_skip_cancel_keyboard("media"),
    )


@router.callback_query(F.data == "bc:skip:text")
async def cb_broadcast_skip_text(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if not data.get("photo_file_id") and not data.get("video_file_id"):
        await callback.answer(
            "Kam se kam photo/video ya text zaroori hai!",
            show_alert=True,
        )
        return
    await state.update_data(text="")
    await callback.answer("Text skipped.")
    if callback.message:
        await _send_button_prompt_step(callback.message, state)


@router.message(BroadcastWizard.waiting_text, F.text)
async def msg_broadcast_text(message: Message, state: FSMContext) -> None:
    text = (getattr(message, "html_text", None) or message.text or "").strip()
    if not text:
        await message.answer(
            "⚠️ Khali message allowed nahi hai. Text likh kar bhejo ya Skip dabao.",
            reply_markup=broadcast_skip_cancel_keyboard("text"),
        )
        return
    await state.update_data(text=text)
    await _send_button_prompt_step(message, state)


@router.message(BroadcastWizard.waiting_text)
async def msg_broadcast_text_invalid(message: Message) -> None:
    await message.answer(
        "⚠️ Kripya broadcast ka <b>text message/caption</b> bhejo, ya <b>Skip</b> dabao.",
        reply_markup=broadcast_skip_cancel_keyboard("text"),
    )


@router.callback_query(F.data == "bc:skip:buttons")
async def cb_broadcast_skip_buttons(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer("Opening preview...")
    if callback.message:
        await _show_preview(callback.message, state)


@router.callback_query(F.data == "bc:btn:add")
async def cb_broadcast_add_button(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BroadcastWizard.waiting_button_title)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "<b>✏️ 𝗦𝗧𝗘𝗣 𝟱/𝟲 — 𝗕𝗨𝗧𝗧𝗢𝗡 𝗧𝗜𝗧𝗟𝗘</b>\n━━━━━━━━━━━━━━━━\n"
            "Button ka title bhejo (e.g., <code>🚀 Start Tonny Bot</code>):",
            reply_markup=broadcast_cancel_only_keyboard(),
        )


@router.message(BroadcastWizard.waiting_button_title, F.text)
async def msg_broadcast_button_title(message: Message, state: FSMContext) -> None:
    title = (message.text or "").strip()
    if not title or len(title) > 64:
        await message.answer(
            "⚠️ Button title 1 se 64 characters ke beech hona chahiye. Dobara bhejo:",
            reply_markup=broadcast_cancel_only_keyboard(),
        )
        return
    await state.update_data(pending_button_title=title)
    await state.set_state(BroadcastWizard.waiting_button_url)
    await message.answer(
        f"🔗 Ab <b>{escape_html(title)}</b> button ka URL link bhejo.\n"
        "(Link <code>http://</code>, <code>https://</code>, ya <code>tg://</code> se start hona chahiye.)",
        reply_markup=broadcast_cancel_only_keyboard(),
    )


@router.message(BroadcastWizard.waiting_button_url, F.text)
async def msg_broadcast_button_url(message: Message, state: FSMContext) -> None:
    raw_url = (message.text or "").strip()
    if not is_valid_broadcast_url(raw_url):
        await message.answer(
            "⚠️ Invalid URL! Link <code>http://</code>, <code>https://</code>, ya <code>tg://</code> "
            "se start hona chahiye (aur spaces nahi hone chahiye). Dubara bhejo:",
            reply_markup=broadcast_cancel_only_keyboard(),
        )
        return

    data = await state.get_data()
    title = str(data.get("pending_button_title") or "Link").strip()
    buttons = list(data.get("buttons") or [])
    buttons.append({"text": title, "url": raw_url})
    await state.update_data(buttons=buttons, pending_button_title="")
    await state.set_state(BroadcastWizard.after_button)
    await message.answer(
        f"✅ Button add ho gaya: <b>{escape_html(title)}</b> (Total: {len(buttons)})\n\n"
        "Aage kya karna hai?",
        reply_markup=broadcast_after_button_keyboard(),
    )


@router.callback_query(F.data == "bc:preview")
async def cb_broadcast_preview(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer("Generating preview...")
    if callback.message:
        await _show_preview(callback.message, state)


@router.callback_query(F.data == "bc:send")
async def cb_broadcast_send(
    callback: CallbackQuery,
    bot: Bot,
    broadcaster: BroadcasterService,
    state: FSMContext,
) -> None:
    data = await state.get_data()
    target = str(data.get("target") or "users")
    photo_id = data.get("photo_file_id")
    video_id = data.get("video_file_id")
    text = str(data.get("text") or "")
    buttons = list(data.get("buttons") or [])

    if not photo_id and not video_id and not text.strip():
        await callback.answer("Nothing to broadcast! Start again.", show_alert=True)
        await state.clear()
        return

    await state.clear()
    await callback.answer("Broadcast started!")
    status_msg = None
    if callback.message:
        status_msg = await callback.message.answer("📣 Broadcast started...")

    try:
        report = await broadcaster.broadcast_payload(
            bot=bot,
            admin_id=callback.from_user.id,
            target=target,
            photo_file_id=photo_id,
            video_file_id=video_id,
            text=text,
            reply_markup=build_broadcast_markup(buttons),
        )
        summary = format_broadcast_summary(report)
    except Exception as exc:
        logger.exception("Broadcast wizard send failed: %s", exc)
        summary = "❌ Broadcast failed due to an unexpected error. Check logs and try again."

    if status_msg is not None:
        await status_msg.edit_text(summary)
    elif callback.message:
        await callback.message.answer(summary)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
