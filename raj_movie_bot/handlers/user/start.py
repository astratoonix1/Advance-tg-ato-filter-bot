# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""User start banner, Top Searches submenu, Help/About (two-layer identity), and force-sub verify."""

from __future__ import annotations

import logging
from typing import Callable

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import CallbackQuery, FSInputFile, LinkPreviewOptions, Message

from branding import (
    BANNER_PHOTO_PATH,
    DEVELOPER_PHOTO_PATH,
    banner_photo_exists,
    developer_photo_exists,
)
from config import Settings
from core.remote_guard import resolve_operator_identity
from database.connection import DatabaseManager
from database.repositories import DatabaseRepositories
from keyboards.user_kb import (
    back_home_keyboard,
    developer_profile_keyboard,
    help_about_keyboard,
    main_menu_keyboard,
    top_searches_keyboard,
)
from services.force_sub import ForceSubscribeService
from utils.security import escape_html
from utils.telegram_ui import safe_edit_or_send
from utils.time_utils import format_uptime

logger = logging.getLogger(__name__)
router = Router(name="user_start")
Translator = Callable[..., str]

_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)

_ADMIN_HELP_SECTION = (
    "\n\n<b>Admin Commands</b>\n"
    "/admin — Open Admin Panel\n"
    "/stats — Bot &amp; database statistics\n"
    "/index &lt;channel_id&gt; &lt;start&gt; &lt;end&gt; — Index movie channel\n"
    "/exportfiles — Download all saved files as .json\n"
    "/deleteall — Delete all saved movie files\n"
    "/userinfo &lt;user_id&gt; — Inspect user details\n"
    "/block &lt;user_id&gt; [reason] — Block user\n"
    "/unblock &lt;user_id&gt; — Unblock user\n"
    "/deleteuser &lt;user_id&gt; — Delete user &amp; data\n"
    "/channels — View/manage DB channels\n"
    "/broadcast — Broadcast message to users\n"
    "/resetdb — Reset full database (Owner only)"
)


async def _render_start_caption(
    *,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    t: Translator,
) -> tuple[str, dict[str, str]]:
    profile = await repos.get_setting("bot_profile", {}) or {}
    flags = await repos.get_setting("runtime_flags", {}) or {}
    ident = resolve_operator_identity(settings, profile)

    maintenance_on = bool(flags.get("maintenance_mode", settings.maintenance_mode_default))
    bot_status = "Maintenance" if maintenance_on else "Online"
    owner_name = escape_html(ident["owner_name"])
    owner_user = ident["owner_username"]
    owner_line = f"{owner_name} (@{escape_html(owner_user)})" if owner_user else owner_name

    custom_welcome = str(profile.get("welcome_message") or "").strip()
    if custom_welcome:
        body = escape_html(custom_welcome)
    else:
        body = (
            "🎬 <b>Hi! I'm Advance Auto-Filter Movie Bot</b>\n"
            "Just send me any movie or web series name right here, and I'll find it for you in seconds.\n\n"
            "• Fast Search &amp; Instant Delivery\n"
            "• Daily New Movies &amp; Series\n"
            "• Smart Auto-Filter &amp; Suggestions"
        )

    caption = (
        f"{body}\n\n"
        f"• Owner: {owner_line}\n"
        f"• Bot Status: <b>{bot_status}</b>\n"
        f"• Update Channel: {escape_html(ident['update_channel'])}\n"
        f"• Support Group: {escape_html(ident['support_group'])}"
    )
    return caption, ident


async def _send_start_banner(
    target_message: Message,
    *,
    caption: str,
    reply_markup: object,
    settings: Settings,
) -> None:
    """Send welcome banner via BANNER_URL -> local assets/banner.jpg -> text fallback (no preview)."""
    if settings.banner_url:
        try:
            await target_message.answer_photo(
                photo=settings.banner_url,
                caption=caption,
                reply_markup=reply_markup,
            )
            return
        except TelegramAPIError as exc:
            logger.warning("BANNER_URL photo failed, trying local fallback: %s", exc)

    if banner_photo_exists():
        try:
            await target_message.answer_photo(
                photo=FSInputFile(str(BANNER_PHOTO_PATH)),
                caption=caption,
                reply_markup=reply_markup,
            )
            return
        except TelegramAPIError as exc:
            logger.warning("Local banner.jpg failed, falling back to text: %s", exc)

    await target_message.answer(
        caption,
        reply_markup=reply_markup,
        link_preview_options=_NO_PREVIEW,
    )


@router.message(Command("start"))
async def cmd_start(
    message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    t: Translator,
    is_admin: bool = False,
) -> None:
    caption, ident = await _render_start_caption(
        settings=settings,
        repos=repos,
        db_manager=db_manager,
        t=t,
    )
    kb = main_menu_keyboard(
        t,
        is_admin=is_admin,
        movie_group=ident["movie_group"],
        update_channel=ident["update_channel"],
        support_group=ident["support_group"],
    )
    await _send_start_banner(message, caption=caption, reply_markup=kb, settings=settings)


@router.callback_query(F.data == "menu:home")
async def cb_home(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    t: Translator,
    is_admin: bool = False,
) -> None:
    caption, ident = await _render_start_caption(
        settings=settings,
        repos=repos,
        db_manager=db_manager,
        t=t,
    )
    kb = main_menu_keyboard(
        t,
        is_admin=is_admin,
        movie_group=ident["movie_group"],
        update_channel=ident["update_channel"],
        support_group=ident["support_group"],
    )
    if callback.message and getattr(callback.message, "photo", None):
        try:
            await callback.message.edit_caption(caption=caption, reply_markup=kb)
            await callback.answer()
            return
        except TelegramAPIError:
            pass
    await safe_edit_or_send(callback, caption, reply_markup=kb)
    await callback.answer()


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

@router.callback_query(F.data == "menu:top")
async def cb_top_searches(callback: CallbackQuery, t: Translator) -> None:
    text = (
        "🔥 <b>Top Searches</b>\n\n"
        "Pick a category below to explore trending, popular, latest, or top rated movies."
    )
    await safe_edit_or_send(callback, text, reply_markup=top_searches_keyboard(t))
    await callback.answer()


@router.message(Command("help"))
async def cmd_help(message: Message, t: Translator, is_admin: bool = False) -> None:
    body = t("help_text")
    if is_admin:
        body += _ADMIN_HELP_SECTION
    await message.answer(
        body,
        reply_markup=help_about_keyboard(t),
        link_preview_options=_NO_PREVIEW,
    )


@router.callback_query(F.data == "menu:help")
async def cb_help(callback: CallbackQuery, t: Translator, is_admin: bool = False) -> None:
    body = t("help_text")
    if is_admin:
        body += _ADMIN_HELP_SECTION
    await safe_edit_or_send(callback, body, reply_markup=help_about_keyboard(t))
    await callback.answer()


async def _build_about_text(
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
) -> str:
    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)
    custom_about = str(profile.get("about_message") or "").strip()

    owner_display = (
        f"{escape_html(ident['owner_name'])} (@{escape_html(ident['owner_username'])})"
        if ident["owner_username"]
        else escape_html(ident["owner_name"])
    )
    creator_link = f'<a href="{escape_html(ident["creator_url"])}">@{escape_html(ident["creator_handle"])}</a>'

    if custom_about:
        return (
            f"{escape_html(custom_about)}\n\n"
            f"• Operator: {owner_display}\n"
            f"• Movie Group: {escape_html(ident['movie_group'])}\n"
            f"• Update Channel: {escape_html(ident['update_channel'])}\n"
            f"• Support Group: {escape_html(ident['support_group'])}\n\n"
            f"<i>Original Architecture Credit: {creator_link}</i>"
        )

    return (
        f"<b>About {escape_html(settings.bot_name)}</b>\n\n"
        f"• Operator: {owner_display}\n"
        f"• Movie Group: {escape_html(ident['movie_group'])}\n"
        f"• Update Channel: {escape_html(ident['update_channel'])}\n"
        f"• Support Group: {escape_html(ident['support_group'])}\n"
        f"• Version: <b>{escape_html(settings.bot_version)}</b>\n"
        f"• Database: {'Online' if db_manager.is_connected else 'Reconnecting'}\n"
        f"• Uptime: {format_uptime(started_at)}\n\n"
        f"<i>Original Creator: {creator_link}</i>"
    )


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
    await message.answer(
        text,
        reply_markup=back_home_keyboard(t),
        link_preview_options=_NO_PREVIEW,
    )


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


@router.callback_query(F.data == "fsub:verify")
async def cb_verify_force_sub(
    callback: CallbackQuery,
    bot: Bot,
    force_sub: ForceSubscribeService,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    t: Translator,
    is_admin: bool = False,
) -> None:
    missing = await force_sub.missing_channels(bot, callback.from_user.id, bypass_cache=True)
    if missing:
        await callback.answer(t("force_sub_missing"), show_alert=True)
        return
    await callback.answer(t("force_sub_verified"), show_alert=True)
    caption, ident = await _render_start_caption(
        settings=settings,
        repos=repos,
        db_manager=db_manager,
        t=t,
    )
    kb = main_menu_keyboard(
        t,
        is_admin=is_admin,
        movie_group=ident["movie_group"],
        update_channel=ident["update_channel"],
        support_group=ident["support_group"],
    )
    if callback.message:
        await _send_start_banner(callback.message, caption=caption, reply_markup=kb, settings=settings)


async def _send_developer_profile(
    target_message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)
    creator_link = f'<a href="{escape_html(ident["creator_url"])}">@{escape_html(ident["creator_handle"])}</a>'
    caption = (
        f"👨‍💻 <b>Creator Profile</b>\n\n"
        f"• Username: {creator_link}\n"
        f"• Bot: <b>{escape_html(settings.bot_name)}</b> v{escape_html(settings.bot_version)}\n"
        f"• Movie Group: {escape_html(ident['creator_movie_group'])}\n"
        f"• Update Channel: {escape_html(ident['creator_update_channel'])}\n"
        f"• Support Group: {escape_html(ident['creator_support_group'])}"
    )
    kb = developer_profile_keyboard(
        t,
        creator_url=ident["creator_url"],
        update_channel=ident["creator_update_channel"],
    )
    if developer_photo_exists():
        await target_message.answer_photo(
            photo=FSInputFile(str(DEVELOPER_PHOTO_PATH)),
            caption=caption,
            reply_markup=kb,
        )
    else:
        await target_message.answer(caption, reply_markup=kb, link_preview_options=_NO_PREVIEW)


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

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
