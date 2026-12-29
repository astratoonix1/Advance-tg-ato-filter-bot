# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""User start, help, about, settings, force-sub verify, and main menu handlers."""

from __future__ import annotations

import platform
from typing import Callable

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, FSInputFile, Message

from branding import (
    DEVELOPER_HTML_LINK,
    DEVELOPER_NAME,
    DEVELOPER_PHOTO_PATH,
    DEVELOPER_USERNAME,
    developer_photo_exists,
    ensure_developer_credit,
)
from config import Settings
from database.connection import DatabaseManager
from database.repositories import DatabaseRepositories
from keyboards.user_kb import back_home_keyboard, developer_profile_keyboard, main_menu_keyboard
from services.force_sub import ForceSubscribeService
from utils.security import escape_html
from utils.telegram_ui import safe_edit_or_send
from utils.time_utils import format_uptime

router = Router(name="user_start")
Translator = Callable[..., str]


async def _render_start_text(
    *,
    first_name: str,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
    t: Translator,
) -> tuple[str, dict]:
    profile = await repos.get_setting("bot_profile", {}) or {}
    flags = await repos.get_setting("runtime_flags", {}) or {}
    db_status = "Connected" if db_manager.is_connected else "Degraded"
    bot_status = "Maintenance" if flags.get("maintenance_mode") else "Operational"

    bot_name = escape_html(profile.get("bot_name") or settings.bot_name)
    bot_ver = escape_html(profile.get("bot_version") or settings.bot_version)
    owner_name = escape_html(profile.get("owner_name") or settings.owner_name)
    owner_user = str(profile.get("owner_username") or settings.owner_username).lstrip("@")
    owner_line = f"{owner_name} (@{escape_html(owner_user)})" if owner_user else owner_name
    dev_credit = f"{DEVELOPER_NAME} ({DEVELOPER_HTML_LINK})"
    update_ch = str(profile.get("update_channel") or settings.update_channel)
    support_grp = str(profile.get("support_group") or settings.support_group)
    custom_welcome = str(profile.get("welcome_message") or "").strip()

    greeting = escape_html(custom_welcome) if custom_welcome else t("welcome_greeting", name=escape_html(first_name))
    text = (
        f"✨ {greeting}\n"
        f"{t('welcome_subtitle')}\n\n"
        f"<b>{bot_name}</b> v{bot_ver}\n"
        f"• Owner: {owner_line}\n"
        f"• Developer: {dev_credit}\n"
        f"• Update Channel: {escape_html(update_ch or 'Not configured')}\n"
        f"• Support Group: {escape_html(support_grp or 'Not configured')}\n"
        f"• Bot Status: <b>{bot_status}</b> · Uptime: <b>{format_uptime(started_at)}</b>\n"
        f"• Database: <b>{db_status}</b> (MongoDB + Motor)\n"
        f"• Stack: Python {platform.python_version()} · Aiogram 3 · Redis · TMDB"
    )
    return text, profile


@router.message(Command("start"))
async def cmd_start(
    message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
    t: Translator,
    is_admin: bool = False,
) -> None:
    name = message.from_user.first_name if message.from_user else "Friend"
    text, profile = await _render_start_text(
        first_name=name,
        settings=settings,
        repos=repos,
        db_manager=db_manager,
        started_at=started_at,
        t=t,
    )
    kb = main_menu_keyboard(
        t,
        is_admin=is_admin,
        update_channel=str(profile.get("update_channel") or settings.update_channel),
        support_group=str(profile.get("support_group") or settings.support_group),
    )
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data == "menu:home")
async def cb_home(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
    t: Translator,
    is_admin: bool = False,
) -> None:
    name = callback.from_user.first_name if callback.from_user else "Friend"
    text, profile = await _render_start_text(
        first_name=name,
        settings=settings,
        repos=repos,
        db_manager=db_manager,
        started_at=started_at,
        t=t,
    )
    kb = main_menu_keyboard(
        t,
        is_admin=is_admin,
        update_channel=str(profile.get("update_channel") or settings.update_channel),
        support_group=str(profile.get("support_group") or settings.support_group),
    )
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.message(Command("help"))
async def cmd_help(message: Message, t: Translator) -> None:
    await message.answer(t("help_text"), reply_markup=back_home_keyboard(t))


@router.callback_query(F.data == "menu:help")
async def cb_help(callback: CallbackQuery, t: Translator) -> None:
    await safe_edit_or_send(callback, t("help_text"), reply_markup=back_home_keyboard(t))
    await callback.answer()


@router.message(Command("about"))
async def cmd_about(
    message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
    t: Translator,
) -> None:
    text = await _build_about_text(settings, repos, db_manager, started_at)
    await message.answer(text, reply_markup=back_home_keyboard(t))


@router.callback_query(F.data == "menu:about")
async def cb_about(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
    t: Translator,
) -> None:
    text = await _build_about_text(settings, repos, db_manager, started_at)
    await safe_edit_or_send(callback, text, reply_markup=back_home_keyboard(t))
    await callback.answer()


async def _build_about_text(
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
) -> str:
    profile = await repos.get_setting("bot_profile", {}) or {}
    custom_about = str(profile.get("about_message") or "").strip()
    if custom_about:
        return ensure_developer_credit(escape_html(custom_about))

    owner_name = escape_html(profile.get("owner_name") or settings.owner_name)
    owner_user = str(profile.get("owner_username") or settings.owner_username).lstrip("@")
    owner_display = f"{owner_name} (@{escape_html(owner_user)})" if owner_user else owner_name
    tmdb_state = "Configured" if settings.tmdb_api_key else "Not configured"
    redis_state = "Configured" if settings.redis_url else "In-Memory Fallback"
    return (
        f"<b>About {escape_html(settings.bot_name)}</b>\n\n"
        f"• Version: <b>{escape_html(settings.bot_version)}</b>\n"
        f"• Owner: {owner_display}\n"
        f"• Developer: {DEVELOPER_NAME} ({DEVELOPER_HTML_LINK})\n"
        f"• Official Channel: {escape_html(profile.get('official_channel') or settings.official_channel or 'N/A')}\n"
        f"• Update Channel: {escape_html(profile.get('update_channel') or settings.update_channel or 'N/A')}\n"
        f"• Support Group: {escape_html(profile.get('support_group') or settings.support_group or 'N/A')}\n"
        f"• Language: Python {platform.python_version()} (Async)\n"
        f"• Framework: Aiogram 3 (Colorful Button Styles)\n"
        f"• Database: MongoDB (Motor) — {'OK' if db_manager.is_connected else 'Check needed'}\n"
        f"• Cache: {redis_state}\n"
        f"• TMDB API: {tmdb_state}\n"
        f"• Hosting: {escape_html(profile.get('hosting_provider') or settings.hosting_provider)}\n"
        f"• Uptime: {format_uptime(started_at)}\n\n"
        "<i>Only authorized content is indexed and returned.</i>"
    )


@router.callback_query(F.data == "fsub:verify")
async def cb_verify_force_sub(
    callback: CallbackQuery,
    bot: Bot,
    force_sub: ForceSubscribeService,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
    t: Translator,
    is_admin: bool = False,
) -> None:
    missing = await force_sub.missing_channels(bot, callback.from_user.id, bypass_cache=True)
    if missing:
        await callback.answer(t("force_sub_missing"), show_alert=True)
        return
    await callback.answer(t("force_sub_verified"), show_alert=True)
    text, profile = await _render_start_text(
        first_name=callback.from_user.first_name or "Friend",
        settings=settings,
        repos=repos,
        db_manager=db_manager,
        started_at=started_at,
        t=t,
    )
    kb = main_menu_keyboard(
        t,
        is_admin=is_admin,
        update_channel=str(profile.get("update_channel") or settings.update_channel),
        support_group=str(profile.get("support_group") or settings.support_group),
    )
    if callback.message:
        await callback.message.answer(text, reply_markup=kb)


async def _send_developer_profile(
    target_message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    profile = await repos.get_setting("bot_profile", {}) or {}
    update_ch = str(profile.get("update_channel") or settings.update_channel)
    caption = (
        f"👨‍💻 <b>Developer Profile</b>\n\n"
        f"• Name: <b>{DEVELOPER_NAME}</b>\n"
        f"• Username: {DEVELOPER_HTML_LINK} (<code>{DEVELOPER_USERNAME}</code>)\n"
        f"• Bot: <b>{escape_html(settings.bot_name)}</b> v{escape_html(settings.bot_version)}\n"
        f"• Stack: Python {platform.python_version()} · Aiogram 3.25+ · MongoDB · Redis · TMDB\n\n"
        f"<i>Built with clean modular architecture and colorful Telegram buttons.</i>"
    )
    kb = developer_profile_keyboard(t, update_channel=update_ch)
    if developer_photo_exists():
        await target_message.answer_photo(
            photo=FSInputFile(str(DEVELOPER_PHOTO_PATH)),
            caption=caption,
            reply_markup=kb,
        )
    else:
        await target_message.answer(caption, reply_markup=kb)


@router.message(Command("developer"))
async def cmd_developer(
    message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    await _send_developer_profile(message, settings, repos, t)


@router.callback_query(F.data == "menu:developer")
async def cb_developer(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    await callback.answer()
    if callback.message:
        await _send_developer_profile(callback.message, settings, repos, t)


@router.callback_query(F.data == "noop")
async def cb_noop(callback: CallbackQuery) -> None:
    await callback.answer()
