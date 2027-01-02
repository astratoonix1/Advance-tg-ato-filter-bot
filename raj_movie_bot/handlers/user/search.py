# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Auto-filter search (PM, groups & supergroups), strictly PM delivery, and atomic IST quota."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import secrets
from datetime import timedelta
from typing import Any, Callable

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command
from aiogram.types import CallbackQuery, LinkPreviewOptions, Message

from config import Settings
from database.repositories import DatabaseRepositories
from indexing.matcher import correct_spelling, rank_file_matches
from indexing.parser import parse_search_filters
from keyboards.user_kb import (
    SEARCH_LANG_CODE_TO_VALUE,
    back_home_keyboard,
    filter_empty_keyboard,
    force_sub_keyboard,
    language_filter_keyboard,
    pm_start_deeplink_keyboard,
    quota_exceeded_keyboard,
    request_admin_keyboard,
    request_confirmed_google_keyboard,
    search_results_keyboard,
    year_decade_keyboard,
    year_picker_keyboard,
)
from localization.manager import tr
from middlewares.chat_mode import (
    is_group_only_mode,
    is_private_only_mode,
    send_group_only_notice,
    send_private_only_notice,
)
from services.ai_messages import get_friendly_message
from services.ai_support import GeminiSupportService, contains_emoji, is_bot_help_query
from services.auto_delete import (
    FSUB_PROMPT_AUTO_DELETE_SECONDS,
    SEARCH_IDLE_DELETE_SECONDS,
    SEARCH_IDLE_RESET_SECONDS,
    TEMP_ALERT_AUTO_DELETE_SECONDS,
    schedule_message_deletion,
    schedule_object_delete,
    schedule_or_reset_delete,
)
from services.cache import CacheService
from services.file_delivery import send_file_to_pm
from services.force_sub import ForceSubscribeService
from services.movie_requests import submit_movie_request
from services.premium import PremiumService, format_quota_exceeded_text, is_tier_premium_active
from services.lucky_offer import (
    LOW_CREDIT_DELAY_SECONDS,
    format_lucky_offer_card,
    get_or_roll_lucky_offer,
    schedule_low_credit_reminder,
)
from utils.group_redirect import detect_private_redirect_topic, send_group_private_redirect
from services.search_tracker import (
    build_google_search_url,
    clean_display_name,
    format_missing_movie_reply,
    record_missing_search,
)
from tmdb.client import TMDBClient
from tmdb.formatter import poster_url
from utils.log_channel import LogChannelService
from utils.pagination import paginate_items, parse_callback_data
from utils.security import escape_html, sanitize_query
from utils.telegram_ui import react_with_like, safe_edit_or_send
from utils.time_utils import utc_now
from utils.ui import render_screen
from utils.welcome_media import send_local_welcome_asset

logger = logging.getLogger(__name__)
router = Router(name="user_search")
Translator = Callable[..., str]
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
_BOT_USERNAME_CACHE: dict[int, str] = {}

GROUP_CLICK_DELETE_SECONDS = 5
_bg_tasks: set[asyncio.Task[Any]] = set()
_CLEANUP_IN_PROGRESS: set[tuple[int, str]] = set()
_QCNT_LOCK = asyncio.Lock()


def _is_group_chat(chat: Any) -> bool:
    return getattr(chat, "type", "") in ("group", "supergroup")


async def _enforce_force_sub_guard(
    event: Message | CallbackQuery,
    *,
    bot: Bot,
    force_sub: ForceSubscribeService | None,
    user_id: int,
    is_admin: bool,
    t: Translator,
    source: str = "search",
) -> bool:
    """Return True if allowed, or send Join Channel + Verify keyboard and return False."""
    if is_admin:
        logger.info(
            "[FSUB_TRACE] layer=%s user_id=%s is_admin_bypass=True fsub_enabled=N/A channels=N/A result=ALLOW_ADMIN_BYPASS",
            source,
            user_id,
        )
        return True
    if force_sub is None:
        logger.info(
            "[FSUB_TRACE] layer=%s user_id=%s is_admin_bypass=False fsub_enabled=NONE channels=[] result=ALLOW_NO_SERVICE",
            source,
            user_id,
        )
        return True

    fsub_enabled = False
    fsub_channels: list[int] = []
    inspect_fn = getattr(force_sub, "inspect_status", None)
    if callable(inspect_fn):
        try:
            fsub_enabled, fsub_channels = await inspect_fn()
        except Exception:
            pass

    missing = await force_sub.missing_channels(bot, user_id)
    if not missing:
        result = (
            "ALLOW_FSUB_DISABLED"
            if not fsub_enabled
            else ("ALLOW_NO_CHANNELS" if not fsub_channels else "ALLOW_MEMBER")
        )
        logger.info(
            "[FSUB_TRACE] layer=%s user_id=%s is_admin_bypass=False fsub_enabled=%s channels=%s result=%s",
            source,
            user_id,
            fsub_enabled,
            fsub_channels,
            result,
        )
        return True

    missing_ids = [ch.get("channel_id") for ch in missing]
    logger.info(
        "[FSUB_TRACE] layer=%s user_id=%s is_admin_bypass=False fsub_enabled=%s channels=%s result=BLOCK_MISSING:%s",
        source,
        user_id,
        fsub_enabled,
        fsub_channels,
        missing_ids,
    )

    prompt = tr(
        t,
        "force_sub_title",
        "<b>🔒 𝗝𝗢𝗜𝗡 𝗥𝗘𝗤𝗨𝗜𝗥𝗘𝗗 𝗖𝗛𝗔𝗡𝗡𝗘𝗟𝗦</b>\n━━━━━━━━━━━━━━━━\nPlease join the required channel(s) below first, then tap <b>🔄 Verify / Try Again</b>.",
    )
    verify_label = tr(t, "btn_verify_join", "🔄 Verify / Try Again")
    kb = force_sub_keyboard(missing, verify_label, t=t)

    sent_prompt = None
    if isinstance(event, CallbackQuery) or hasattr(event, "data"):
        try:
            await event.answer(
                tr(t, "force_sub_missing", "Please join all required channels before verifying."),
                show_alert=False,
            )
        except Exception:
            pass
        msg_obj = getattr(event, "message", None)
        if msg_obj is not None:
            try:
                sent_prompt = await send_local_welcome_asset(
                    msg_obj,
                    caption=prompt,
                    reply_markup=kb,
                    link_preview_options=_NO_PREVIEW,
                    fallback_to_text=True,
                )
            except (TelegramForbiddenError, TelegramBadRequest):
                pass
    else:
        try:
            sent_prompt = await send_local_welcome_asset(
                event,
                caption=prompt,
                reply_markup=kb,
                link_preview_options=_NO_PREVIEW,
                fallback_to_text=True,
            )
        except (TelegramForbiddenError, TelegramBadRequest):
            pass
    if sent_prompt is not None:
        schedule_object_delete(
            sent_prompt,
            delay_seconds=FSUB_PROMPT_AUTO_DELETE_SECONDS,
            bot=bot,
        )
    return False


def _query_token(raw_query: str) -> str:
    """Hash helper for cache lookup keys."""
    return hashlib.sha1(raw_query.lower().encode("utf-8")).hexdigest()[:10]


def _new_session_token() -> str:
    """Unique per-search session token so brand-new searches never reuse old qcnt flags."""
    return secrets.token_hex(5)


def _strip_bot_mention(text: str, bot_username: str = "") -> str:
    cleaned = (text or "").strip()
    if bot_username:
        cleaned = re.sub(rf"@{re.escape(bot_username.lstrip('@'))}\b", "", cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


async def _get_bot_username(bot: Bot) -> str:
    bot_key = id(bot)
    cached = _BOT_USERNAME_CACHE.get(bot_key)
    if cached:
        return cached
    try:
        me = await bot.get_me()
        uname = str(getattr(me, "username", "") or "").strip().lstrip("@")
        if uname:
            _BOT_USERNAME_CACHE[bot_key] = uname
        return uname
    except Exception:
        return ""


def _extract_session_token_from_markup(reply_markup: Any | None) -> str:
    """Extract the search session token embedded in result inline keyboard callbacks."""
    rows = getattr(reply_markup, "inline_keyboard", None) or []
    for row in rows:
        for btn in row:
            cb = str(getattr(btn, "callback_data", "") or "")
            if cb.startswith("file:"):
                parts = cb.split(":")
                if len(parts) >= 3 and parts[2]:
                    return parts[2]
            if cb.startswith(("sq:", "reqadm:", "sugg:", "sfl:", "sfs:", "sfy:", "sfd:", "sfyr:", "sfclr:")):
                parts = cb.split(":")
                if len(parts) >= 2 and parts[1]:
                    return parts[1]
    return ""


async def _record_group_search_msg_id(
    cache: CacheService | None,
    *,
    chat_id: int,
    q_token: str,
    message_id: int,
) -> None:
    """Append a bot-sent message ID to the group search session's tracked list."""
    if cache is None or not q_token or chat_id == 0 or message_id <= 0:
        return
    key = f"gsmsg:{int(chat_id)}:{q_token}"
    try:
        existing = await cache.get_json(key)
        ids: list[int] = []
        if isinstance(existing, dict) and isinstance(existing.get("search_msg_ids"), list):
            ids = [int(x) for x in existing["search_msg_ids"] if int(x) > 0]
        if int(message_id) not in ids:
            ids.append(int(message_id))
        await cache.set_json(key, {"search_msg_ids": ids}, ttl=3600)
    except Exception:
        logger.debug("Failed to record group search_msg_id for chat=%s tok=%s", chat_id, q_token)


async def _run_delayed_group_cleanup(
    bot: Bot,
    repos: DatabaseRepositories,
    cache: CacheService | None,
    *,
    chat_id: int,
    q_token: str,
    msg_ids: list[int],
    session_key: tuple[int, str],
    delay_seconds: int = GROUP_CLICK_DELETE_SECONDS,
) -> None:
    """Sleep 5s then delete every tracked group search message and clear pending_deletes."""
    try:
        await asyncio.sleep(max(0, delay_seconds))
        for mid in msg_ids:
            try:
                await bot.delete_message(chat_id=int(chat_id), message_id=int(mid))
            except (TelegramBadRequest, TelegramForbiddenError, TelegramAPIError):
                pass
            except Exception as exc:
                logger.debug("Unexpected error deleting group msg=%s in chat=%s: %s", mid, chat_id, type(exc).__name__)
            try:
                await repos.remove_pending_delete(int(chat_id), int(mid))
            except Exception:
                pass
        if cache is not None and q_token:
            try:
                await cache.delete(f"gsmsg:{int(chat_id)}:{q_token}")
            except Exception:
                pass
    finally:
        _CLEANUP_IN_PROGRESS.discard(session_key)


async def _schedule_group_click_cleanup(
    bot: Bot,
    repos: DatabaseRepositories,
    cache: CacheService | None,
    *,
    chat_id: int,
    q_token: str,
    clicked_msg_id: int,
    delay_seconds: int = GROUP_CLICK_DELETE_SECONDS,
) -> asyncio.Task[Any] | None:
    """Persist restart-safe 5s fallback and spawn a strong-referenced deletion task."""
    if chat_id == 0:
        return None
    session_key = (int(chat_id), q_token or str(clicked_msg_id))
    if session_key in _CLEANUP_IN_PROGRESS:
        return None

    msg_ids: list[int] = []
    if cache is not None and q_token:
        try:
            stored = await cache.get_json(f"gsmsg:{int(chat_id)}:{q_token}")
            if isinstance(stored, dict) and isinstance(stored.get("search_msg_ids"), list):
                for raw_id in stored["search_msg_ids"]:
                    mid = int(raw_id)
                    if mid > 0 and mid not in msg_ids:
                        msg_ids.append(mid)
        except Exception:
            pass
    if int(clicked_msg_id) > 0 and int(clicked_msg_id) not in msg_ids:
        msg_ids.append(int(clicked_msg_id))
    if not msg_ids:
        return None

    delete_at = utc_now() + timedelta(seconds=max(1, int(delay_seconds)))
    for mid in msg_ids:
        try:
            await repos.schedule_pending_delete(
                chat_id=int(chat_id),
                message_id=int(mid),
                delete_at=delete_at,
            )
        except Exception:
            pass

    _CLEANUP_IN_PROGRESS.add(session_key)
    task = asyncio.create_task(
        _run_delayed_group_cleanup(
            bot,
            repos,
            cache,
            chat_id=int(chat_id),
            q_token=q_token,
            msg_ids=msg_ids,
            session_key=session_key,
            delay_seconds=delay_seconds,
        )
    )
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)
    return task


async def _fetch_search_tmdb_poster(
    *,
    tmdb: TMDBClient | None,
    clean_title: str,
    year: int | None,
    enabled: bool,
) -> str | None:
    """Fetch top TMDB poster URL when toggle is ON; silently skip/return None otherwise."""
    if not enabled or tmdb is None or not tmdb.is_configured or not clean_title:
        return None
    try:
        best = await tmdb.find_best_match(clean_title, year=year)
        if not best:
            return None
        path = best.get("poster_path") or best.get("backdrop_path")
        return poster_url(path) if path else None
    except Exception as exc:
        logger.debug("TMDB search banner fetch skipped (%s).", type(exc).__name__)
        return None


async def _maybe_reward_referrer(
    *,
    repos: DatabaseRepositories,
    settings: Settings,
    user_id: int,
    bot: Bot | None = None,
    t: Translator | None = None,
) -> None:
    """Credit the referrer once when an invited user completes their first search."""
    if not hasattr(repos, "claim_referral_reward"):
        return
    try:
        reward_amt = max(1, int(getattr(settings, "referral_reward_searches", 2) or 2))
        claimed = await repos.claim_referral_reward(user_id, reward_searches=reward_amt)
        if not claimed:
            return
        referrer_id = int(claimed.get("referrer_id") or 0)
        if bot is not None and referrer_id > 0:
            try:
                await bot.send_message(
                    referrer_id,
                    tr(
                        t,
                        "referral_reward_dm",
                        reward=claimed["reward_searches"],
                        count=claimed["referral_count"],
                        balance=claimed["extra_searches"],
                    ),
                    link_preview_options=_NO_PREVIEW,
                )
            except TelegramAPIError:
                pass
    except Exception as exc:
        logger.debug("Referral reward check skipped for user=%s: %s", user_id, type(exc).__name__)


async def execute_search_screen(
    *,
    user_id: int,
    raw_query: str,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    t: Translator,
    tmdb: TMDBClient | None = None,
    is_admin: bool = False,
    quality_override: str = "all",
    language_override: str | None = None,
    year_override: int | None = None,
    active_filter_kind: str = "",
    page: int = 1,
    count_quota: bool = True,
    quota_already_counted: bool = False,
    handler_name: str = "search",
    is_group: bool = False,
    session_token: str = "",
    bot: Bot | None = None,
    ai_support: GeminiSupportService | None = None,
) -> tuple[str, Any | None, str | None]:
    """Run auto-filter search returning (text, reply_markup, optional_tmdb_poster_url)."""
    flags = await repos.get_setting("runtime_flags", {}) or {}
    if flags.get("maintenance_mode") and not is_admin:
        return t("maintenance_notice"), None, None

    query = sanitize_query(raw_query, max_length=100)
    if len(query) < 2:
        return t("search_prompt"), None, None

    if not is_admin and hasattr(repos, "get_user") and callable(repos.get_user):
        try:
            u_doc = await repos.get_user(int(user_id))
            if isinstance(u_doc, dict) and u_doc.get("search_mute_until"):
                from utils.time_utils import ensure_utc, format_duration, utc_now

                mute_dt = ensure_utc(u_doc.get("search_mute_until"))
                now_dt = utc_now()
                if mute_dt is not None and mute_dt > now_dt:
                    left = format_duration(max(1, int((mute_dt - now_dt).total_seconds())))
                    return (
                        f"🔇 <b>Search Temporarily Muted</b>\n"
                        f"Your search access is paused for <b>{left}</b>. Please try again later.",
                        None,
                        None,
                    )
        except Exception:
            pass

    # Atomic IST daily quota check & consume (blocks immediately at limit, default 3/day)
    pending_low_credit_tier: dict[str, Any] | None = None
    if count_quota:
        allowed, tier_info = await premium.consume_request(
            user_id,
            is_admin=is_admin,
            handler=handler_name,
        )
        if not allowed:
            if tier_info.get("error"):
                return tr(t, "quota_error_text"), None, None
            is_prem_active = is_tier_premium_active(tier_info)
            exceeded_text = format_quota_exceeded_text(
                tier_info["daily_limit"],
                is_premium_active=is_prem_active,
                t=t,
            )
            if is_prem_active and not is_group and bot is not None:
                offer = await get_or_roll_lucky_offer(repos, settings, user_id)
                if offer:
                    exceeded_text = f"{exceeded_text}\n\n{format_lucky_offer_card(offer)}"
            return (
                exceeded_text,
                quota_exceeded_keyboard(is_group=is_group, is_premium_active=is_prem_active, t=t),
                None,
            )
        if bot is not None:
            pending_low_credit_tier = tier_info

    try:
        return await _execute_search_results(
            user_id=user_id,
            query=query,
            repos=repos,
            cache=cache,
            premium=premium,
            settings=settings,
            tmdb=tmdb,
            t=t,
            is_admin=is_admin,
            is_group=is_group,
            quality_override=quality_override,
            language_override=language_override,
            year_override=year_override,
            active_filter_kind=active_filter_kind,
            page=page,
            count_quota=count_quota,
            quota_already_counted=quota_already_counted,
            session_token=session_token,
            bot=bot,
            ai_support=ai_support,
            flags=flags,
        )
    finally:
        if pending_low_credit_tier is not None and bot is not None:
            schedule_low_credit_reminder(
                bot,
                chat_id=user_id,
                user_id=user_id,
                tier_info=pending_low_credit_tier,
                repos=repos,
                settings=settings,
                is_group=False,
            )


async def _execute_search_results(
    *,
    user_id: int,
    query: str,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool,
    is_group: bool,
    quality_override: str,
    language_override: str | None,
    year_override: int | None,
    active_filter_kind: str,
    page: int,
    count_quota: bool,
    quota_already_counted: bool,
    session_token: str,
    bot: Bot | None,
    ai_support: GeminiSupportService | None,
    flags: dict[str, Any],
) -> tuple[str, Any | None, str | None]:

    query_hash = _query_token(query)
    if count_quota or quota_already_counted:
        q_token = _new_session_token()
    else:
        q_token = session_token or query_hash
    clean_title, parsed_quality, parsed_lang, parsed_year = parse_search_filters(query)
    effective_quality = quality_override if quality_override != "all" else parsed_quality

    if language_override is None:
        effective_lang = parsed_lang
        stored_lang = ""
    elif language_override.strip().lower() in ("", "all"):
        effective_lang = None
        stored_lang = "all"
    else:
        effective_lang = language_override.strip().lower()
        stored_lang = effective_lang

    if year_override is None:
        effective_year = parsed_year
        stored_year: int | None = None
    elif int(year_override) <= 0:
        effective_year = None
        stored_year = 0
    else:
        effective_year = int(year_override)
        stored_year = effective_year

    from utils.vip import is_user_vip, wrap_vip_royal_ui

    is_vip = await is_user_vip(repos, user_id)
    await cache.set_json(
        f"qtok:{q_token}",
        {
            "query": query,
            "quality": quality_override or "all",
            "lang": stored_lang,
            "year": stored_year,
            "vip_owner_id": int(user_id) if is_vip else 0,
            "vip_only": bool(is_vip),
        },
        ttl=900,
    )
    # Bind single-use file-delivery credit strictly to this search session (never cross-search)
    if count_quota or quota_already_counted:
        await cache.set_json(f"qcnt:{q_token}:{int(user_id)}", {"ok": True}, ttl=900)

    cache_key = f"srch:{query_hash}:{effective_quality or 'all'}:{effective_lang or 'all'}:{effective_year or 0}"
    cached = await cache.get_json(cache_key)

    suggestion: str | None = None
    if isinstance(cached, dict) and "items" in cached:
        items = list(cached["items"])
        suggestion = cached.get("suggestion")
    else:
        tokens = [re.escape(tok) for tok in clean_title.split() if len(tok) >= 2][:6]
        db_hits = await repos.search_files(
            tokens=tokens,
            quality=effective_quality,
            language=effective_lang,
            year=effective_year,
            limit=80,
        )
        ranked = rank_file_matches(clean_title, db_hits, min_score=38.0)
        items = [_serialize_file_hit(m.item) for m in ranked]

        if not items and flags.get("fuzzy_search_enabled", True):
            vocab = await repos.list_all_file_titles(limit=2500)
            suggestion = correct_spelling(clean_title, vocab)
            if suggestion:
                await cache.set_json(f"sugg:{q_token}", {"query": suggestion}, ttl=3600)

        await cache.set_json(
            cache_key,
            {"items": items, "suggestion": suggestion},
            ttl=settings.search_cache_ttl_seconds,
        )

    if count_quota:
        await repos.record_search(user_id, query, len(items))
        if hasattr(repos, "record_user_last_search") and callable(repos.record_user_last_search):
            try:
                await repos.record_user_last_search(user_id, query)
            except Exception:
                pass
        await _maybe_reward_referrer(repos=repos, settings=settings, user_id=user_id, bot=bot, t=t)

    per_page = int(flags.get("results_per_page", settings.results_per_page))
    paged = paginate_items(items, page=page, per_page=per_page)

    tmdb_banner_on = bool(flags.get("tmdb_banner_enabled", True))
    banner_poster: str | None = None

    if not paged.items:
        # Clean Hinglish message when user applied an explicit Language or Year filter
        if active_filter_kind in ("lang", "year"):
            has_other = bool(effective_lang) if active_filter_kind == "year" else bool(effective_year)
            if active_filter_kind == "lang":
                lang_label = (effective_lang or "").title()
                empty_msg = (
                    f"😔 <b>Is language mein yeh file available nahi hai.</b>\n"
                    f"Query: <code>{escape_html(clean_display_name(query))}</code> · Language: <b>{escape_html(lang_label)}</b>"
                )
            else:
                empty_msg = (
                    f"😔 <b>Is year mein result nahi mila.</b>\n"
                    f"Query: <code>{escape_html(clean_display_name(query))}</code> · Year: <b>{effective_year}</b>"
                )
            kb = filter_empty_keyboard(
                q_token,
                filter_kind=active_filter_kind,
                quality_filter=quality_override or "all",
                has_other_filter=has_other,
                is_group=is_group,
                t=t,
            )
            return empty_msg, kb, None

        # DB-first fallback: if no movie matched in MongoDB, check strict 4+ word help query
        if ai_support is not None and ai_support.is_configured:
            if bool(flags.get("ai_assistant_enabled", True)) and is_bot_help_query(query, is_group=False):
                tier_info = await premium.get_user_tier_info(user_id, is_admin=is_admin)
                is_prem = bool(tier_info.get("is_premium") or is_admin)
                ai_res = await ai_support.ask(user_id, query, is_premium=is_prem)
                reply_txt = str(ai_res.get("text") or "").strip()
                if reply_txt:
                    if count_quota:
                        await premium.refund_request(user_id, is_admin=is_admin)
                    return reply_txt, None, None

        clean_name = clean_display_name(query)
        google_url = build_google_search_url(clean_name)
        attempt = record_missing_search(user_id, clean_name) if count_quota else 1
        not_found_text = format_missing_movie_reply(
            user_id,
            clean_name,
            attempt,
            funny_dubed=getattr(settings, "funny_dubed", ""),
        )
        if attempt <= 1 and "\n" in not_found_text:
            lead, code_line = not_found_text.split("\n", 1)
            friendly_lead = await get_friendly_message("movie_not_found_lead", lead)
            not_found_text = f"{escape_html(friendly_lead)}\n{code_line}"
        lines = [not_found_text]
        if suggestion and attempt <= 2:
            lines.append(t("search_did_you_mean", suggestion=escape_html(suggestion)))
        kb = request_admin_keyboard(
            q_token,
            suggestion=suggestion if attempt <= 2 else None,
            is_group=is_group,
            google_url=google_url,
            attempt=attempt,
            t=t,
        )
        return "\n\n".join(lines), kb, None

    banner_poster = await _fetch_search_tmdb_poster(
        tmdb=tmdb,
        clean_title=clean_title,
        year=effective_year,
        enabled=tmdb_banner_on,
    )

    header = t(
        "search_results_header",
        query=escape_html(query),
        count=paged.total_items,
        page=paged.page,
        total_pages=paged.total_pages,
    )
    filters_line: list[str] = []
    if effective_quality:
        filters_line.append(effective_quality)
    if effective_lang:
        filters_line.append(effective_lang.title())
    if effective_year:
        filters_line.append(str(effective_year))
    if filters_line:
        header += "\n" + tr(t, "search_filters_label", filters=" · ".join(filters_line))
    if is_group:
        header += "\n" + tr(t, "search_group_tap_hint")

    kb = search_results_keyboard(
        paged,
        query_token=q_token,
        t=t,
        quality_filter=quality_override,
        active_lang=effective_lang or "",
        active_year=effective_year,
        suggestion=suggestion,
        is_group=is_group,
    )
    if is_vip:
        header = wrap_vip_royal_ui(header, max_len=1020 if banner_poster else None)
    return header[:1020] if banner_poster else header, kb, banner_poster


def _serialize_file_hit(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "fingerprint": str(doc.get("fingerprint", "")),
        "title": str(doc.get("title") or doc.get("file_name") or "Movie"),
        "file_name": str(doc.get("file_name", "")),
        "quality": str(doc.get("quality") or "Unknown"),
        "year": doc.get("year"),
        "languages": list(doc.get("languages") or []),
        "file_size": int(doc.get("file_size") or 0),
    }


def _reset_search_idle_timer(
    event: CallbackQuery | Message,
    *,
    sent: Any | None = None,
    bot: Any | None = None,
    delay_seconds: float | None = None,
) -> None:
    """Start or reset the sliding idle auto-delete timer for a search result list message."""
    target = sent if sent is not None else getattr(event, "message", None)
    if target is None and isinstance(event, Message):
        target = event
    if target is None:
        return
    chat_obj = getattr(target, "chat", None)
    chat_id = int(getattr(chat_obj, "id", 0) or 0)
    msg_id = int(getattr(target, "message_id", 0) or 0)
    if chat_id == 0 or msg_id <= 0:
        return
    bot_obj = bot or getattr(event, "bot", None) or getattr(target, "bot", None)
    delay = (
        float(delay_seconds)
        if delay_seconds is not None
        else (SEARCH_IDLE_RESET_SECONDS if not isinstance(event, Message) else SEARCH_IDLE_DELETE_SECONDS)
    )
    schedule_or_reset_delete(bot_obj, chat_id, msg_id, delay, target_message=target)


async def _send_search_output(
    event: CallbackQuery | Message,
    *,
    text: str,
    reply_markup: Any | None,
    poster: str | None,
    repos: DatabaseRepositories | None = None,
    cache: CacheService | None = None,
    settings: Settings | None = None,
    session_token: str = "",
    is_group: bool = False,
) -> Any:
    sent: Any = None
    try:
        if poster:
            try:
                sent = await render_screen(
                    event,
                    text=text[:1020],
                    reply_markup=reply_markup,
                    photo=poster,
                    preserve_media=True,
                )
            except (TelegramForbiddenError, TelegramBadRequest, TelegramAPIError) as exc:
                logger.warning("Search TMDB banner failed (%s); falling back to text.", type(exc).__name__)
                sent = await render_screen(
                    event,
                    text=text,
                    reply_markup=reply_markup,
                    photo=None,
                    preserve_media=True,
                )
        else:
            sent = await render_screen(
                event,
                text=text,
                reply_markup=reply_markup,
                photo=None,
                preserve_media=True,
            )
    except TelegramForbiddenError:
        logger.warning("Bot lacks permission to send search reply in chat.")
        return None
    except TelegramBadRequest as exc:
        logger.warning("Telegram rejected search reply (%s).", type(exc).__name__)
        return None

    # Track every bot-sent message ID in this group search session for 5s post-click cleanup
    if is_group and sent is not None:
        chat_obj = getattr(event, "chat", None) or getattr(getattr(event, "message", None), "chat", None)
        chat_id = int(getattr(chat_obj, "id", 0) or 0)
        msg_id = int(getattr(sent, "message_id", 0) or 0)
        tok = session_token or _extract_session_token_from_markup(reply_markup)
        if msg_id > 0 and chat_id != 0 and tok:
            await _record_group_search_msg_id(cache, chat_id=chat_id, q_token=tok, message_id=msg_id)

    # Clean up group search messages automatically after AUTO_DELETE_MINUTES
    if (
        is_group
        and isinstance(event, Message)
        and sent is not None
        and repos is not None
        and settings is not None
        and int(getattr(settings, "auto_delete_minutes", 0) or 0) > 0
    ):
        msg_id = int(getattr(sent, "message_id", 0) or 0)
        chat_id = int(getattr(event.chat, "id", 0) or 0)
        if msg_id > 0 and chat_id != 0:
            try:
                await schedule_message_deletion(
                    repos,
                    chat_id=chat_id,
                    message_id=msg_id,
                    minutes=int(settings.auto_delete_minutes),
                )
            except Exception:
                pass
    # Sliding idle auto-delete timer on search result list (10s initial, +5s reset on interaction)
    if sent is not None:
        _reset_search_idle_timer(event, sent=sent)
    return sent


@router.callback_query(F.data == "menu:search")
async def cb_search_prompt(
    callback: CallbackQuery,
    premium: PremiumService,
    t: Translator,
    is_admin: bool = False,
) -> None:
    allowed, tier_info = await premium.check_search_allowed(
        callback.from_user.id,
        is_admin=is_admin,
        handler="cb_search_menu",
    )
    if not allowed:
        if tier_info.get("error"):
            await safe_edit_or_send(callback, tr(t, "quota_error_text"))
            await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=False)
            return
        is_prem_active = is_tier_premium_active(tier_info)
        await safe_edit_or_send(
            callback,
            format_quota_exceeded_text(tier_info["daily_limit"], is_premium_active=is_prem_active, t=t),
            reply_markup=quota_exceeded_keyboard(
                is_group=_is_group_chat(getattr(callback.message, "chat", None)),
                is_premium_active=is_prem_active,
                t=t,
            ),
        )
        await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=False)
        return
    await safe_edit_or_send(callback, t("search_prompt"), reply_markup=back_home_keyboard(t))
    await callback.answer()


@router.message(Command("search"))

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def cmd_search(
    message: Message,
    bot: Bot,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool = False,
    force_sub: ForceSubscribeService | None = None,
) -> None:
    is_group = _is_group_chat(message.chat)
    if not is_admin:
        rt_flags = await repos.get_setting("runtime_flags", {}) or {}
        if not is_group and is_group_only_mode(rt_flags):
            await send_group_only_notice(message, settings=settings, bot=bot)
            return
        if is_group and is_private_only_mode(rt_flags):
            await send_private_only_notice(message, bot=bot)
            return
    if message.from_user and not await _enforce_force_sub_guard(
        message,
        bot=bot,
        force_sub=force_sub,
        user_id=message.from_user.id,
        is_admin=is_admin,
        t=t,
        source="cmd_search",
    ):
        return
    bot_uname = await _get_bot_username(bot) if is_group else ""
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        allowed, tier_info = await premium.check_search_allowed(
            message.from_user.id,
            is_admin=is_admin,
            handler="cmd_search_prompt",
        )
        if not allowed:
            is_prem_active = is_tier_premium_active(tier_info)
            reply_text = (
                tr(t, "quota_error_text")
                if tier_info.get("error")
                else format_quota_exceeded_text(tier_info["daily_limit"], is_premium_active=is_prem_active, t=t)
            )
            reply_kb = (
                None
                if tier_info.get("error")
                else quota_exceeded_keyboard(is_group=is_group, is_premium_active=is_prem_active, t=t)
            )
            try:
                await message.answer(reply_text, reply_markup=reply_kb, link_preview_options=_NO_PREVIEW)
            except (TelegramForbiddenError, TelegramBadRequest):
                pass
            return
        try:
            sent_prompt = await message.answer(t("search_prompt"), link_preview_options=_NO_PREVIEW)
            schedule_object_delete(sent_prompt, delay_seconds=TEMP_ALERT_AUTO_DELETE_SECONDS, bot=bot)
        except (TelegramForbiddenError, TelegramBadRequest):
            pass
        return
    raw_query = _strip_bot_mention(parts[1], bot_uname)
    if raw_query:
        await react_with_like(bot, message.chat.id, getattr(message, "message_id", 0))
    text, kb, poster = await execute_search_screen(
        user_id=message.from_user.id,
        raw_query=raw_query,
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        tmdb=tmdb,
        t=t,
        is_admin=is_admin,
        handler_name="cmd_search",
        is_group=is_group,
        bot=bot,
    )
    await _send_search_output(
        message,
        text=text,
        reply_markup=kb,
        poster=poster,
        repos=repos,
        cache=cache,
        settings=settings,
        is_group=is_group,
    )


@router.callback_query(F.data.startswith("sq:"))
async def cb_search_paginate(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool = False,
) -> None:
    parts = parse_callback_data(callback.data, "sq")
    if not parts or len(parts) < 3:
        await callback.answer()
        return
    q_token, quality_filter, page_str = parts[0], parts[1], parts[2]
    _reset_search_idle_timer(callback, delay_seconds=SEARCH_IDLE_RESET_SECONDS)
    stored = await cache.get_json(f"qtok:{q_token}")
    if not isinstance(stored, dict) or not stored.get("query"):
        await callback.answer(tr(t, "search_session_expired", "Search session expired. Please search again."), show_alert=False)
        return
    if not await _enforce_vip_button_lock(callback, stored=stored, is_admin=is_admin):
        return
    try:
        page = int(page_str)
    except ValueError:
        page = 1

    is_group = _is_group_chat(getattr(callback.message, "chat", None))
    allowed, tier_info = await premium.check_search_allowed(
        callback.from_user.id,
        is_admin=is_admin,
        handler="cb_search_paginate",
    )
    if not allowed:
        if tier_info.get("error"):
            await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=False)
            await _send_search_output(
                callback,
                text=tr(t, "quota_error_text"),
                reply_markup=None,
                poster=None,
                cache=cache,
                session_token=q_token,
                is_group=is_group,
            )
            return
        await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=False)
        is_prem_active = is_tier_premium_active(tier_info)
        await _send_search_output(
            callback,
            text=format_quota_exceeded_text(tier_info["daily_limit"], is_premium_active=is_prem_active, t=t),
            reply_markup=quota_exceeded_keyboard(is_group=is_group, is_premium_active=is_prem_active, t=t),
            poster=None,
            cache=cache,
            session_token=q_token,
            is_group=is_group,
        )
        return
    stored_lang = stored.get("lang")
    lang_ov = str(stored_lang) if stored_lang else None
    stored_year = stored.get("year")
    year_ov = int(stored_year) if stored_year is not None else None
    text, kb, poster = await execute_search_screen(
        user_id=callback.from_user.id,
        raw_query=str(stored["query"]),
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        tmdb=tmdb,
        t=t,
        is_admin=is_admin,
        quality_override=quality_filter,
        language_override=lang_ov,
        year_override=year_ov,
        page=page,
        count_quota=False,
        is_group=is_group,
        session_token=q_token,
    )
    await _send_search_output(
        callback,
        text=text,
        reply_markup=kb,
        poster=poster,
        cache=cache,
        session_token=q_token,
        is_group=is_group,
    )
    await callback.answer()


async def _enforce_vip_button_lock(
    callback: CallbackQuery,
    *,
    stored: dict[str, Any] | None,
    is_admin: bool = False,
) -> bool:
    """Return False and show an alert if a non-owner non-admin taps a VIP user's result button."""
    if not isinstance(stored, dict) or not stored.get("vip_only"):
        return True
    if is_admin:
        return True
    owner_id = int(stored.get("vip_owner_id") or 0)
    tapper_id = int(getattr(callback.from_user, "id", 0) or 0)
    if owner_id > 0 and tapper_id == owner_id:
        return True
    from utils.vip import VIP_LOCK_ALERT

    await callback.answer(VIP_LOCK_ALERT, show_alert=False)
    return False


async def _load_filter_session(
    callback: CallbackQuery,
    cache: CacheService,
    q_token: str,
    t: Translator,
    *,
    is_admin: bool = False,
) -> dict[str, Any] | None:
    stored = await cache.get_json(f"qtok:{q_token}")
    if not isinstance(stored, dict) or not stored.get("query"):
        await callback.answer(tr(t, "search_session_expired", "Search session expired. Please search again."), show_alert=False)
        return None
    if not await _enforce_vip_button_lock(callback, stored=stored, is_admin=is_admin):
        return None
    return stored


@router.callback_query(F.data.startswith("sfl:"))
async def cb_search_lang_menu(
    callback: CallbackQuery,
    cache: CacheService,
    t: Translator,
) -> None:
    parts = parse_callback_data(callback.data, "sfl")
    if not parts:
        await callback.answer()
        return
    q_token = parts[0]
    _reset_search_idle_timer(callback, delay_seconds=SEARCH_IDLE_RESET_SECONDS)
    stored = await _load_filter_session(callback, cache, q_token, t)
    if not stored:
        return
    is_group = _is_group_chat(getattr(callback.message, "chat", None))
    active_lang = str(stored.get("lang") or "")
    quality_filter = str(stored.get("quality") or "all")
    kb = language_filter_keyboard(
        q_token,
        active_lang=active_lang,
        quality_filter=quality_filter,
        is_group=is_group,
        t=t,
    )
    title = escape_html(clean_display_name(str(stored["query"])))
    await _send_search_output(
        callback,
        text=f"🌐 <b>Select Language</b>\nSearch: <code>{title}</code>",
        reply_markup=kb,
        poster=None,
        cache=cache,
        session_token=q_token,
        is_group=is_group,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sfs:"))
async def cb_search_lang_apply(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool = False,
) -> None:
    parts = parse_callback_data(callback.data, "sfs")
    if not parts or len(parts) < 2:
        await callback.answer()
        return
    q_token, lang_code = parts[0], parts[1].strip().lower()
    _reset_search_idle_timer(callback, delay_seconds=SEARCH_IDLE_RESET_SECONDS)
    stored = await _load_filter_session(callback, cache, q_token, t)
    if not stored:
        return
    lang_val = SEARCH_LANG_CODE_TO_VALUE.get(lang_code, "all")
    quality_filter = str(stored.get("quality") or "all")
    stored_year = stored.get("year")
    year_ov = int(stored_year) if stored_year is not None else None
    is_group = _is_group_chat(getattr(callback.message, "chat", None))
    text, kb, poster = await execute_search_screen(
        user_id=callback.from_user.id,
        raw_query=str(stored["query"]),
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        tmdb=tmdb,
        t=t,
        is_admin=is_admin,
        quality_override=quality_filter,
        language_override=lang_val,
        year_override=year_ov,
        active_filter_kind="lang" if lang_val != "all" else "",
        page=1,
        count_quota=False,
        is_group=is_group,
        session_token=q_token,
    )
    await _send_search_output(
        callback,
        text=text,
        reply_markup=kb,
        poster=poster,
        cache=cache,
        session_token=q_token,
        is_group=is_group,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sfy:"))
async def cb_search_year_decades(
    callback: CallbackQuery,
    cache: CacheService,
    t: Translator,
) -> None:
    parts = parse_callback_data(callback.data, "sfy")
    if not parts:
        await callback.answer()
        return
    q_token = parts[0]
    _reset_search_idle_timer(callback, delay_seconds=SEARCH_IDLE_RESET_SECONDS)
    stored = await _load_filter_session(callback, cache, q_token, t)
    if not stored:
        return
    is_group = _is_group_chat(getattr(callback.message, "chat", None))
    raw_yr = stored.get("year")
    active_year = int(raw_yr) if raw_yr and int(raw_yr) > 0 else None
    quality_filter = str(stored.get("quality") or "all")
    kb = year_decade_keyboard(
        q_token,
        active_year=active_year,
        quality_filter=quality_filter,
        is_group=is_group,
        t=t,
    )
    title = escape_html(clean_display_name(str(stored["query"])))
    await _send_search_output(
        callback,
        text=f"📅 <b>Select Decade</b>\nSearch: <code>{title}</code>",
        reply_markup=kb,
        poster=None,
        cache=cache,
        session_token=q_token,
        is_group=is_group,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sfd:"))
async def cb_search_year_picker(
    callback: CallbackQuery,
    cache: CacheService,
    t: Translator,
) -> None:
    parts = parse_callback_data(callback.data, "sfd")
    if not parts or len(parts) < 2:
        await callback.answer()
        return
    q_token, dec_str = parts[0], parts[1]
    _reset_search_idle_timer(callback, delay_seconds=SEARCH_IDLE_RESET_SECONDS)
    stored = await _load_filter_session(callback, cache, q_token, t)
    if not stored:
        return
    try:
        decade_start = int(dec_str)
    except ValueError:
        await callback.answer()
        return
    is_group = _is_group_chat(getattr(callback.message, "chat", None))
    raw_yr = stored.get("year")
    active_year = int(raw_yr) if raw_yr and int(raw_yr) > 0 else None
    kb = year_picker_keyboard(
        q_token,
        decade_start=decade_start,
        active_year=active_year,
        is_group=is_group,
        t=t,
    )
    title = escape_html(clean_display_name(str(stored["query"])))
    await _send_search_output(
        callback,
        text=f"📅 <b>Select Year ({decade_start}s)</b>\nSearch: <code>{title}</code>",
        reply_markup=kb,
        poster=None,
        cache=cache,
        session_token=q_token,
        is_group=is_group,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sfyr:"))
async def cb_search_year_apply(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool = False,
) -> None:
    parts = parse_callback_data(callback.data, "sfyr")
    if not parts or len(parts) < 2:
        await callback.answer()
        return
    q_token, yr_str = parts[0], parts[1]
    _reset_search_idle_timer(callback, delay_seconds=SEARCH_IDLE_RESET_SECONDS)
    stored = await _load_filter_session(callback, cache, q_token, t)
    if not stored:
        return
    try:
        year_val = int(yr_str)
    except ValueError:
        year_val = 0
    quality_filter = str(stored.get("quality") or "all")
    stored_lang = stored.get("lang")
    lang_ov = str(stored_lang) if stored_lang else None
    is_group = _is_group_chat(getattr(callback.message, "chat", None))
    text, kb, poster = await execute_search_screen(
        user_id=callback.from_user.id,
        raw_query=str(stored["query"]),
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        tmdb=tmdb,
        t=t,
        is_admin=is_admin,
        quality_override=quality_filter,
        language_override=lang_ov,
        year_override=year_val,
        active_filter_kind="year" if year_val > 0 else "",
        page=1,
        count_quota=False,
        is_group=is_group,
        session_token=q_token,
    )
    await _send_search_output(
        callback,
        text=text,
        reply_markup=kb,
        poster=poster,
        cache=cache,
        session_token=q_token,
        is_group=is_group,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("sfclr:"))
async def cb_search_filters_clear(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool = False,
) -> None:
    parts = parse_callback_data(callback.data, "sfclr")
    if not parts:
        await callback.answer()
        return
    q_token = parts[0]
    _reset_search_idle_timer(callback, delay_seconds=SEARCH_IDLE_RESET_SECONDS)
    stored = await _load_filter_session(callback, cache, q_token, t)
    if not stored:
        return
    quality_filter = str(stored.get("quality") or "all")
    is_group = _is_group_chat(getattr(callback.message, "chat", None))
    text, kb, poster = await execute_search_screen(
        user_id=callback.from_user.id,
        raw_query=str(stored["query"]),
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        tmdb=tmdb,
        t=t,
        is_admin=is_admin,
        quality_override=quality_filter,
        language_override="all",
        year_override=0,
        page=1,
        count_quota=False,
        is_group=is_group,
        session_token=q_token,
    )
    await _send_search_output(
        callback,
        text=text,
        reply_markup=kb,
        poster=poster,
        cache=cache,
        session_token=q_token,
        is_group=is_group,
    )
    await callback.answer("Filters cleared!")


@router.callback_query(F.data.startswith("sugg:"))
async def cb_search_suggestion(
    callback: CallbackQuery,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool = False,
) -> None:
    parts = parse_callback_data(callback.data, "sugg")
    if not parts:
        await callback.answer()
        return
    _reset_search_idle_timer(callback, delay_seconds=SEARCH_IDLE_RESET_SECONDS)
    stored = await cache.get_json(f"sugg:{parts[0]}")
    if not isinstance(stored, dict) or not stored.get("query"):
        await callback.answer(tr(t, "suggestion_expired", "Suggestion expired."), show_alert=False)
        return
    is_group = _is_group_chat(getattr(callback.message, "chat", None))
    allowed, tier_info = await premium.check_search_allowed(
        callback.from_user.id,
        is_admin=is_admin,
        handler="cb_search_suggestion",
    )
    if not allowed:
        if tier_info.get("error"):
            await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=False)
            await _send_search_output(
                callback,
                text=tr(t, "quota_error_text"),
                reply_markup=None,
                poster=None,
                cache=cache,
                session_token=parts[0],
                is_group=is_group,
            )
            return
        await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=False)
        await _send_search_output(
            callback,
            text=format_quota_exceeded_text(tier_info["daily_limit"], t=t),
            reply_markup=quota_exceeded_keyboard(is_group=is_group, t=t),
            poster=None,
            cache=cache,
            session_token=parts[0],
            is_group=is_group,
        )
        return
    text, kb, poster = await execute_search_screen(
        user_id=callback.from_user.id,
        raw_query=str(stored["query"]),
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        tmdb=tmdb,
        t=t,
        is_admin=is_admin,
        count_quota=False,
        is_group=is_group,
        session_token=parts[0],
    )
    await _send_search_output(
        callback,
        text=text,
        reply_markup=kb,
        poster=poster,
        cache=cache,
        session_token=parts[0],
        is_group=is_group,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("reqadm:"))
async def cb_request_admin(
    callback: CallbackQuery,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    cache: CacheService,
    log_channel: LogChannelService,
    t: Translator,
) -> None:
    """Handle 📩 Request Admin click from a 0-result search screen."""
    parts = parse_callback_data(callback.data, "reqadm")
    if not parts:
        await callback.answer()
        return
    stored = await cache.get_json(f"qtok:{parts[0]}")
    if not isinstance(stored, dict) or not stored.get("query"):
        await callback.answer(
            tr(t, "req_session_expired", "Request session expired. Please search the movie name again."),
            show_alert=False,
        )
        return

    query = str(stored["query"]).strip()
    user = callback.from_user
    clean_name = clean_display_name(query)
    google_url = build_google_search_url(clean_name)
    is_group = _is_group_chat(callback.message.chat) if callback.message and getattr(callback.message, "chat", None) else False
    src_chat_id = int(callback.message.chat.id) if callback.message and getattr(callback.message, "chat", None) else int(user.id)
    full_name = " ".join(p for p in (getattr(user, "first_name", ""), getattr(user, "last_name", "")) if p).strip() or "User"
    username = str(getattr(user, "username", "") or "")

    try:
        res = await submit_movie_request(
            bot=bot,
            settings=settings,
            repos=repos,
            log_channel=log_channel,
            user_id=user.id,
            full_name=full_name,
            username=username,
            query=clean_name,
            chat_id=src_chat_id,
        )
    except Exception as exc:
        logger.exception("Failed to submit admin movie request for user=%s query=%r: %s", user.id, query, exc)
        await callback.answer(tr(t, "req_error_toast", "Please try again shortly."), show_alert=False)
        await render_screen(
            callback,
            text=f"{tr(t, 'req_error_text', title=escape_html(clean_name))}\n<code>{escape_html(clean_name)}</code>",
            reply_markup=request_confirmed_google_keyboard(google_url, is_group=is_group, t=t),
            photo=None,
            preserve_media=True,
        )
        return

    if res.get("status") == "duplicate":
        confirm_text = tr(t, "req_duplicate_text", title=escape_html(clean_name))
        await callback.answer(tr(t, "req_duplicate_toast", "Already requested recently."))
    else:
        confirm_text = tr(t, "req_submitted_text", title=escape_html(clean_name))
        await callback.answer(tr(t, "req_submitted_toast", "Request sent!"))

    final_text = f"{confirm_text}\n<code>{escape_html(clean_name)}</code>"
    await render_screen(
        callback,
        text=final_text,
        reply_markup=request_confirmed_google_keyboard(google_url, is_group=is_group, t=t),
        photo=None,
        preserve_media=True,
    )


async def handle_file_delivery_callback(
    callback: CallbackQuery,
    *,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    doc: dict[str, Any],
    t: Translator,
    q_token: str = "",
    is_admin: bool = False,
    force_sub: ForceSubscribeService | None = None,
) -> None:
    """Shared strictly-PM file delivery enforcing Force-Sub, atomic quota, and deep-link fallback."""
    uid = int(callback.from_user.id)
    is_group = _is_group_chat(getattr(callback.message, "chat", None))

    if q_token:
        stored_q = await cache.get_json(f"qtok:{q_token}")
        if not await _enforce_vip_button_lock(callback, stored=stored_q, is_admin=is_admin):
            return

    if not await _enforce_force_sub_guard(
        callback,
        bot=bot,
        force_sub=force_sub,
        user_id=uid,
        is_admin=is_admin,
        t=t,
        source="handle_file_delivery_callback",
    ):
        return

    already_counted = False
    qcnt_key = f"qcnt:{q_token}:{uid}" if q_token else ""
    if qcnt_key:
        async with _QCNT_LOCK:
            if await cache.get_json(qcnt_key):
                await cache.delete(qcnt_key)
                already_counted = True

    charged_now = False
    if not already_counted:
        allowed, tier_info = await premium.consume_request(
            uid,
            is_admin=is_admin,
            handler="cb_file_delivery",
        )
        if not allowed:
            if tier_info.get("error"):
                await callback.answer(tr(t, "try_again_shortly_toast", "Please try again shortly."), show_alert=False)
                if callback.message:
                    try:
                        await callback.message.answer(tr(t, "quota_error_text"), link_preview_options=_NO_PREVIEW)
                    except (TelegramForbiddenError, TelegramBadRequest):
                        pass
                return
            await callback.answer(tr(t, "quota_expired_toast", "Free quota expired."), show_alert=False)
            if callback.message:
                try:
                    is_prem_active = is_tier_premium_active(tier_info)
                    exceeded_text = format_quota_exceeded_text(
                        tier_info["daily_limit"],
                        is_premium_active=is_prem_active,
                        t=t,
                    )
                    if is_prem_active and not is_group:
                        offer = await get_or_roll_lucky_offer(repos, settings, uid)
                        if offer:
                            exceeded_text = f"{exceeded_text}\n\n{format_lucky_offer_card(offer)}"
                    await callback.message.answer(
                        exceeded_text,
                        reply_markup=quota_exceeded_keyboard(is_group=is_group, is_premium_active=is_prem_active, t=t),
                        link_preview_options=_NO_PREVIEW,
                    )
                except (TelegramForbiddenError, TelegramBadRequest):
                    pass
            return
        charged_now = True
        tier_info_after = tier_info
    else:
        tier_info_after = None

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
    if res["ok"]:
        if charged_now and tier_info_after is not None:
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
        if is_group:
            if callback.message:
                await _schedule_group_click_cleanup(
                    bot,
                    repos,
                    cache,
                    chat_id=int(getattr(callback.message.chat, "id", 0) or 0),
                    q_token=q_token,
                    clicked_msg_id=int(getattr(callback.message, "message_id", 0) or 0),
                )
            done_token = secrets.token_hex(6)
            await cache.set_json(
                f"done:{done_token}",
                {
                    "ok": True,
                    "uid": uid,
                    "file_msg_id": int(res.get("message_id") or 0),
                    "warning_msg_id": int(res.get("warning_msg_id") or 0),
                    "warning_scheduled": bool(res.get("warning_scheduled")),
                    "auto_delete_minutes": int(res.get("auto_delete_minutes") or 0),
                },
                ttl=600,
            )
            bot_username = (await _get_bot_username(bot)).lstrip("@")
            if bot_username:
                redirect_url = f"https://t.me/{bot_username}?start=done_{done_token}"
                try:
                    await callback.answer(url=redirect_url)
                    return
                except (TelegramBadRequest, TelegramAPIError) as exc:
                    logger.warning("Group done_ redirect rejected by Telegram (%s).", type(exc).__name__)
                    await callback.answer(tr(t, "file_sent_pm_toast", "📩 File sent to your Private Chat!"), show_alert=False)
                    if callback.message:
                        try:
                            await callback.message.answer(
                                tr(t, "file_sent_pm_group", "📩 File sent to your Private Chat! Tap below to open the bot."),
                                reply_markup=pm_start_deeplink_keyboard(redirect_url, include_close=True, t=t),
                                link_preview_options=_NO_PREVIEW,
                            )
                        except (TelegramForbiddenError, TelegramBadRequest):
                            pass
                    return
        await callback.answer(tr(t, "file_sent_pm_toast", "📩 File sent to your Private Chat!"), show_alert=False)
        return

    if res["reason"] == "forbidden":
        if charged_now:
            await premium.refund_request(uid, is_admin=is_admin)
        if is_group and callback.message:
            await _schedule_group_click_cleanup(
                bot,
                repos,
                cache,
                chat_id=int(getattr(callback.message.chat, "id", 0) or 0),
                q_token=q_token,
                clicked_msg_id=int(getattr(callback.message, "message_id", 0) or 0),
            )
        fp = str(doc.get("fingerprint", ""))
        dl_token = hashlib.sha1(f"{fp}:{uid}:{secrets.token_hex(4)}".encode("utf-8")).hexdigest()[:12]
        await cache.set_json(f"dlfile:{dl_token}", {"fingerprint": fp}, ttl=900)
        if already_counted and qcnt_key:
            await cache.set_json(f"dlpaid:{dl_token}:{uid}", {"ok": True}, ttl=900)
        bot_username = (await _get_bot_username(bot)).lstrip("@")
        if bot_username:
            url = f"https://t.me/{bot_username}?start=file_{dl_token}"
            if is_group:
                try:
                    await callback.answer(url=url)
                    return
                except (TelegramBadRequest, TelegramAPIError) as exc:
                    logger.warning("Group file_ redirect rejected by Telegram (%s).", type(exc).__name__)
                    await callback.answer(tr(t, "file_start_pm_toast", "Please start the bot in Private Chat first."), show_alert=False)
                    if callback.message:
                        try:
                            await callback.message.answer(
                                tr(t, "file_start_pm_prompt", "Tap below and press <b>Start</b> to receive this file in Private Chat."),
                                reply_markup=pm_start_deeplink_keyboard(url, include_close=True, t=t),
                                link_preview_options=_NO_PREVIEW,
                            )
                        except (TelegramForbiddenError, TelegramBadRequest):
                            pass
                    return
            await callback.answer(tr(t, "file_start_pm_toast", "Please start the bot in Private Chat first."), show_alert=False)
            if callback.message:
                try:
                    await callback.message.answer(
                        tr(t, "file_start_pm_prompt", "Tap below and press <b>Start</b> to receive this file in Private Chat."),
                        reply_markup=pm_start_deeplink_keyboard(url, include_close=False, t=t),
                        link_preview_options=_NO_PREVIEW,
                    )
                except (TelegramForbiddenError, TelegramBadRequest):
                    pass
            return
        await callback.answer(tr(t, "file_open_pm_toast", "Please open the bot in Private Chat and press Start."), show_alert=False)
        return

    await callback.answer(t("file_not_found"), show_alert=False)


@router.callback_query(F.data.startswith("file:"))
async def cb_send_file(
    callback: CallbackQuery,
    bot: Bot,
    settings: Settings,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    t: Translator,
    is_admin: bool = False,
    force_sub: ForceSubscribeService | None = None,
) -> None:
    parts = parse_callback_data(callback.data, "file")
    if not parts:
        await callback.answer()
        return
    _reset_search_idle_timer(callback, bot=bot, delay_seconds=SEARCH_IDLE_RESET_SECONDS)
    if not await _enforce_force_sub_guard(
        callback,
        bot=bot,
        force_sub=force_sub,
        user_id=int(callback.from_user.id),
        is_admin=is_admin,
        t=t,
        source="cb_send_file",
    ):
        return
    fp_prefix = parts[0]
    q_token = parts[1] if len(parts) >= 2 else ""
    if q_token:
        stored_q = await cache.get_json(f"qtok:{q_token}")
        if not await _enforce_vip_button_lock(callback, stored=stored_q, is_admin=is_admin):
            return

    doc = await repos.get_file_by_fingerprint(fp_prefix)
    if not doc:
        doc = await repos.db["files"].find_one({"fingerprint": {"$regex": f"^{re.escape(fp_prefix)}"}})
    if not doc:
        await callback.answer(t("file_not_found"), show_alert=False)
        return

    await handle_file_delivery_callback(
        callback,
        bot=bot,
        settings=settings,
        repos=repos,
        cache=cache,
        premium=premium,
        doc=doc,
        t=t,
        q_token=q_token,
        is_admin=is_admin,
        force_sub=force_sub,
    )


@router.message(F.text & ~F.text.startswith("/"))
async def handle_plain_text_search(
    message: Message,
    bot: Bot,
    repos: DatabaseRepositories,
    cache: CacheService,
    premium: PremiumService,
    settings: Settings,
    tmdb: TMDBClient,
    t: Translator,
    is_admin: bool = False,
    ai_support: GeminiSupportService | None = None,
    force_sub: ForceSubscribeService | None = None,
) -> None:
    """Handle movie searches across Private, Group, and Supergroup chats (never channels)."""
    if getattr(message.chat, "type", "") not in ("private", "group", "supergroup"):
        return
    user = getattr(message, "from_user", None)
    if user is None or getattr(user, "is_bot", False):
        return

    if not await _enforce_force_sub_guard(
        message,
        bot=bot,
        force_sub=force_sub,
        user_id=int(user.id),
        is_admin=is_admin,
        t=t,
        source="handle_plain_text_search",
    ):
        return

    raw_text = message.text or ""
    is_group = _is_group_chat(message.chat)
    bot_uname = await _get_bot_username(bot) if is_group else ""
    is_mentioned = bool(is_group and bot_uname and re.search(rf"@{re.escape(bot_uname)}\b", raw_text, re.IGNORECASE))
    reply_msg = getattr(message, "reply_to_message", None)
    reply_from = getattr(reply_msg, "from_user", None) if reply_msg else None
    is_reply_to_bot = bool(
        reply_from is not None
        and getattr(reply_from, "is_bot", False)
        and (
            not bot_uname
            or str(getattr(reply_from, "username", "") or "").lower() == bot_uname.lower()
        )
    )
    query = _strip_bot_mention(raw_text, bot_uname)
    if not query or query.startswith("/"):
        return

    # Group -> Private Chat redirect for premium, payment, subscription, wallet, redeem & credits
    if is_group:
        redirect_topic = detect_private_redirect_topic(query)
        if redirect_topic:
            await send_group_private_redirect(
                message,
                topic=redirect_topic,
                bot=bot,
                t=t,
            )
            return

    # Always route any message containing an emoji directly to AI (skip movie search)
    if contains_emoji(query) and ai_support is not None and ai_support.is_configured:
        flags = await repos.get_setting("runtime_flags", {}) or {}
        if bool(flags.get("ai_assistant_enabled", True)):
            tier_info = await premium.get_user_tier_info(user.id, is_admin=is_admin)
            is_prem = bool(tier_info.get("is_premium") or is_admin)
            ai_res = await ai_support.ask(user.id, query, is_premium=is_prem)
            reply_txt = str(ai_res.get("text") or "").strip()
            if reply_txt:
                await message.answer(reply_txt, link_preview_options=_NO_PREVIEW)
                return

    if len(query) < 2:
        return

    # Enforce Group Only / Private Only movie search modes for non-admins
    if not is_admin:
        rt_flags = await repos.get_setting("runtime_flags", {}) or {}
        if not is_group and is_group_only_mode(rt_flags):
            if ai_support is not None and ai_support.is_configured and bool(rt_flags.get("ai_assistant_enabled", True)):
                if is_bot_help_query(query, is_group=False):
                    tier_info = await premium.get_user_tier_info(user.id, is_admin=is_admin)
                    is_prem = bool(tier_info.get("is_premium") or is_admin)
                    ai_res = await ai_support.ask(user.id, query, is_premium=is_prem)
                    reply_txt = str(ai_res.get("text") or "").strip()
                    if reply_txt:
                        await message.answer(reply_txt, link_preview_options=_NO_PREVIEW)
                        return
            await send_group_only_notice(message, settings=settings, bot=bot)
            return
        if is_group and is_private_only_mode(rt_flags):
            await send_private_only_notice(message, bot=bot)
            return

    # Direct pre-DB AI trigger only for explicit group @mentions or replies to the bot
    if (
        is_group
        and (is_mentioned or is_reply_to_bot)
        and ai_support is not None
        and ai_support.is_configured
    ):
        flags = await repos.get_setting("runtime_flags", {}) or {}
        if bool(flags.get("ai_assistant_enabled", True)) and is_bot_help_query(
            query,
            is_group=True,
            is_reply_to_bot=is_reply_to_bot,
            is_mentioned=is_mentioned,
        ):
            tier_info = await premium.get_user_tier_info(user.id, is_admin=is_admin)
            is_prem = bool(tier_info.get("is_premium") or is_admin)
            ai_res = await ai_support.ask(user.id, query, is_premium=is_prem)
            reply_txt = str(ai_res.get("text") or "").strip()
            if reply_txt:
                await message.answer(reply_txt, link_preview_options=_NO_PREVIEW)
                return

    from utils.vip import is_user_vip, schedule_vip_group_reaction

    if is_group and await is_user_vip(repos, user.id):
        schedule_vip_group_reaction(bot, message.chat.id, getattr(message, "message_id", 0))
    else:
        await react_with_like(bot, message.chat.id, getattr(message, "message_id", 0))

    text, kb, poster = await execute_search_screen(
        user_id=user.id,
        raw_query=query,
        repos=repos,
        cache=cache,
        premium=premium,
        settings=settings,
        tmdb=tmdb,
        t=t,
        is_admin=is_admin,
        handler_name="group_text_search" if is_group else "pm_text_search",
        is_group=is_group,
        bot=bot,
        ai_support=ai_support,
    )
    await _send_search_output(
        message,
        text=text,
        reply_markup=kb,
        poster=poster,
        repos=repos,
        cache=cache,
        settings=settings,
        is_group=is_group,
    )


@router.message(F.text & F.text.startswith("/"))
async def handle_unknown_pm_command(
    message: Message,
    bot: Bot,
    t: Translator,
) -> None:
    """Auto-clean invalid/unknown slash commands in private chat without disturbing groups."""
    if getattr(message.chat, "type", "") != "private":
        return
    user = getattr(message, "from_user", None)
    if user is None or getattr(user, "is_bot", False):
        return
    alert_text = tr(
        t,
        "unknown_command_alert",
        "⚠️ Invalid command. Please use /start, /help, or type a title to search.",
    )
    try:
        sent_alert = await message.answer(alert_text, link_preview_options=_NO_PREVIEW)
    except (TelegramForbiddenError, TelegramBadRequest):
        return
    schedule_object_delete(sent_alert, delay_seconds=TEMP_ALERT_AUTO_DELETE_SECONDS, bot=bot)
    schedule_object_delete(message, delay_seconds=TEMP_ALERT_AUTO_DELETE_SECONDS, bot=bot)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
