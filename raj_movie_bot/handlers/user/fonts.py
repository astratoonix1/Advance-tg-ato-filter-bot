# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Interactive 🔤 Font Style generator converting user text into 14 Unicode fonts."""

from __future__ import annotations

from typing import Callable

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, LinkPreviewOptions, Message

from keyboards.user_kb import font_style_prompt_keyboard, font_style_result_keyboard, more_menu_keyboard
from localization.manager import tr
from utils.fonts import convert_all_fonts
from utils.security import escape_html
from utils.telegram_ui import safe_edit_or_send

router = Router(name="user_fonts")
Translator = Callable[..., str]
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
_MAX_INPUT_LEN = 120


class FontStyleForm(StatesGroup):
    waiting_text = State()


def format_font_styles_reply(raw_text: str, t: Translator | None = None) -> str:
    """Format 14 converted Unicode fonts with 1-tap copy <code> tags."""
    cleaned = str(raw_text or "").strip()[:_MAX_INPUT_LEN]
    header = tr(
        t,
        "font_result_header",
        "<b>🔤 Stylish Fonts for:</b> <code>{source}</code>\n"
        "<i>Tap any style below to copy instantly.</i>\n",
        source=escape_html(cleaned),
    )
    lines = [header]
    for label, converted in convert_all_fonts(cleaned):
        lines.append(f"<b>{escape_html(label)}:</b> <code>{escape_html(converted)}</code>")
    return "\n".join(lines)


@router.callback_query(F.data == "menu:fonts")
async def cb_fonts_menu(
    callback: CallbackQuery,
    state: FSMContext,
    t: Translator,
) -> None:
    await state.set_state(FontStyleForm.waiting_text)
    prompt = tr(
        t,
        "font_prompt_text",
        "<b>🔤 𝗙𝗢𝗡𝗧 𝗦𝗧𝗬𝗟𝗘 𝗚𝗘𝗡𝗘𝗥𝗔𝗧𝗢𝗥</b>\n━━━━━━━━━━━━━━━━\n"
        "Send any text (name, bio, caption, etc.) to convert it into stylish fonts.\n"
        "Send /cancel or tap Back to exit.",
    )
    await safe_edit_or_send(callback, prompt, reply_markup=font_style_prompt_keyboard(t))
    await callback.answer()


@router.message(FontStyleForm.waiting_text, Command("cancel"))
async def cmd_fonts_cancel(
    message: Message,
    state: FSMContext,
    t: Translator,
) -> None:
    await state.clear()
    await message.answer(
        tr(t, "font_cancelled_text", "Font Style generator closed."),
        reply_markup=more_menu_keyboard(t),
        link_preview_options=_NO_PREVIEW,
    )


@router.message(FontStyleForm.waiting_text)
async def msg_fonts_convert(
    message: Message,
    state: FSMContext,
    t: Translator,
) -> None:
    raw = (message.text or "").strip()
    if raw.lower() == "/cancel":
        await state.clear()
        await message.answer(
            tr(t, "font_cancelled_text", "Font Style generator closed."),
            reply_markup=more_menu_keyboard(t),
            link_preview_options=_NO_PREVIEW,
        )
        return
    if not raw:
        await message.answer(
            tr(t, "font_empty_text", "Please send some text (letters or numbers) to convert, or send /cancel."),
            reply_markup=font_style_prompt_keyboard(t),
            link_preview_options=_NO_PREVIEW,
        )
        return

    await state.clear()
    reply_text = format_font_styles_reply(raw, t)
    await message.answer(
        reply_text,
        reply_markup=font_style_result_keyboard(t),
        link_preview_options=_NO_PREVIEW,
    )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
