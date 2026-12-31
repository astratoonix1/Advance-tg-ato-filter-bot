# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin Panel dynamic button-based Free Trial configuration (Minutes/Hours/Days)."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from database.repositories import DatabaseRepositories
from keyboards.admin_kb import admin_trial_cancel_keyboard, admin_trial_keyboard
from utils.log_channel import LogChannelService
from utils.time_utils import format_duration
from utils.ui import render_screen

router = Router(name="admin_trial")

_VALID_UNITS = ("minutes", "hours", "days")
_UNIT_LABELS = {
    "minutes": ("Minute", "Minutes"),
    "hours": ("Hour", "Hours"),
    "days": ("Day", "Days"),
}
_UNIT_MAX = {
    "minutes": 10080,  # up to 7 days in minutes
    "hours": 720,      # up to 30 days in hours
    "days": 365,       # up to 1 year
}


class TrialConfigForm(StatesGroup):
    waiting_value = State()


def _format_trial_duration_label(unit: str, value: int, duration_seconds: int) -> str:
    if value <= 0 or duration_seconds <= 0:
        return "Not configured"
    singular, plural = _UNIT_LABELS.get(unit, ("Day", "Days"))
    unit_word = singular if value == 1 else plural
    return f"{value} {unit_word} ({format_duration(duration_seconds)})"


async def _render_trial_screen(repos: DatabaseRepositories) -> tuple[str, object]:
    cfg = await repos.get_free_trial_config()
    enabled = bool(cfg.get("enabled", False))
    unit = str(cfg.get("unit") or "days")
    value = int(cfg.get("value") or 0)
    duration_seconds = int(cfg.get("duration_seconds") or 0)
    daily_limit = int(cfg.get("daily_limit") or 0)

    status_text = "🟢 ON (Active)" if enabled else "🔴 OFF (Inactive)"
    duration_text = _format_trial_duration_label(unit, value, duration_seconds)
    limit_text = f"{daily_limit} credits/day" if daily_limit > 0 else "Default Premium Daily Limit"

    text = (
        "<b>🎁 Free Trial Control</b>\n\n"
        f"• Status: <b>{status_text}</b>\n"
        f"• Duration: <b>{duration_text}</b>\n"
        f"• Daily Credits: <b>{limit_text}</b>\n\n"
        "Select a duration unit below (<b>Minutes</b>, <b>Hours</b>, or <b>Days</b>), "
        "then send a positive number.\n"
        "Eligible users without an active paid plan receive a one-time Free Trial automatically."
    )
    kb = admin_trial_keyboard(enabled=enabled, unit=unit)
    return text, kb


@router.callback_query(F.data == "admin:trial")
async def cb_trial_menu(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    state: FSMContext | None = None,
) -> None:
    if state is not None:
        await state.clear()
    text, kb = await _render_trial_screen(repos)
    await render_screen(callback, text=text, reply_markup=kb, photo=None, preserve_media=True)
    await callback.answer()


@router.callback_query(F.data.startswith("admin:trial:unit:"))
async def cb_trial_pick_unit(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    unit = (callback.data or "").split("admin:trial:unit:", 1)[1].strip().lower()
    if unit not in _VALID_UNITS:
        await callback.answer("Invalid trial unit.", show_alert=True)
        return
    await state.set_state(TrialConfigForm.waiting_value)
    await state.update_data(trial_unit=unit)
    _, plural = _UNIT_LABELS[unit]
    max_val = _UNIT_MAX[unit]
    example = "1" if unit == "minutes" else ("2" if unit == "hours" else "3")
    prompt = (
        f"<b>🎁 Set Free Trial ({plural})</b>\n\n"
        f"Send a positive whole number of <b>{plural.lower()}</b> (1 to {max_val}).\n"
        f"Example: send <code>{example}</code> to activate a <b>{example} {plural[:-1] if example == '1' else plural}</b> Free Trial.\n\n"
        "Send /cancel to abort."
    )
    await render_screen(callback, text=prompt, reply_markup=admin_trial_cancel_keyboard(), photo=None, preserve_media=True)
    await callback.answer()


@router.message(TrialConfigForm.waiting_value, Command("cancel"))
async def cmd_trial_cancel(
    message: Message,
    repos: DatabaseRepositories,
    state: FSMContext,
) -> None:
    await state.clear()
    text, kb = await _render_trial_screen(repos)
    await message.answer(f"Cancelled.\n\n{text}", reply_markup=kb)


@router.message(TrialConfigForm.waiting_value)
async def msg_trial_value(
    message: Message,
    repos: DatabaseRepositories,
    state: FSMContext,
    cache=None,
    log_channel: LogChannelService | None = None,
) -> None:
    raw = (message.text or "").strip()
    if raw.lower() == "/cancel":
        await state.clear()
        text, kb = await _render_trial_screen(repos)
        await message.answer(f"Cancelled.\n\n{text}", reply_markup=kb)
        return

    data = await state.get_data()
    unit = str(data.get("trial_unit") or "days").strip().lower()
    if unit not in _VALID_UNITS:
        unit = "days"
    max_val = _UNIT_MAX[unit]
    _, plural = _UNIT_LABELS[unit]

    if not raw.isdigit():
        await message.answer(
            f"⚠️ Please send a valid positive whole number of {plural.lower()} (1–{max_val}), or /cancel.",
            reply_markup=admin_trial_cancel_keyboard(),
        )
        return
    value = int(raw)
    if value < 1 or value > max_val:
        await message.answer(
            f"⚠️ Value must be between <b>1</b> and <b>{max_val}</b> {plural.lower()}. Please try again or /cancel.",
            reply_markup=admin_trial_cancel_keyboard(),
        )
        return

    existing = await repos.get_free_trial_config()
    saved = await repos.set_free_trial_config(
        enabled=True,
        unit=unit,
        value=value,
        daily_limit=int(existing.get("daily_limit") or 0),
    )
    if cache is not None:
        try:
            await cache.delete("free_trial_config")
        except Exception:
            pass
    await state.clear()

    actor_id = message.from_user.id if message.from_user else 0
    dur_label = _format_trial_duration_label(unit, value, int(saved["duration_seconds"]))
    await repos.log_activity(
        "admin_trial_config",
        actor_id=actor_id,
        details={"enabled": True, "unit": unit, "value": value, "duration_seconds": saved["duration_seconds"]},
    )
    if log_channel is not None and actor_id:
        await log_channel.admin_action(actor_id, f"Set Free Trial: ON ({dur_label})")

    text, kb = await _render_trial_screen(repos)
    await message.answer(f"✅ Free Trial updated to <b>{dur_label}</b> and enabled.\n\n{text}", reply_markup=kb)


@router.callback_query(F.data == "admin:trial:toggle")
async def cb_trial_toggle(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    cache=None,
    log_channel: LogChannelService | None = None,
) -> None:
    cfg = await repos.get_free_trial_config()
    duration_seconds = int(cfg.get("duration_seconds") or 0)
    currently_enabled = bool(cfg.get("enabled", False))
    if not currently_enabled and duration_seconds <= 0:
        await callback.answer(
            "Please select Minutes, Hours, or Days first to set trial duration.",
            show_alert=True,
        )
        return

    new_enabled = not currently_enabled
    await repos.set_free_trial_config(
        enabled=new_enabled,
        unit=str(cfg.get("unit") or "days"),
        value=int(cfg.get("value") or 0),
        daily_limit=int(cfg.get("daily_limit") or 0),
    )
    if cache is not None:
        try:
            await cache.delete("free_trial_config")
        except Exception:
            pass
    actor_id = callback.from_user.id if callback.from_user else 0
    state_label = "ON" if new_enabled else "OFF"
    await repos.log_activity(
        "admin_trial_toggle",
        actor_id=actor_id,
        details={"enabled": new_enabled},
    )
    if log_channel is not None and actor_id:
        await log_channel.admin_action(actor_id, f"Free Trial toggled {state_label}")

    text, kb = await _render_trial_screen(repos)
    await render_screen(callback, text=text, reply_markup=kb, photo=None, preserve_media=True)
    await callback.answer(f"Free Trial: {state_label}")


@router.callback_query(F.data == "admin:trial:reset")
async def cb_trial_reset(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    state: FSMContext | None = None,
    cache=None,
    log_channel: LogChannelService | None = None,
) -> None:
    if state is not None:
        await state.clear()
    await repos.set_free_trial_config(enabled=False, unit="days", value=0, daily_limit=0)
    if cache is not None:
        try:
            await cache.delete("free_trial_config")
        except Exception:
            pass
    actor_id = callback.from_user.id if callback.from_user else 0
    await repos.log_activity("admin_trial_reset", actor_id=actor_id, details={"enabled": False})
    if log_channel is not None and actor_id:
        await log_channel.admin_action(actor_id, "Free Trial disabled and reset")

    text, kb = await _render_trial_screen(repos)
    await render_screen(callback, text=text, reply_markup=kb, photo=None, preserve_media=True)
    await callback.answer("Free Trial disabled and reset.", show_alert=True)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
