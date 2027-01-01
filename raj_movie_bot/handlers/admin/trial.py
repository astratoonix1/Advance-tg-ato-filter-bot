# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin Panel dynamic button-based Free Trial configuration (Minutes/Hours/Days)."""

from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from database.repositories import DatabaseRepositories
from keyboards.admin_kb import (
    TRIAL_LIMIT_PRESETS,
    admin_trial_cancel_keyboard,
    admin_trial_keyboard,
    admin_trial_limit_keyboard,
)
from utils.log_channel import LogChannelService
from utils.time_utils import format_duration
from utils.ui import render_screen

logger = logging.getLogger(__name__)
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


_MIN_DAILY_LIMIT = 1
_MAX_DAILY_LIMIT = 100000


class TrialConfigForm(StatesGroup):
    waiting_value = State()
    waiting_daily_limit = State()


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
    daily_limit = int(cfg.get("daily_search_limit") or cfg.get("daily_limit") or 0)

    status_text = "🟢 ON (Active)" if enabled else "🔴 OFF (Inactive)"
    duration_text = _format_trial_duration_label(unit, value, duration_seconds)
    limit_text = f"{daily_limit} searches/day" if daily_limit > 0 else "Default Premium Daily Limit"

    text = (
        "<b>🎁 𝗙𝗥𝗘𝗘 𝗧𝗥𝗜𝗔𝗟 𝗖𝗢𝗡𝗧𝗥𝗢𝗟</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ Status: <b>{status_text}</b>\n"
        f"▸ Duration: <b>{duration_text}</b>\n"
        f"▸ Daily Search Limit: <b>{limit_text}</b>\n\n"
        "Select a duration unit below (<b>Minutes</b>, <b>Hours</b>, or <b>Days</b>), "
        "enter the duration, then choose or type the custom <b>daily search limit</b>.\n"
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
        f"<b>🎁 𝗦𝗘𝗧 𝗙𝗥𝗘𝗘 𝗧𝗥𝗜𝗔𝗟 ({plural})</b>\n━━━━━━━━━━━━━━━━\n"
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


async def _finalize_trial_config(
    *,
    repos: DatabaseRepositories,
    state: FSMContext,
    actor_id: int,
    unit: str,
    value: int,
    daily_limit: int,
    bot: Bot | None = None,
    cache=None,
    log_channel: LogChannelService | None = None,
) -> tuple[bool, str, object]:
    """Persist validated Free Trial duration + custom daily search limit and build confirmation."""
    try:
        saved = await repos.set_free_trial_config(
            enabled=True,
            unit=unit,
            value=value,
            daily_limit=daily_limit,
        )
    except Exception:
        logger.exception(
            "Failed saving Free Trial config (unit=%s, value=%s, daily_limit=%s, actor_id=%s)",
            unit,
            value,
            daily_limit,
            actor_id,
        )
        return (
            False,
            "⚠️ Failed to save Free Trial setting. Please try again.",
            admin_trial_limit_keyboard(),
        )

    if cache is not None:
        try:
            await cache.delete("free_trial_config")
        except Exception as exc:
            logger.warning("Failed clearing free_trial_config cache: %s", exc)
    await state.clear()

    dur_label = _format_trial_duration_label(unit, value, int(saved["duration_seconds"]))
    try:
        await repos.log_activity(
            "admin_trial_config",
            f"Admin {actor_id} set Free Trial to {dur_label} with {daily_limit} searches/day (ON).",
            actor_id=actor_id,
            metadata={
                "enabled": True,
                "unit": unit,
                "value": value,
                "duration_seconds": saved["duration_seconds"],
                "daily_search_limit": daily_limit,
                "daily_limit": daily_limit,
            },
        )
    except Exception as exc:
        logger.warning("Failed logging admin_trial_config activity: %s", exc)
    if bot is not None and log_channel is not None and log_channel.enabled:
        try:
            await log_channel.log_event(
                bot,
                "🎁 Free Trial Updated",
                duration=dur_label,
                daily_limit=f"{daily_limit} searches/day",
                status="ON",
                admin_id=actor_id,
            )
        except Exception as exc:
            logger.warning("Failed publishing Free Trial event to log channel: %s", exc)

    screen_text, kb = await _render_trial_screen(repos)
    confirmation = (
        "✅ <b>Free Trial updated and enabled!</b>\n"
        f"▸ User ID / Scope: <b>All eligible users</b> (Admin: <code>{actor_id}</code>)\n"
        f"▸ Duration: <b>{dur_label}</b>\n"
        f"▸ Daily Search Limit: <b>{daily_limit} searches/day</b>\n\n"
        f"{screen_text}"
    )
    return True, confirmation, kb


def _build_limit_prompt(unit: str, value: int) -> str:
    singular, plural = _UNIT_LABELS.get(unit, ("Day", "Days"))
    unit_word = singular if value == 1 else plural
    presets_txt = ", ".join(str(n) for n in TRIAL_LIMIT_PRESETS)
    return (
        f"<b>🎁 𝗦𝗧𝗘𝗣 𝟮/𝟮 — 𝗗𝗔𝗜𝗟𝗬 𝗦𝗘𝗔𝗥𝗖𝗛 𝗟𝗜𝗠𝗜𝗧 ({value} {unit_word})</b>\n━━━━━━━━━━━━━━━━\n"
        "<b>Is trial ke liye daily search limit kitna rakhna hai?</b>\n\n"
        f"Neeche quick button chuno ({presets_txt}) ya koi bhi custom positive number type karke bhejo "
        f"({_MIN_DAILY_LIMIT}–{_MAX_DAILY_LIMIT}).\n\n"
        "Send /cancel to abort."
    )


@router.message(TrialConfigForm.waiting_value)
async def msg_trial_value(
    message: Message,
    repos: DatabaseRepositories,
    state: FSMContext,
    bot: Bot | None = None,
    cache=None,
    log_channel: LogChannelService | None = None,
) -> None:
    del bot, cache, log_channel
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

    if not (raw.isascii() and raw.isdigit()):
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

    await state.update_data(trial_unit=unit, trial_value=value)
    await state.set_state(TrialConfigForm.waiting_daily_limit)
    await message.answer(
        _build_limit_prompt(unit, value),
        reply_markup=admin_trial_limit_keyboard(),
    )


@router.message(TrialConfigForm.waiting_daily_limit, Command("cancel"))
async def cmd_trial_limit_cancel(
    message: Message,
    repos: DatabaseRepositories,
    state: FSMContext,
) -> None:
    await state.clear()
    text, kb = await _render_trial_screen(repos)
    await message.answer(f"Cancelled.\n\n{text}", reply_markup=kb)


@router.callback_query(F.data.startswith("admin:trial:limit:"))
async def cb_trial_pick_limit(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    state: FSMContext,
    bot: Bot | None = None,
    cache=None,
    log_channel: LogChannelService | None = None,
) -> None:
    raw = (callback.data or "").split("admin:trial:limit:", 1)[1].strip()
    if not (raw.isascii() and raw.isdigit()):
        await callback.answer("Invalid daily search limit.", show_alert=True)
        return
    daily_limit = int(raw)
    if daily_limit < _MIN_DAILY_LIMIT or daily_limit > _MAX_DAILY_LIMIT:
        await callback.answer(
            f"Limit must be between {_MIN_DAILY_LIMIT} and {_MAX_DAILY_LIMIT}.",
            show_alert=True,
        )
        return

    data = await state.get_data()
    unit = str(data.get("trial_unit") or "").strip().lower()
    value = int(data.get("trial_value") or 0)
    if unit not in _VALID_UNITS or value < 1:
        existing = await repos.get_free_trial_config()
        unit = str(existing.get("unit") or "days").strip().lower()
        value = int(existing.get("value") or 0)
        if unit not in _VALID_UNITS or value < 1:
            await state.clear()
            await callback.answer("Please select trial duration first.", show_alert=True)
            return

    actor_id = callback.from_user.id if callback.from_user else 0
    ok, reply_text, kb = await _finalize_trial_config(
        repos=repos,
        state=state,
        actor_id=actor_id,
        unit=unit,
        value=value,
        daily_limit=daily_limit,
        bot=bot,
        cache=cache,
        log_channel=log_channel,
    )
    await render_screen(callback, text=reply_text, reply_markup=kb, photo=None, preserve_media=True)
    await callback.answer(
        f"Saved: {daily_limit} searches/day" if ok else "Failed to save trial setting.",
        show_alert=not ok,
    )


@router.message(TrialConfigForm.waiting_daily_limit)
async def msg_trial_daily_limit(
    message: Message,
    repos: DatabaseRepositories,
    state: FSMContext,
    bot: Bot | None = None,
    cache=None,
    log_channel: LogChannelService | None = None,
) -> None:
    raw = (message.text or "").strip()
    if raw.lower() == "/cancel":
        await state.clear()
        text, kb = await _render_trial_screen(repos)
        await message.answer(f"Cancelled.\n\n{text}", reply_markup=kb)
        return

    if not (raw.isascii() and raw.isdigit()):
        await message.answer(
            f"⚠️ Please enter a valid positive whole number for daily search limit ({_MIN_DAILY_LIMIT}–{_MAX_DAILY_LIMIT}), or tap a preset button / send /cancel.",
            reply_markup=admin_trial_limit_keyboard(),
        )
        return
    daily_limit = int(raw)
    if daily_limit < _MIN_DAILY_LIMIT or daily_limit > _MAX_DAILY_LIMIT:
        await message.answer(
            f"⚠️ Daily search limit must be between <b>{_MIN_DAILY_LIMIT}</b> and <b>{_MAX_DAILY_LIMIT}</b>. Please try again or /cancel.",
            reply_markup=admin_trial_limit_keyboard(),
        )
        return

    data = await state.get_data()
    unit = str(data.get("trial_unit") or "days").strip().lower()
    value = int(data.get("trial_value") or 0)
    if unit not in _VALID_UNITS or value < 1:
        await state.clear()
        text, kb = await _render_trial_screen(repos)
        await message.answer(
            f"⚠️ Trial duration session expired. Please select a duration unit again.\n\n{text}",
            reply_markup=kb,
        )
        return

    actor_id = message.from_user.id if message.from_user else 0
    _, reply_text, kb = await _finalize_trial_config(
        repos=repos,
        state=state,
        actor_id=actor_id,
        unit=unit,
        value=value,
        daily_limit=daily_limit,
        bot=bot,
        cache=cache,
        log_channel=log_channel,
    )
    await message.answer(reply_text, reply_markup=kb)


@router.callback_query(F.data == "admin:trial:toggle")
async def cb_trial_toggle(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    bot: Bot | None = None,
    cache=None,
    log_channel: LogChannelService | None = None,
) -> None:
    actor_id = callback.from_user.id if callback.from_user else 0
    try:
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
    except Exception:
        logger.exception("Failed toggling Free Trial (actor_id=%s)", actor_id)
        await callback.answer("Failed to update Free Trial setting.", show_alert=True)
        return

    if cache is not None:
        try:
            await cache.delete("free_trial_config")
        except Exception as exc:
            logger.warning("Failed clearing free_trial_config cache: %s", exc)
    state_label = "ON" if new_enabled else "OFF"
    try:
        await repos.log_activity(
            "admin_trial_toggle",
            f"Admin {actor_id} toggled Free Trial {state_label}.",
            actor_id=actor_id,
            metadata={"enabled": new_enabled},
        )
    except Exception as exc:
        logger.warning("Failed logging admin_trial_toggle activity: %s", exc)
    if bot is not None and log_channel is not None and log_channel.enabled:
        try:
            await log_channel.log_event(
                bot,
                "🎁 Free Trial Toggled",
                status=state_label,
                admin_id=actor_id,
            )
        except Exception as exc:
            logger.warning("Failed publishing Free Trial toggle event to log channel: %s", exc)

    text, kb = await _render_trial_screen(repos)
    await render_screen(callback, text=text, reply_markup=kb, photo=None, preserve_media=True)
    await callback.answer(f"Free Trial: {state_label}")


@router.callback_query(F.data == "admin:trial:reset")
async def cb_trial_reset(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    state: FSMContext | None = None,
    bot: Bot | None = None,
    cache=None,
    log_channel: LogChannelService | None = None,
) -> None:
    if state is not None:
        await state.clear()
    actor_id = callback.from_user.id if callback.from_user else 0
    try:
        await repos.set_free_trial_config(enabled=False, unit="days", value=0, daily_limit=0)
    except Exception:
        logger.exception("Failed resetting Free Trial (actor_id=%s)", actor_id)
        await callback.answer("Failed to reset Free Trial setting.", show_alert=True)
        return

    if cache is not None:
        try:
            await cache.delete("free_trial_config")
        except Exception as exc:
            logger.warning("Failed clearing free_trial_config cache: %s", exc)
    try:
        await repos.log_activity(
            "admin_trial_reset",
            f"Admin {actor_id} disabled and reset Free Trial.",
            actor_id=actor_id,
            metadata={"enabled": False},
        )
    except Exception as exc:
        logger.warning("Failed logging admin_trial_reset activity: %s", exc)
    if bot is not None and log_channel is not None and log_channel.enabled:
        try:
            await log_channel.log_event(
                bot,
                "🎁 Free Trial Reset",
                status="OFF (Reset)",
                admin_id=actor_id,
            )
        except Exception as exc:
            logger.warning("Failed publishing Free Trial reset event to log channel: %s", exc)

    text, kb = await _render_trial_screen(repos)
    await render_screen(callback, text=text, reply_markup=kb, photo=None, preserve_media=True)
    await callback.answer("Free Trial disabled and reset.", show_alert=True)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
