# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""User start banner, Top Searches submenu, Help, Info/Creator card, and Developer photo."""

from __future__ import annotations

import logging
from typing import Callable

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import CallbackQuery, FSInputFile, LinkPreviewOptions, Message

from branding import (
    BANNER_PHOTO_PATH,
    banner_photo_exists,
    resolve_developer_photo_path,
)
from config import Settings
from core.remote_guard import resolve_operator_identity
from database.connection import DatabaseManager
from database.repositories import DatabaseRepositories
from keyboards.user_kb import (
    developer_profile_keyboard,
    help_about_keyboard,
    info_keyboard,
    main_menu_keyboard,
    top_searches_keyboard,
)
from services.force_sub import ForceSubscribeService
from utils.security import escape_html
from utils.telegram_ui import is_media_message, safe_edit_or_send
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
    """Build clean minimal /start caption with zero raw URLs or Owner lines."""
    del db_manager, t
    profile = await repos.get_setting("bot_profile", {}) or {}
    flags = await repos.get_setting("runtime_flags", {}) or {}
    ident = resolve_operator_identity(settings, profile)

    maintenance_on = bool(flags.get("maintenance_mode", settings.maintenance_mode_default))
    bot_status = "Maintenance" if maintenance_on else "Online"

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

    caption = f"{body}\n\n• <b>Bot Status:</b> {bot_status}"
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
        except Exception as exc:
            logger.warning(
                "BANNER_URL photo failed (%s: %s) for %r; trying local banner fallback.",
                type(exc).__name__,
                exc,
                settings.banner_url,
                exc_info=True,
            )

    banner_path = BANNER_PHOTO_PATH.resolve()
    if banner_photo_exists():
        try:
            await target_message.answer_photo(
                photo=FSInputFile(str(banner_path)),
                caption=caption,
                reply_markup=reply_markup,
            )
            return
        except Exception as exc:
            logger.error(
                "Local banner photo failed (%s: %s) at path=%s; falling back to text.",
                type(exc).__name__,
                exc,
                banner_path,
                exc_info=True,
            )
    else:
        logger.warning("Local banner photo missing or empty at path=%s; falling back to text.", banner_path)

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
    )
    if callback.message and getattr(callback.message, "photo", None):
        try:
            await callback.message.edit_caption(caption=caption, reply_markup=kb)
            await callback.answer()
            return
        except TelegramAPIError as exc:
            if "message is not modified" in str(exc).lower():
                await callback.answer()
                return
            logger.debug("edit_caption on /start banner failed (%s); sending fresh banner.", exc)
    if callback.message:
        await _send_start_banner(callback.message, caption=caption, reply_markup=kb, settings=settings)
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


async def _build_info_payload(
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
    *,
    from_file: bool = False,
) -> tuple[str, object]:
    """Build Info / About card with operator summary and locked Original Creator links."""
    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)
    custom_about = str(profile.get("about_message") or "").strip()

    owner_display = (
        f"{escape_html(ident['owner_name'])} (@{escape_html(ident['owner_username'])})"
        if ident["owner_username"]
        else escape_html(ident["owner_name"])
    )
    creator_link = f'<a href="{escape_html(ident["creator_url"])}">@{escape_html(ident["creator_handle"])}</a>'

    header_block = (
        f"<b>ℹ️ Info — {escape_html(settings.bot_name)}</b> (v{escape_html(settings.bot_version)})\n"
    )
    if custom_about:
        body_lines = [
            header_block,
            f"{escape_html(custom_about)}\n",
            f"• Active Operator: {owner_display}",
        ]
    else:
        body_lines = [
            header_block,
            f"• Active Operator: {owner_display}",
            f"• Database: {'Online' if db_manager.is_connected else 'Reconnecting'}",
            f"• Uptime: {format_uptime(started_at)}",
        ]

    body_lines.append(
        f"\n👑 <b>Original Creator:</b> {creator_link}\n"
        "<i>Verified original architecture &amp; creator links are listed below. "
        "Tap 👨‍💻 Developer to view the creator photo card.</i>"
    )
    kb = info_keyboard(
        creator_movie_group=ident["creator_movie_group"],
        creator_update_channel=ident["creator_update_channel"],
        creator_support_group=ident["creator_support_group"],
        from_file=from_file,
    )
    return "\n".join(body_lines), kb


@router.message(Command("about"))
async def cmd_about(
    message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
) -> None:
    text, kb = await _build_info_payload(settings, repos, db_manager, started_at, from_file=False)
    await message.answer(
        text,
        reply_markup=kb,
        link_preview_options=_NO_PREVIEW,
    )


@router.callback_query(F.data.in_({"menu:info", "menu:about"}))
async def cb_menu_info(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
) -> None:
    text, kb = await _build_info_payload(settings, repos, db_manager, started_at, from_file=False)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "info:creator")
async def cb_info_from_file(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
) -> None:
    """Open Info card from a delivered movie/file message without editing/overwriting the file."""
    text, kb = await _build_info_payload(settings, repos, db_manager, started_at, from_file=True)
    if callback.message:
        if is_media_message(callback.message):
            await callback.message.answer(
                text,
                reply_markup=kb,
                link_preview_options=_NO_PREVIEW,
            )
        else:
            await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "msg:close")
async def cb_close_message(callback: CallbackQuery) -> None:
    if callback.message:
        try:
            await callback.message.delete()
        except TelegramAPIError:
            pass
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
    )
    if callback.message:
        await _send_start_banner(callback.message, caption=caption, reply_markup=kb, settings=settings)


async def _send_developer_profile(
    target_message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
    *,
    back_callback: str = "menu:info",
) -> None:
    """Send Original Creator Developer photo card (URL -> bundled assets -> text fallback)."""
    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)
    creator_link = f'<a href="{escape_html(ident["creator_url"])}">@{escape_html(ident["creator_handle"])}</a>'
    caption = (
        f"👨‍💻 <b>Developer — Original Creator</b>\n\n"
        f"• Creator: {creator_link}\n"
        f"• Bot: <b>{escape_html(settings.bot_name)}</b> v{escape_html(settings.bot_version)}\n"
        "<i>Use the buttons below to visit the creator's official links.</i>"
    )
    kb = developer_profile_keyboard(
        t,
        creator_movie_group=ident["creator_movie_group"],
        creator_update_channel=ident["creator_update_channel"],
        creator_support_group=ident["creator_support_group"],
        back_callback=back_callback,
    )

    if settings.developer_photo_url:
        try:
            await target_message.answer_photo(
                photo=settings.developer_photo_url,
                caption=caption,
                reply_markup=kb,
            )
            return
        except Exception as exc:
            logger.warning(
                "DEVELOPER_PHOTO_URL failed (%s: %s); trying local developer photo fallback.",
                type(exc).__name__,
                exc,
                exc_info=True,
            )

    dev_path = resolve_developer_photo_path()
    if dev_path is not None:
        try:
            await target_message.answer_photo(
                photo=FSInputFile(str(dev_path.resolve())),
                caption=caption,
                reply_markup=kb,
            )
            return
        except Exception as exc:
            logger.error(
                "Local developer photo failed (%s: %s) at path=%s; falling back to text.",
                type(exc).__name__,
                exc,
                dev_path,
                exc_info=True,
            )
    else:
        logger.warning("Local developer photo missing; falling back to text.")

    await target_message.answer(caption, reply_markup=kb, link_preview_options=_NO_PREVIEW)


@router.message(Command("developer"))
async def cmd_developer(
    message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    await _send_developer_profile(message, settings, repos, t, back_callback="menu:info")


@router.callback_query(F.data.in_({"info:developer", "menu:developer"}))
async def cb_developer_from_menu(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    await callback.answer()
    if callback.message:
        await _send_developer_profile(callback.message, settings, repos, t, back_callback="menu:info")


@router.callback_query(F.data == "info:developer:file")
async def cb_developer_from_file(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    await callback.answer()
    if callback.message:
        await _send_developer_profile(callback.message, settings, repos, t, back_callback="info:creator")


@router.callback_query(F.data == "noop")
async def cb_noop(callback: CallbackQuery) -> None:
    await callback.answer()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
