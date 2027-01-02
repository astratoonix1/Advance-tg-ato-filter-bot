# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""User start banner, Top Searches submenu, Help, Info/Creator card, and Developer photo."""

from __future__ import annotations

from datetime import datetime
import asyncio
import logging
import re
from typing import Callable

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, LinkPreviewOptions, Message

from branding import (
    BANNER_PHOTO_PATH,
    START_VIDEO_PATH,
    list_local_banner_paths,
    resolve_developer_photo_path,
    select_rotating_banner,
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
    more_menu_keyboard,
    quota_exceeded_keyboard,
    top_searches_keyboard,
)
from localization.manager import tr
from services.auto_delete import (
    FSUB_VERIFY_DELETE_SECONDS,
    START_IDLE_RESET_SECONDS,
    START_WELCOME_AUTO_DELETE_SECONDS,
    TEMP_ALERT_AUTO_DELETE_SECONDS,
    reset_if_sliding_active,
    schedule_object_delete,
    schedule_or_reset_object_delete,
)
from services.file_delivery import send_file_to_pm
from services.force_sub import ForceSubscribeService
from services.premium import format_quota_exceeded_text
from utils.fonts import cancel_font_animation, to_bold_serif
from utils.security import escape_html
from utils.telegram_ui import is_media_message, safe_edit_callback, safe_edit_or_send
from utils.time_utils import IST_TZ, ensure_utc, format_uptime, ist_now
from utils.ui import render_screen

logger = logging.getLogger(__name__)
router = Router(name="user_start")
Translator = Callable[..., str]

_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
_LAST_BANNER_INDEX_BY_USER: dict[int, int] = {}
_MAX_ROTATION_TRACK = 5000
_PAID_LOCK = asyncio.Lock()
_START_VIDEO_FILE_ID_CACHE: dict[str, str] = {}


def clear_start_video_cache() -> None:
    """Clear in-memory cached Telegram file_id for the /start video/animation."""
    _START_VIDEO_FILE_ID_CACHE.clear()


def _extract_start_video_file_id(sent_msg: object) -> str:
    for attr in ("animation", "video"):
        media = getattr(sent_msg, attr, None)
        fid = getattr(media, "file_id", None)
        if isinstance(fid, str) and fid.strip():
            return fid.strip()
    return ""


async def _send_start_video(
    target_message: Message,
    *,
    caption: str,
    reply_markup: object,
    settings: Settings,
) -> Message | None:
    """Send combined /start video/animation (START_VIDEO_URL or assets/rajdev.mp4) with file_id caching."""
    remote_url = str(getattr(settings, "start_video_url", "") or "").strip()
    if remote_url:
        cache_key = remote_url
        fresh_source: object = remote_url
    elif START_VIDEO_PATH.is_file() and START_VIDEO_PATH.stat().st_size > 0:
        resolved = START_VIDEO_PATH.resolve()
        cache_key = str(resolved)
        fresh_source = FSInputFile(str(resolved))
    else:
        logger.warning("GIF=True enabled but no START_VIDEO_URL or local assets/rajdev.mp4 found.")
        return None

    cached_fid = _START_VIDEO_FILE_ID_CACHE.get(cache_key)
    sources: list[tuple[bool, object]] = []
    if cached_fid:
        sources.append((True, cached_fid))
    sources.append((False, fresh_source))

    answer_anim = getattr(target_message, "answer_animation", None)
    answer_vid = getattr(target_message, "answer_video", None)

    for is_cached, src in sources:
        # Try animation first (silent looping GIF-style playback), then video fallback
        sent: Message | None = None
        if callable(answer_anim):
            try:
                sent = await answer_anim(
                    animation=src,
                    caption=caption,
                    reply_markup=reply_markup,
                )
            except Exception as exc:
                logger.debug(
                    "Start animation send failed (%s, cached=%s); trying video/refresh.",
                    type(exc).__name__,
                    is_cached,
                )
        if sent is None and callable(answer_vid):
            try:
                sent = await answer_vid(
                    video=src,
                    caption=caption,
                    reply_markup=reply_markup,
                )
            except Exception as exc:
                logger.debug(
                    "Start video send failed (%s, cached=%s).",
                    type(exc).__name__,
                    is_cached,
                )
        if sent is not None:
            new_fid = _extract_start_video_file_id(sent)
            if new_fid:
                _START_VIDEO_FILE_ID_CACHE[cache_key] = new_fid
            return sent
        if is_cached:
            _START_VIDEO_FILE_ID_CACHE.pop(cache_key, None)

    logger.warning("GIF=True start video send failed for key=%s; falling back to rotating photos.", cache_key)
    return None

_ADMIN_HELP_SECTION = (
    "\n\n<b>🛠 𝗔𝗗𝗠𝗜𝗡 𝗖𝗢𝗠𝗠𝗔𝗡𝗗𝗦</b>\n━━━━━━━━━━━━━━━━\n"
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


def get_ist_greeting_info(now: datetime | None = None) -> tuple[str, str]:
    """Return (localization_key, emoji) based on current IST (Asia/Kolkata) hour."""
    current_ist = ensure_utc(now).astimezone(IST_TZ) if now is not None else ist_now()
    hour = current_ist.hour
    if 5 <= hour <= 11:
        return "greeting_morning", "☀️"
    if 12 <= hour <= 16:
        return "greeting_afternoon", "🌤"
    if 17 <= hour <= 20:
        return "greeting_evening", "🌆"
    return "greeting_night", "🌙"


def get_ist_greeting_key(now: datetime | None = None) -> str:
    """Return localization key based on current IST (Asia/Kolkata) hour."""
    return get_ist_greeting_info(now)[0]


async def _render_start_caption(
    *,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    t: Translator,
    user_name: str = "",
    now: datetime | None = None,
) -> tuple[str, dict[str, str]]:
    """Build compact single-newline Bold Serif dynamic IST /start caption."""
    del db_manager
    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)

    custom_welcome = str(profile.get("welcome_message") or "").strip()
    if custom_welcome:
        return escape_html(custom_welcome), ident

    clean_user = (user_name or "").strip().upper() or "FRIEND"
    greeting_key, time_emoji = get_ist_greeting_info(now)
    default_greeting = {
        "greeting_morning": "GOOD MORNING",
        "greeting_afternoon": "GOOD AFTERNOON",
        "greeting_evening": "GOOD EVENING",
        "greeting_night": "GOOD NIGHT",
    }[greeting_key]
    raw_greeting = tr(t, greeting_key, default_greeting)
    raw_bot_name = (settings.bot_name or "Advance Auto-Filter Bot").strip().upper()

    safe_user = escape_html(to_bold_serif(clean_user))
    styled_greeting = escape_html(to_bold_serif(raw_greeting))
    styled_bot_name = escape_html(to_bold_serif(raw_bot_name))

    caption = tr(
        t,
        "start_default_body",
        "<b>🚩 𝐉𝐀𝐈 𝐒𝐇𝐑𝐈 𝐑𝐀𝐌 🚩</b>\n"
        "<b>👋 𝐇𝐞𝐲 {user_name}, {time_greeting} {time_emoji}</b>\n"
        "<b>⚡ 𝐈 𝐚𝐦 {bot_name} — 𝐭𝐡𝐞 𝐦𝐨𝐬𝐭 𝐩𝐨𝐰𝐞𝐫𝐟𝐮𝐥 𝐚𝐮𝐭𝐨-𝐟𝐢𝐥𝐭𝐞𝐫 𝐛𝐨𝐭.</b>",
        user_name=safe_user,
        time_greeting=styled_greeting,
        time_emoji=time_emoji,
        bot_name=styled_bot_name,
    )
    return caption, ident


def _remember_banner_index(user_id: int, index: int) -> None:
    if len(_LAST_BANNER_INDEX_BY_USER) >= _MAX_ROTATION_TRACK:
        _LAST_BANNER_INDEX_BY_USER.clear()
    _LAST_BANNER_INDEX_BY_USER[int(user_id)] = int(index)


def _next_banner_candidate(candidates: list[object], user_id: int) -> tuple[int, object]:
    last_idx = _LAST_BANNER_INDEX_BY_USER.get(int(user_id))
    chosen_idx, chosen = select_rotating_banner(candidates, last_idx)
    _remember_banner_index(user_id, chosen_idx)
    return chosen_idx, chosen


async def _send_start_banner(
    target_message: Message,
    *,
    caption: str,
    reply_markup: object,
    settings: Settings,
    user_id: int = 0,
) -> Message | None:
    """Send /start media: GIF=True video/animation (cached file_id) else 5 rotating photos -> text fallback."""
    if bool(getattr(settings, "gif_enabled", False)):
        sent_video = await _send_start_video(
            target_message,
            caption=caption,
            reply_markup=reply_markup,
            settings=settings,
        )
        if sent_video is not None:
            return sent_video

    # 1. Rotating remote URLs / file_ids (BANNER_URLS)
    if settings.banner_urls:
        url_pool = list(settings.banner_urls)
        start_idx, first_url = _next_banner_candidate(url_pool, user_id)
        try_order = [first_url] + [u for idx, u in enumerate(url_pool) if idx != start_idx]
        for candidate in try_order:
            try:
                return await target_message.answer_photo(
                    photo=str(candidate),
                    caption=caption,
                    reply_markup=reply_markup,
                )
            except Exception as exc:
                logger.warning(
                    "BANNER_URLS photo failed (%s: %s) for %r; trying next banner.",
                    type(exc).__name__,
                    exc,
                    candidate,
                    exc_info=True,
                )

    # 2. Single BANNER_URL fallback
    if settings.banner_url:
        try:
            return await target_message.answer_photo(
                photo=settings.banner_url,
                caption=caption,
                reply_markup=reply_markup,
            )
        except Exception as exc:
            logger.warning(
                "BANNER_URL photo failed (%s: %s) for %r; trying local rotating banners.",
                type(exc).__name__,
                exc,
                settings.banner_url,
                exc_info=True,
            )

    # 3. Local 5 rotating banners under assets/banners/ (fallback assets/banner.jpg)
    local_banners = list_local_banner_paths()
    if local_banners:
        start_idx, first_path = _next_banner_candidate(local_banners, user_id)
        ordered_paths = [first_path] + [p for idx, p in enumerate(local_banners) if idx != start_idx]
        for banner_path in ordered_paths:
            resolved = banner_path.resolve()
            try:
                return await target_message.answer_photo(
                    photo=FSInputFile(str(resolved)),
                    caption=caption,
                    reply_markup=reply_markup,
                )
            except Exception as exc:
                logger.error(
                    "Local banner photo failed (%s: %s) at path=%s; trying fallback.",
                    type(exc).__name__,
                    exc,
                    resolved,
                    exc_info=True,
                )
    else:
        logger.warning(
            "No local banner photos found in assets/banners/ or at path=%s; falling back to text.",
            BANNER_PHOTO_PATH.resolve(),
        )

    return await target_message.answer(
        caption,
        reply_markup=reply_markup,
        link_preview_options=_NO_PREVIEW,
    )


@router.message(Command("start"))
async def cmd_start(
    message: Message,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    cache,
    premium,
    tmdb,
    t: Translator,
    is_admin: bool = False,
    state: FSMContext | None = None,
) -> None:
    parts = (message.text or "").split(maxsplit=1)
    uid = message.from_user.id if message.from_user else 0
    if len(parts) == 2:
        payload = parts[1].strip()
        payload_low = payload.lower()
        if payload_low in ("premium", "plans", "myplan"):
            from handlers.user.payments import _maybe_start_font_animation, _render_plans

            text, kb = await _render_plans(repos, settings, t)
            sent_msg = await message.answer(text, reply_markup=kb, link_preview_options=_NO_PREVIEW)
            _maybe_start_font_animation(
                message,
                sent_msg,
                base_text=text,
                reply_markup=kb,
                header_only=True,
            )
            return
        if payload_low in ("wallet", "topup"):
            from handlers.user.payments import (
                TOPUP_PREMIUM_LOCK_NOTICE,
                _DEFAULT_UPI_ID,
                _is_active_premium_for_topup,
                _maybe_start_font_animation,
            )
            from keyboards.user_kb import topup_keyboard
            from payments.plans import TOPUP_PACKS, format_amount, format_topup_showcase_line
            from services.lucky_offer import apply_lucky_offer_to_pack, format_lucky_offer_card, get_or_roll_lucky_offer

            balance = await repos.get_extra_searches(uid)
            has_active_premium = await _is_active_premium_for_topup(
                repos,
                settings,
                uid,
                is_admin=is_admin,
            )
            pay_cfg = await repos.get_setting("payment_config", {}) or {}
            upi_display = str(getattr(settings, "upi_id", "") or pay_cfg.get("upi_id") or _DEFAULT_UPI_ID).strip()
            active_offer = await get_or_roll_lucky_offer(repos, settings, uid)
            lines: list[str] = []
            if not has_active_premium:
                lines.append(TOPUP_PREMIUM_LOCK_NOTICE)
                lines.append("")
            if active_offer:
                lines.append(format_lucky_offer_card(active_offer))
                lines.append("")
            lines.append(tr(t, "topup_header_text", balance=balance))
            for pack in TOPUP_PACKS:
                priced = apply_lucky_offer_to_pack(pack, active_offer)
                if priced.get("applied"):
                    orig_amt = escape_html(format_amount(int(priced["original_price"]), str(pack.get("currency", "INR"))))
                    new_amt = escape_html(format_amount(int(priced["final_price"]), str(pack.get("currency", "INR"))))
                    lines.append(
                        f"▸ ⚡ <b>{int(pack['base_searches'])} Searches</b> — <s>{orig_amt}</s> <b>{new_amt}</b>"
                        f" 🎲 <i>(+{int(priced['lucky_bonus'])} Lucky Free)</i> · <b>{int(priced['total_searches'])} total</b>"
                    )
                else:
                    lines.append(format_topup_showcase_line(pack))
            lines.append("━━━━━━━━━━━━━━━━━━")
            if upi_display:
                lines.append(tr(t, "upi_id_label", upi_id=escape_html(upi_display)))
            lines.append(f"🔒 <i>{escape_html(t('payment_pending_note'))}</i>")
            rendered_text = "\n".join(lines)
            topup_kb = topup_keyboard(TOPUP_PACKS, t=t)
            sent_msg = await message.answer(rendered_text, reply_markup=topup_kb, link_preview_options=_NO_PREVIEW)
            _maybe_start_font_animation(
                message,
                sent_msg,
                base_text=rendered_text,
                reply_markup=topup_kb,
                header_only=True,
            )
            return
        if payload_low == "redeem":
            from handlers.user.growth import RedeemForm, _redeem_prompt_keyboard

            if state is not None:
                await state.set_state(RedeemForm.waiting_code)
            await message.answer(
                tr(
                    t,
                    "redeem_prompt_text",
                    "<b>🎟 𝗥𝗘𝗗𝗘𝗘𝗠 𝗣𝗥𝗢𝗠𝗢 𝗖𝗢𝗗𝗘</b>\n"
                    "━━━━━━━━━━━━━━━━━━\n"
                    "✍️ Send your promo code now (e.g. <code>DIWALI10</code>), or use <code>/redeem CODE</code>.\n"
                    "▸ 📢 <b>Note:</b> <i>Remember, joining our official channel is mandatory to redeem any promo code.</i>\n"
                    "▸ ❌ Tap Cancel below or send <code>/cancel</code> to abort.",
                ),
                reply_markup=_redeem_prompt_keyboard(t=t),
                link_preview_options=_NO_PREVIEW,
            )
            return
        if payload_low in ("credits", "freecredits", "free_credits"):
            from handlers.user.growth import _build_free_credits_text, _maybe_start_hub_font_animation
            from keyboards.user_kb import free_credits_keyboard

            text = _build_free_credits_text(settings, t=t)
            kb = free_credits_keyboard(from_file=False, t=t)
            sent_msg = await message.answer(text, reply_markup=kb, link_preview_options=_NO_PREVIEW)
            _maybe_start_hub_font_animation(message, sent_msg, text, kb)
            return
        if payload.startswith("ref_"):
            raw_ref = payload[4:].strip()
            if raw_ref.isdigit() and uid > 0:
                ref_id = int(raw_ref)
                if ref_id > 0 and ref_id != uid and hasattr(repos, "set_referred_by"):
                    try:
                        await repos.set_referred_by(uid, ref_id)
                    except Exception as exc:
                        logger.debug("Referral attribution skipped for user=%s: %s", uid, type(exc).__name__)
        if payload.startswith("done_"):
            from middlewares.command_reaction import schedule_command_reaction
            from services.auto_delete import schedule_message_deletion
            from services.file_delivery import send_file_warning_reply

            msg_chat_id = int(getattr(getattr(message, "chat", None), "id", 0) or uid)
            msg_id_in = int(getattr(message, "message_id", 0) or 0)
            if msg_chat_id and msg_id_in > 0:
                schedule_command_reaction(bot, msg_chat_id, msg_id_in, deep_link=True)

            done_token = payload[5:].strip()
            done_info: dict | None = None
            if cache and done_token:
                raw_done = await cache.get_json(f"done:{done_token}")
                if isinstance(raw_done, dict):
                    done_info = raw_done
                await cache.delete(f"done:{done_token}")
            # Send the persistent Important Warning only if it wasn't already sent or scheduled with the file.
            if (
                done_info
                and not int(done_info.get("warning_msg_id") or 0)
                and not bool(done_info.get("warning_scheduled"))
            ):
                file_msg_id = int(done_info.get("file_msg_id") or 0)
                del_mins = int(done_info.get("auto_delete_minutes") or 0)
                if del_mins > 0:
                    warn_id = await send_file_warning_reply(
                        bot,
                        chat_id=uid,
                        file_message_id=file_msg_id,
                        auto_delete_minutes=del_mins,
                    )
                    if warn_id > 0:
                        try:
                            await schedule_message_deletion(
                                repos,
                                chat_id=uid,
                                message_id=warn_id,
                                minutes=del_mins,
                            )
                        except Exception as exc:
                            logger.warning(
                                "Failed to persist done_ warning auto-delete (chat=%s msg=%s): %s",
                                uid,
                                warn_id,
                                type(exc).__name__,
                            )
            return
        if payload.startswith("mv_"):
            mv_token = payload[3:].strip()
            allowed, tier_info = await premium.consume_request(
                uid,
                is_admin=is_admin,
                handler="start_mv_deeplink",
            )
            if not allowed:
                if tier_info.get("error"):
                    sent_err = await message.answer(tr(t, "quota_error_text"), link_preview_options=_NO_PREVIEW)
                    schedule_object_delete(sent_err, delay_seconds=TEMP_ALERT_AUTO_DELETE_SECONDS, bot=bot)
                    return
                await message.answer(
                    format_quota_exceeded_text(tier_info["daily_limit"], t=t),
                    reply_markup=quota_exceeded_keyboard(is_group=False, t=t),
                    link_preview_options=_NO_PREVIEW,
                )
                return
            post = await repos.get_update_post_by_token(mv_token) if mv_token else None
            if post and post.get("query"):
                from handlers.user.search import execute_search_screen

                text, kb, poster = await execute_search_screen(
                    user_id=uid,
                    raw_query=str(post["query"]),
                    repos=repos,
                    cache=cache,
                    premium=premium,
                    settings=settings,
                    tmdb=tmdb,
                    t=t,
                    is_admin=is_admin,
                    count_quota=False,
                    quota_already_counted=True,
                )
                try:
                    await render_screen(message, text=text, reply_markup=kb, photo=poster)
                except Exception as exc:
                    logger.warning("Deep-link search photo failed (%s); falling back to text.", type(exc).__name__)
                    await render_screen(message, text=text, reply_markup=kb, photo=None)
                from services.lucky_offer import schedule_low_credit_reminder

                schedule_low_credit_reminder(
                    bot,
                    chat_id=uid,
                    user_id=uid,
                    tier_info=tier_info,
                    repos=repos,
                    settings=settings,
                    is_group=False,
                )
                return
            sent_fb = await message.answer(
                tr(t, "start_mv_fallback", "Please type the movie name below to search our library."),
                link_preview_options=_NO_PREVIEW,
            )
            schedule_object_delete(sent_fb, delay_seconds=TEMP_ALERT_AUTO_DELETE_SECONDS, bot=bot)
            from services.lucky_offer import schedule_low_credit_reminder

            schedule_low_credit_reminder(
                bot,
                chat_id=uid,
                user_id=uid,
                tier_info=tier_info,
                repos=repos,
                settings=settings,
                is_group=False,
            )
            return
        if payload.startswith("movie_"):
            movie_key = payload[6:].strip().lower()
            post = None
            get_by_key = getattr(repos, "get_update_post_by_movie_key", None)
            if callable(get_by_key) and movie_key:
                post = await get_by_key(movie_key)
            if not post and movie_key and hasattr(repos, "get_update_post_by_token"):
                post = await repos.get_update_post_by_token(movie_key)

            search_query = ""
            post_year: int | None = None
            if isinstance(post, dict):
                search_query = str(post.get("query") or post.get("title") or "").strip()
                raw_py = post.get("year")
                if raw_py:
                    try:
                        post_year = int(raw_py)
                    except (TypeError, ValueError):
                        post_year = None
            if post_year is None and movie_key:
                yr_match = re.search(r"_(\d{4})$", movie_key)
                if yr_match:
                    cand = int(yr_match.group(1))
                    if 1900 <= cand <= 2100:
                        post_year = cand
            if not search_query and movie_key:
                stripped_key = re.sub(r"_\d{4}$", "", movie_key) if post_year else movie_key
                search_query = re.sub(r"_+", " ", stripped_key).strip()

            if search_query:
                from handlers.user.search import execute_search_screen

                text, kb, poster = await execute_search_screen(
                    user_id=uid,
                    raw_query=search_query,
                    repos=repos,
                    cache=cache,
                    premium=premium,
                    settings=settings,
                    tmdb=tmdb,
                    t=t,
                    is_admin=is_admin,
                    year_override=post_year,
                    count_quota=False,
                    quota_already_counted=False,
                )
                try:
                    await render_screen(message, text=text, reply_markup=kb, photo=poster)
                except Exception as exc:
                    logger.warning("Movie deep-link photo failed (%s); falling back to text.", type(exc).__name__)
                    await render_screen(message, text=text, reply_markup=kb, photo=None)
                return
            sent_fb = await message.answer(
                tr(t, "start_mv_fallback", "Please type the movie name below to search our library."),
                link_preview_options=_NO_PREVIEW,
            )
            schedule_object_delete(sent_fb, delay_seconds=TEMP_ALERT_AUTO_DELETE_SECONDS, bot=bot)
            return
        if payload.startswith(("get_", "file_")):
            from middlewares.command_reaction import schedule_command_reaction

            msg_chat_id = int(getattr(getattr(message, "chat", None), "id", 0) or uid)
            msg_id_in = int(getattr(message, "message_id", 0) or 0)
            if msg_chat_id and msg_id_in > 0:
                schedule_command_reaction(bot, msg_chat_id, msg_id_in, deep_link=True)

            fp_token = payload.split("_", 1)[1].strip()
            resolved_fp = fp_token
            cached_dl = await cache.get_json(f"dlfile:{fp_token}") if cache else None
            if isinstance(cached_dl, dict) and cached_dl.get("fingerprint"):
                resolved_fp = str(cached_dl["fingerprint"])

            doc = await repos.get_file_by_fingerprint(resolved_fp)
            if not doc and resolved_fp:
                doc = await repos.db["files"].find_one({"fingerprint": {"$regex": f"^{re.escape(resolved_fp)}"}})
            if not doc:
                sent_nf = await message.answer(t("file_not_found"), link_preview_options=_NO_PREVIEW)
                schedule_object_delete(sent_nf, delay_seconds=TEMP_ALERT_AUTO_DELETE_SECONDS, bot=bot)
                return

            paid_key = f"dlpaid:{fp_token}:{uid}"
            already_paid = False
            if cache:
                async with _PAID_LOCK:
                    if await cache.get_json(paid_key):
                        await cache.delete(paid_key)
                        already_paid = True
            charged_now = False
            tier_info_after: dict | None = None
            if not already_paid:
                allowed, tier_info = await premium.consume_request(
                    uid,
                    is_admin=is_admin,
                    handler="start_file_deeplink",
                )
                if not allowed:
                    if tier_info.get("error"):
                        sent_err = await message.answer(tr(t, "quota_error_text"), link_preview_options=_NO_PREVIEW)
                        schedule_object_delete(sent_err, delay_seconds=TEMP_ALERT_AUTO_DELETE_SECONDS, bot=bot)
                        return
                    await message.answer(
                        format_quota_exceeded_text(tier_info["daily_limit"], t=t),
                        reply_markup=quota_exceeded_keyboard(is_group=False, t=t),
                        link_preview_options=_NO_PREVIEW,
                    )
                    return
                charged_now = True
                tier_info_after = tier_info

            from utils.content_protect import resolve_user_protect_content

            effective_protect = await resolve_user_protect_content(repos, uid, cache=cache)
            res = await send_file_to_pm(
                bot,
                user_id=uid,
                doc=doc,
                settings=settings,
                repos=repos,
                cache=cache,
                protect_content=effective_protect,
            )
            if not res["ok"]:
                if res.get("reason") == "forbidden":
                    if charged_now:
                        await premium.refund_request(uid, is_admin=is_admin)
                    elif already_paid and cache:
                        await cache.set_json(paid_key, {"ok": True}, ttl=900)
                sent_nf = await message.answer(t("file_not_found"), link_preview_options=_NO_PREVIEW)
                schedule_object_delete(sent_nf, delay_seconds=TEMP_ALERT_AUTO_DELETE_SECONDS, bot=bot)
                return
            if charged_now and tier_info_after is not None:
                from services.lucky_offer import LOW_CREDIT_DELAY_SECONDS, schedule_low_credit_reminder

                reminder_delay = float(res.get("warning_delay_seconds") or 0.0) + float(LOW_CREDIT_DELAY_SECONDS)
                schedule_low_credit_reminder(
                    bot,
                    chat_id=uid,
                    user_id=uid,
                    tier_info=tier_info_after,
                    repos=repos,
                    settings=settings,
                    is_group=False,
                    delay_seconds=reminder_delay,
                )
            return

    if uid > 0 and hasattr(premium, "maybe_activate_free_trial"):
        try:
            await premium.maybe_activate_free_trial(uid, is_admin=is_admin)
        except Exception as exc:
            logger.debug("Free trial check skipped on /start for user=%s: %s", uid, type(exc).__name__)
    caption, ident = await _render_start_caption(
        settings=settings,
        repos=repos,
        db_manager=db_manager,
        t=t,
        user_name=getattr(message.from_user, "first_name", "") if message.from_user else "",
    )
    from utils.vip import is_user_vip, wrap_vip_royal_ui

    if await is_user_vip(repos, uid):
        caption = wrap_vip_royal_ui(caption, max_len=1020)
    kb = main_menu_keyboard(
        t,
        is_admin=is_admin,
        movie_group=ident["movie_group"],
        update_channel=ident["update_channel"],
    )
    sent_welcome = await _send_start_banner(message, caption=caption, reply_markup=kb, settings=settings, user_id=uid)
    if sent_welcome is not None:
        schedule_object_delete(
            sent_welcome,
            delay_seconds=START_WELCOME_AUTO_DELETE_SECONDS,
            bot=bot,
        )
    schedule_object_delete(
        message,
        delay_seconds=START_WELCOME_AUTO_DELETE_SECONDS,
        bot=bot,
    )


def _pick_home_banner_photo(settings: Settings, user_id: int) -> object | None:
    if settings.banner_urls:
        _, chosen = _next_banner_candidate(list(settings.banner_urls), user_id)
        return str(chosen)
    if settings.banner_url:
        return settings.banner_url
    local_banners = list_local_banner_paths()
    if local_banners:
        _, first_path = _next_banner_candidate(local_banners, user_id)
        return FSInputFile(str(first_path.resolve()))
    return None


@router.callback_query(F.data == "menu:home")
async def cb_home(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    t: Translator,
    is_admin: bool = False,
) -> None:
    _cancel_start_font_cycle(callback)
    caption, ident = await _render_start_caption(
        settings=settings,
        repos=repos,
        db_manager=db_manager,
        t=t,
        user_name=getattr(callback.from_user, "first_name", "") if callback.from_user else "",
    )
    from utils.vip import is_user_vip, wrap_vip_royal_ui

    home_uid = callback.from_user.id if callback.from_user else 0
    if await is_user_vip(repos, home_uid):
        caption = wrap_vip_royal_ui(caption, max_len=1020)
    kb = main_menu_keyboard(
        t,
        is_admin=is_admin,
        movie_group=ident["movie_group"],
        update_channel=ident["update_channel"],
    )
    if callback.message:
        uid = callback.from_user.id if callback.from_user else 0
        if is_media_message(callback.message):
            try:
                await safe_edit_callback(
                    callback,
                    caption,
                    reply_markup=kb,
                )
                schedule_or_reset_object_delete(
                    callback.message,
                    delay_seconds=START_IDLE_RESET_SECONDS,
                    bot=getattr(callback, "bot", None),
                )
                await callback.answer()
                return
            except TelegramAPIError as exc:
                if "message is not modified" in str(exc).lower():
                    await callback.answer()
                    return
                logger.debug("edit_caption on /start banner failed (%s); falling back to banner swap.", exc)
        photo = _pick_home_banner_photo(settings, uid)
        try:
            await render_screen(
                callback,
                text=caption,
                reply_markup=kb,
                photo=photo,
                preserve_media=True,
            )
        except Exception as exc:
            logger.warning("Home banner render failed (%s); falling back to text.", type(exc).__name__)
            await render_screen(
                callback,
                text=caption,
                reply_markup=kb,
                photo=None,
                preserve_media=True,
            )
    if callback.message:
        schedule_or_reset_object_delete(
            callback.message,
            delay_seconds=START_IDLE_RESET_SECONDS,
            bot=getattr(callback, "bot", None),
        )
    await callback.answer()


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def _cancel_start_font_cycle(callback: CallbackQuery) -> None:
    msg = getattr(callback, "message", None)
    if msg is None:
        return
    cid = getattr(getattr(msg, "chat", None), "id", None)
    mid = getattr(msg, "message_id", None)
    if (
        isinstance(cid, int)
        and not isinstance(cid, bool)
        and isinstance(mid, int)
        and not isinstance(mid, bool)
    ):
        cancel_font_animation(cid, mid)


@router.callback_query(F.data == "menu:more")
async def cb_more_menu(callback: CallbackQuery, t: Translator, state=None) -> None:
    """Render secondary options submenu cleanly in place without stacking messages."""
    _cancel_start_font_cycle(callback)
    if state is not None:
        try:
            await state.clear()
        except Exception:
            pass
    text = tr(t, "more_menu_text")
    sent = await render_screen(
        callback,
        text=text,
        reply_markup=more_menu_keyboard(t),
        photo=None,
        preserve_media=True,
    )
    if sent is not None:
        schedule_or_reset_object_delete(
            sent,
            delay_seconds=START_IDLE_RESET_SECONDS,
            bot=getattr(callback, "bot", None),
        )
    else:
        reset_if_sliding_active(callback, delay_seconds=START_IDLE_RESET_SECONDS)
    await callback.answer()


@router.callback_query(F.data == "menu:top")
async def cb_top_searches(
    callback: CallbackQuery,
    premium,
    t: Translator,
    is_admin: bool = False,
) -> None:
    _cancel_start_font_cycle(callback)
    allowed, tier_info = await premium.check_search_allowed(
        callback.from_user.id,
        is_admin=is_admin,
        handler="cb_top_menu",
    )
    if not allowed:
        if tier_info.get("error"):
            await safe_edit_or_send(callback, tr(t, "quota_error_text"))
            await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=False)
            return
        await safe_edit_or_send(
            callback,
            format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=False, t=t),
        )
        await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=False)
        return
    text = tr(t, "top_searches_text")
    reset_if_sliding_active(callback, delay_seconds=START_IDLE_RESET_SECONDS)
    await safe_edit_or_send(callback, text, reply_markup=top_searches_keyboard(t))
    await callback.answer()


def _build_help_body(t: Translator, *, is_admin: bool = False, is_owner: bool = False) -> str:
    body = tr(t, "help_text")
    if is_admin or is_owner:
        admin_part = tr(t, "help_admin_text", _ADMIN_HELP_SECTION)
        body += admin_part
    if is_owner:
        owner_part = tr(
            t,
            "help_owner_text",
            "\n\n<b>Owner-Only Commands</b>\n/addadmin · /removeadmin · /backup · /restore · /resetdb",
        )
        body += owner_part
    return body


@router.message(Command("help"))
async def cmd_help(message: Message, t: Translator, is_admin: bool = False, is_owner: bool = False) -> None:
    body = _build_help_body(t, is_admin=is_admin, is_owner=is_owner)
    await message.answer(
        body,
        reply_markup=help_about_keyboard(t),
        link_preview_options=_NO_PREVIEW,
    )


@router.callback_query(F.data == "menu:help")
async def cb_help(callback: CallbackQuery, t: Translator, is_admin: bool = False, is_owner: bool = False) -> None:
    _cancel_start_font_cycle(callback)
    body = _build_help_body(t, is_admin=is_admin, is_owner=is_owner)
    reset_if_sliding_active(callback, delay_seconds=START_IDLE_RESET_SECONDS)
    await safe_edit_or_send(callback, body, reply_markup=help_about_keyboard(t))
    await callback.answer()


async def _build_info_payload(
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
    *,
    from_file: bool = False,
    t: Translator | None = None,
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

    header_block = tr(
        t,
        "info_title",
        bot_name=escape_html(settings.bot_name),
        bot_version=escape_html(settings.bot_version),
    )
    if custom_about:
        body_lines = [
            header_block,
            f"{escape_html(custom_about)}\n",
            tr(t, "info_active_operator", owner=owner_display),
        ]
    else:
        db_status = (
            tr(t, "info_db_online", "Online")
            if db_manager.is_connected
            else tr(t, "info_db_reconnecting", "Reconnecting")
        )
        body_lines = [
            header_block,
            tr(t, "info_active_operator", owner=owner_display),
            tr(t, "info_database", status=db_status),
            tr(t, "info_uptime", uptime=format_uptime(started_at)),
        ]

    body_lines.append(tr(t, "info_creator_footer", creator_link=creator_link))
    kb = info_keyboard(
        creator_movie_group=ident["creator_movie_group"],
        creator_update_channel=ident["creator_update_channel"],
        creator_support_group=ident["creator_support_group"],
        from_file=from_file,
        t=t,
    )
    return "\n".join(body_lines), kb


@router.message(Command("about"))
async def cmd_about(
    message: Message,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
    t: Translator | None = None,
) -> None:
    text, kb = await _build_info_payload(settings, repos, db_manager, started_at, from_file=False, t=t)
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
    t: Translator | None = None,
) -> None:
    _cancel_start_font_cycle(callback)
    text, kb = await _build_info_payload(settings, repos, db_manager, started_at, from_file=False, t=t)
    reset_if_sliding_active(callback, delay_seconds=START_IDLE_RESET_SECONDS)
    await safe_edit_or_send(callback, text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "info:creator")
async def cb_info_from_file(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    db_manager: DatabaseManager,
    started_at,
    t: Translator | None = None,
) -> None:
    """Open Info card from a delivered movie/file message without editing/overwriting the file."""
    text, kb = await _build_info_payload(settings, repos, db_manager, started_at, from_file=True, t=t)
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
    _cancel_start_font_cycle(callback)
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
        await callback.answer(t("force_sub_missing"), show_alert=False)
        return
    verified_text = t("force_sub_verified")
    await callback.answer(verified_text, show_alert=False)
    if callback.message:
        schedule_object_delete(
            callback.message,
            delay_seconds=FSUB_VERIFY_DELETE_SECONDS,
            bot=bot,
        )
        badge_text = verified_text if verified_text.lstrip().startswith("✅") else f"✅ {verified_text}"
        try:
            success_msg = await callback.message.answer(badge_text, link_preview_options=_NO_PREVIEW)
        except Exception as exc:
            logger.debug("Force-sub verification success notice skipped (%s).", type(exc).__name__)
            success_msg = None
        if success_msg is not None:
            schedule_object_delete(
                success_msg,
                delay_seconds=FSUB_VERIFY_DELETE_SECONDS,
                bot=bot,
            )
    caption, ident = await _render_start_caption(
        settings=settings,
        repos=repos,
        db_manager=db_manager,
        t=t,
        user_name=getattr(callback.from_user, "first_name", "") if callback.from_user else "",
    )
    kb = main_menu_keyboard(
        t,
        is_admin=is_admin,
        movie_group=ident["movie_group"],
        update_channel=ident["update_channel"],
    )
    if callback.message:
        sent_welcome = await _send_start_banner(
            callback.message,
            caption=caption,
            reply_markup=kb,
            settings=settings,
            user_id=callback.from_user.id if callback.from_user else 0,
        )
        if sent_welcome is not None:
            schedule_object_delete(
                sent_welcome,
                delay_seconds=START_WELCOME_AUTO_DELETE_SECONDS,
                bot=bot,
            )


async def _send_developer_profile(
    target_event: CallbackQuery | Message,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
    *,
    back_callback: str = "menu:info",
) -> None:
    """Render Original Creator Developer photo card in-place (URL -> local asset -> text fallback)."""
    profile = await repos.get_setting("bot_profile", {}) or {}
    ident = resolve_operator_identity(settings, profile)
    creator_link = f'<a href="{escape_html(ident["creator_url"])}">@{escape_html(ident["creator_handle"])}</a>'
    caption = tr(
        t,
        "developer_card_text",
        creator_link=creator_link,
        bot_name=escape_html(settings.bot_name),
        bot_version=escape_html(settings.bot_version),
    )
    kb = developer_profile_keyboard(
        t,
        creator_movie_group=ident["creator_movie_group"],
        creator_update_channel=ident["creator_update_channel"],
        creator_support_group=ident["creator_support_group"],
        back_callback=back_callback,
    )

    photo_candidates: list[object] = []
    if settings.developer_photo_url:
        photo_candidates.append(settings.developer_photo_url)
    dev_path = resolve_developer_photo_path()
    if dev_path is not None:
        photo_candidates.append(FSInputFile(str(dev_path.resolve())))
    else:
        logger.warning("Local developer photo missing; falling back to text.")

    for candidate in photo_candidates:
        try:
            await render_screen(
                target_event,
                text=caption,
                reply_markup=kb,
                photo=candidate,
                preserve_media=True,
            )
            return
        except Exception as exc:
            logger.warning(
                "Developer photo candidate failed (%s: %s); trying next fallback.",
                type(exc).__name__,
                exc,
            )

    await render_screen(
        target_event,
        text=caption,
        reply_markup=kb,
        photo=None,
        preserve_media=True,
    )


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
    _cancel_start_font_cycle(callback)
    await _send_developer_profile(callback, settings, repos, t, back_callback="menu:info")
    await callback.answer()


@router.callback_query(F.data == "info:developer:file")
async def cb_developer_from_file(
    callback: CallbackQuery,
    settings: Settings,
    repos: DatabaseRepositories,
    t: Translator,
) -> None:
    await _send_developer_profile(callback, settings, repos, t, back_callback="info:creator")
    await callback.answer()


@router.callback_query(F.data == "fsm:cancel")
async def cb_fsm_cancel(
    callback: CallbackQuery,
    state: FSMContext | None = None,
) -> None:
    """Global red inline Cancel button handler: clears FSM state & cancels active animations."""
    _cancel_start_font_cycle(callback)
    if state is not None:
        try:
            await state.clear()
        except Exception:
            pass
    try:
        await callback.answer("❌ Action cancelled.", show_alert=False)
    except Exception:
        pass
    if callback.message is not None:
        try:
            await render_screen(
                callback,
                text="❌ <b>Action cancelled.</b>",
                reply_markup=None,
                photo=None,
                preserve_media=True,
            )
        except Exception:
            try:
                await callback.message.answer("❌ <b>Action cancelled.</b>", link_preview_options=_NO_PREVIEW)
            except Exception:
                pass


@router.callback_query(F.data == "noop")
async def cb_noop(callback: CallbackQuery) -> None:
    await callback.answer()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
