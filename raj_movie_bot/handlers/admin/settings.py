# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin bot settings, owner info, maintenance toggle, limits, and plan price editor."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from database.repositories import DatabaseRepositories
from keyboards.admin_kb import admin_settings_keyboard
from keyboards.styles import (
    BUTTON_STYLE_COLORFUL,
    BUTTON_STYLE_DEFAULT,
    normalize_button_style_mode,
    set_button_style_mode,
)
from middlewares.chat_mode import resolve_chat_mode
from utils.content_protect import set_protect_content_enabled
from utils.log_channel import LogChannelService
from utils.pagination import parse_callback_data
from utils.security import escape_html, sanitize_text_input
from utils.ui import render_screen

router = Router(name="admin_settings")


async def _render_settings(repos: DatabaseRepositories) -> tuple[str, object]:
    flags = await repos.get_setting("runtime_flags", {}) or {}
    tmdb_banner_on = bool(flags.get("tmdb_banner_enabled", True))
    autopost_on = bool(flags.get("update_channel_autopost", True))
    style_mode = normalize_button_style_mode(flags.get("button_style_mode", BUTTON_STYLE_COLORFUL))
    set_button_style_mode(style_mode)
    protect_on = set_protect_content_enabled(flags.get("protect_content", False))
    ai_on = bool(flags.get("ai_assistant_enabled", True))
    group_mode_on, private_mode_on, chat_mode_label = resolve_chat_mode(flags)
    style_label = "Colorful" if style_mode == BUTTON_STYLE_COLORFUL else "Clean White"
    text = (
        "<b>⚙️ 𝗥𝗨𝗡𝗧𝗜𝗠𝗘 𝗦𝗘𝗧𝗧𝗜𝗡𝗚𝗦</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ Chat Mode: <b>{chat_mode_label}</b>\n"
        f"▸ Group Chat Mode: <b>{'ON' if group_mode_on else 'OFF'}</b>\n"
        f"▸ Private Chat Mode: <b>{'ON' if private_mode_on else 'OFF'}</b>\n"
        f"▸ Maintenance Mode: <b>{'ON' if flags.get('maintenance_mode') else 'OFF'}</b>\n"
        f"▸ Force-Subscribe: <b>{'ON' if flags.get('force_sub_enabled') else 'OFF'}</b>\n"
        f"▸ Fuzzy Search: <b>{'ON' if flags.get('fuzzy_search_enabled', True) else 'OFF'}</b>\n"
        f"▸ TMDB Poster: <b>{'ON' if tmdb_banner_on else 'OFF'}</b>\n"
        f"▸ Protect Content: <b>{'ON' if protect_on else 'OFF'}</b>\n"
        f"▸ AI Assistant: <b>{'ON' if ai_on else 'OFF'}</b>\n"
        f"▸ Button Style: <b>{style_label}</b>\n"
        f"▸ Update Channel Autopost: <b>{'ON' if autopost_on else 'OFF'}</b>\n"
        f"▸ Free Daily Limit: <b>{flags.get('free_daily_search_limit', 3)}</b>\n"
        f"▸ Premium Daily Limit: <b>{flags.get('premium_daily_search_limit', 250)}</b>\n"
        f"▸ Results Per Page: <b>{flags.get('results_per_page', 8)}</b>\n\n"
        "Commands: <code>/maintenance on|off</code>, <code>/setowner name|username</code>, "
        "<code>/setprice plan_30d 199</code>, <code>/setwelcome &lt;text&gt;</code>, "
        "<code>/setabout &lt;text&gt;</code>, <code>/setlimit free|premium &lt;n&gt;</code>"
    )
    kb = admin_settings_keyboard(
        maintenance_mode=bool(flags.get("maintenance_mode", False)),
        force_sub_enabled=bool(flags.get("force_sub_enabled", False)),
        fuzzy_enabled=bool(flags.get("fuzzy_search_enabled", True)),
        tmdb_banner_enabled=tmdb_banner_on,
        update_channel_autopost=autopost_on,
        button_style_mode=style_mode,
        protect_content=protect_on,
        ai_assistant_enabled=ai_on,
        group_chat_mode=group_mode_on,
        private_chat_mode=private_mode_on,
    )
    return text, kb


@router.callback_query(F.data == "admin:settings")
async def cb_settings(callback: CallbackQuery, repos: DatabaseRepositories) -> None:
    text, kb = await _render_settings(repos)
    await render_screen(callback, text=text, reply_markup=kb, photo=None, preserve_media=True)
    await callback.answer()


@router.callback_query(F.data.startswith("admin:toggle:"))
async def cb_toggle_flag(
    callback: CallbackQuery,
    bot: Bot,
    repos: DatabaseRepositories,
    cache=None,
    log_channel: LogChannelService | None = None,
) -> None:
    flag = (callback.data or "").split("admin:toggle:", 1)[1]
    allowed_defaults = {
        "maintenance_mode": False,
        "force_sub_enabled": False,
        "fuzzy_search_enabled": True,
        "tmdb_banner_enabled": True,
        "update_channel_autopost": True,
        "protect_content": False,
        "ai_assistant_enabled": True,
        "group_chat_mode": True,
        "private_chat_mode": True,
    }
    if flag != "button_style_mode" and flag not in allowed_defaults:
        await callback.answer("Unknown setting.", show_alert=True)
        return

    flags = await repos.get_setting("runtime_flags", {}) or {}
    extra_updates: dict[str, bool] = {}
    if flag == "button_style_mode":
        current_mode = normalize_button_style_mode(flags.get("button_style_mode", BUTTON_STYLE_COLORFUL))
        new_val = BUTTON_STYLE_DEFAULT if current_mode == BUTTON_STYLE_COLORFUL else BUTTON_STYLE_COLORFUL
        set_button_style_mode(new_val)
        value_display = "Colorful" if new_val == BUTTON_STYLE_COLORFUL else "Clean White"
        answer_text = f"Buttons: {value_display}"
    else:
        new_val = not bool(flags.get(flag, allowed_defaults[flag]))
        if flag == "group_chat_mode" and not new_val and not bool(flags.get("private_chat_mode", True)):
            extra_updates["private_chat_mode"] = True
        elif flag == "private_chat_mode" and not new_val and not bool(flags.get("group_chat_mode", True)):
            extra_updates["group_chat_mode"] = True
        if flag == "protect_content":
            set_protect_content_enabled(new_val)
        value_display = "ON" if new_val else "OFF"
        answer_text = (
            f"TMDB Poster: {value_display}"
            if flag == "tmdb_banner_enabled"
            else (
                f"Protect Content: {value_display}"
                if flag == "protect_content"
                else (
                    f"AI Assistant: {value_display}"
                    if flag == "ai_assistant_enabled"
                    else (
                        f"Group Mode: {value_display}"
                        if flag == "group_chat_mode"
                        else (
                            f"Private Mode: {value_display}"
                            if flag == "private_chat_mode"
                            else f"{flag}: {value_display}"
                        )
                    )
                )
            )
        )

    await repos.update_setting_field("runtime_flags", flag, new_val)
    for k, v in extra_updates.items():
        await repos.update_setting_field("runtime_flags", k, v)
    if flag == "force_sub_enabled":
        await repos.update_setting_field("runtime_flags", "force_sub_manual_off", not bool(new_val))
    if cache is not None:
        try:
            await cache.delete("runtime_flags")
        except Exception:
            pass
    await repos.log_activity(
        "setting_updated",
        f"Admin {callback.from_user.id} set {flag}={new_val}.",
        actor_id=callback.from_user.id,
    )
    if log_channel and log_channel.enabled:
        await log_channel.log_event(
            bot,
            "⚙️ Setting Updated",
            setting=flag,
            value=value_display,
            admin_id=callback.from_user.id,
        )
    text, kb = await _render_settings(repos)
    await render_screen(callback, text=text, reply_markup=kb, photo=None, preserve_media=True)
    await callback.answer(answer_text)


@router.callback_query(F.data.startswith("reqst:"))
async def cb_review_movie_request(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
) -> None:
    """Admin action on LOG_CHANNEL_ID movie request alerts (Uploaded / Dismiss)."""
    parts = parse_callback_data(callback.data, "reqst")
    if not parts or len(parts) < 2:
        await callback.answer()
        return
    action, request_id = parts[0], parts[1]
    status = "uploaded" if action == "up" else "dismissed"
    updated = await repos.update_movie_request_status(
        request_id,
        status=status,
        reviewed_by=callback.from_user.id,
    )
    if not updated:
        await callback.answer("Request not found.", show_alert=True)
        return
    query = str(updated.get("query") or "Movie")
    badge = "✅ MARKED UPLOADED" if status == "uploaded" else "❌ DISMISSED"
    text = (
        f"<b>📩 𝗠𝗢𝗩𝗜𝗘 𝗥𝗘𝗤𝗨𝗘𝗦𝗧 — {badge}</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ <b>Request ID:</b> <code>{escape_html(request_id)}</code>\n"
        f"▸ <b>Movie / Query:</b> <b>{escape_html(query)}</b>\n"
        f"▸ <b>User ID:</b> <code>{int(updated.get('user_id') or 0)}</code>\n"
        f"▸ <b>Reviewed By:</b> <code>{callback.from_user.id}</code>"
    )
    await render_screen(callback, text=text, reply_markup=None, photo=None, preserve_media=True)
    await callback.answer(badge)


@router.message(Command("maintenance"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cmd_maintenance(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split()
    if len(parts) < 2 or parts[1].lower() not in ("on", "off"):
        await message.answer("Usage: <code>/maintenance on|off</code>")
        return
    enabled = parts[1].lower() == "on"
    await repos.update_setting_field("runtime_flags", "maintenance_mode", enabled)
    await repos.log_activity("maintenance_toggled", f"Maintenance={enabled}", actor_id=message.from_user.id)
    await message.answer(f"Maintenance mode is now <b>{'ON' if enabled else 'OFF'}</b>.")


@router.message(Command("setowner"))
async def cmd_set_owner(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or "|" not in parts[1]:
        await message.answer("Usage: <code>/setowner Owner Name|@username</code>")
        return
    raw_name, raw_username = [seg.strip() for seg in parts[1].split("|", 1)]
    await repos.update_setting_field("bot_profile", "owner_name", sanitize_text_input(raw_name, 64))
    await repos.update_setting_field("bot_profile", "owner_username", raw_username.lstrip("@")[:64])
    await message.answer(
        f"✅ Updated owner profile: <b>{escape_html(raw_name)}</b> (@{escape_html(raw_username.lstrip('@'))})"
    )


@router.message(Command("setwelcome"))
async def cmd_set_welcome(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Usage: <code>/setwelcome &lt;message&gt;</code>")
        return
    await repos.update_setting_field("bot_profile", "welcome_message", sanitize_text_input(parts[1], 400))
    await message.answer("✅ Custom welcome message updated.")


@router.message(Command("setabout"))
async def cmd_set_about(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Usage: <code>/setabout &lt;message&gt;</code>")
        return
    await repos.update_setting_field("bot_profile", "about_message", sanitize_text_input(parts[1], 800))
    await message.answer("✅ Custom About message updated.")


@router.message(Command("setprice"))
async def cmd_set_price(message: Message, repos: DatabaseRepositories) -> None:
    parts = (message.text or "").split()
    if len(parts) < 3 or not parts[2].isdigit():
        await message.answer("Usage: <code>/setprice &lt;plan_id&gt; &lt;price&gt;</code>")
        return
    ok = await repos.update_plan_price(parts[1], int(parts[2]))
    await message.answer("✅ Plan price updated." if ok else "Plan ID not found.")


@router.message(Command("setlimit"))
async def cmd_set_limit(
    message: Message,
    repos: DatabaseRepositories,
    cache=None,
) -> None:
    parts = (message.text or "").split()
    if len(parts) < 3 or parts[1].lower() not in ("free", "premium") or not parts[2].isdigit():
        await message.answer("Usage: <code>/setlimit free|premium &lt;limit&gt;</code>")
        return
    field = "free_daily_search_limit" if parts[1].lower() == "free" else "premium_daily_search_limit"
    new_limit = max(1, int(parts[2]))
    await repos.update_setting_field("runtime_flags", field, new_limit)
    if cache is not None:
        try:
            await cache.delete("runtime_flags")
        except Exception:
            pass
    await message.answer(f"✅ Updated {parts[1].lower()} daily limit to <b>{new_limit}</b>.")

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
