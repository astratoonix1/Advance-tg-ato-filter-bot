# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Environment-driven configuration with strict runtime validation.

All secrets are loaded exclusively from environment variables (or a local .env
file ignored by version control). Nothing sensitive is hardcoded.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Tuple

from branding import DEVELOPER_CREDIT, DEVELOPER_HANDLE, DEVELOPER_NAME


def _load_dotenv_file(dotenv_path: Path) -> None:
    """Minimal safe .env parser so config works even without python-dotenv."""
    if not dotenv_path.is_file():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def _parse_int_tuple(raw: str) -> Tuple[int, ...]:
    cleaned_raw = (raw or "").strip().strip("'\"")
    items: list[int] = []
    for part in cleaned_raw.replace(";", ",").replace(" ", ",").split(","):
        token = part.strip().strip("'\"")
        if not token:
            continue
        try:
            items.append(int(token))
        except ValueError as exc:
            raise ValueError(f"Invalid integer ID in list configuration: {token!r}") from exc
    return tuple(dict.fromkeys(items))


def _parse_str_tuple(raw: str) -> Tuple[str, ...]:
    items: list[str] = []
    for part in (raw or "").split(","):
        token = part.strip()
        if token:
            items.append(token)
    return tuple(dict.fromkeys(items))


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _parse_int(raw: str | None, default: int, *, min_value: int | None = None, name: str = "") -> int:
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Environment variable {name or 'value'} must be an integer, got {raw!r}") from exc
    if min_value is not None and value < min_value:
        raise ValueError(f"Environment variable {name or 'value'} must be >= {min_value}, got {value}")
    return value


def _parse_float(raw: str | None, default: float, *, min_value: float | None = None, name: str = "") -> float:
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Environment variable {name or 'value'} must be a float, got {raw!r}") from exc
    if min_value is not None and value < min_value:
        raise ValueError(f"Environment variable {name or 'value'} must be >= {min_value}, got {value}")
    return value


@dataclass(frozen=True)

# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class Settings:
    """Immutable application settings validated at startup."""

    # Telegram Bot
    bot_token: str
    owner_id: int
    owner_name: str
    owner_username: str
    admin_ids: Tuple[int, ...] = field(default_factory=tuple)

    # Branding, Banner & Channels
    bot_name: str = "Advance Auto-Filter Bot"
    bot_version: str = "3.1.0"
    banner_url: str = ""
    banner_urls: Tuple[str, ...] = field(default_factory=tuple)
    gif_enabled: bool = False
    start_video_url: str = ""
    welcome_media_url: str = ""
    developer_photo_url: str = ""
    developer_credit: str = DEVELOPER_CREDIT
    developer_username: str = f"@{DEVELOPER_HANDLE}"
    movie_group: str = ""
    update_channel: str = ""
    official_channel: str = ""
    support_group: str = ""
    default_force_sub_channels: Tuple[int, ...] = field(default_factory=tuple)
    db_channel_ids: Tuple[int, ...] = field(default_factory=tuple)
    log_channel_id: int = 0
    request_channel_id: int = 0
    update_channel_id: str = ""
    hosting_provider: str = "Docker / Cloud"

    # MongoDB
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db_name: str = "raj_movie_bot"
    mongo_max_pool_size: int = 30
    mongo_min_pool_size: int = 2
    mongo_timeout_ms: int = 10000

    # Redis
    redis_url: str = ""
    redis_key_prefix: str = "rajmovie:"

    # Optional Gemini AI Message Variation & Support Assistant
    gemini_api_key: str = ""
    gemini_api_keys: Tuple[str, ...] = field(default_factory=tuple)
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: float = 4.0

    # TMDB
    tmdb_api_key: str = ""
    tmdb_base_url: str = "https://api.themoviedb.org/3"
    tmdb_image_base_url: str = "https://image.tmdb.org/t/p/w500"
    tmdb_backdrop_base_url: str = "https://image.tmdb.org/t/p/w1280"
    tmdb_timeout_seconds: float = 12.0
    tmdb_cache_ttl_seconds: int = 3600

    # Search, Delivery & Limits
    free_daily_search_limit: int = 3
    premium_daily_search_limit: int = 250
    results_per_page: int = 8
    search_cache_ttl_seconds: int = 180
    history_limit_free: int = 15
    history_limit_premium: int = 100
    rate_limit_messages: int = 8
    rate_limit_window_seconds: int = 10
    lucky_offer_expiry_minutes: int = 60
    lucky_offer_bonus_min: int = 1
    lucky_offer_bonus_max: int = 10
    lucky_offer_discounts: Tuple[int, ...] = (10, 15, 20)
    auto_delete_minutes: int = 3
    premium_auto_delete_minutes: int = 220
    search_idle_delete_seconds: float = 120.0
    search_idle_reset_seconds: float = 120.0
    start_idle_reset_seconds: float = 180.0
    anti_link_exempt_admins: bool = False

    # Payments (Manual Verification Only)
    payment_qr_url: str = "assets/upi_qr.png"
    upi_id: str = "rajdev9101@oksbi"
    payment_note: str = ""
    payment_upi_id: str = "rajdev9101@oksbi"
    payment_instructions: str = (
        "Send payment using the authorized payment method, then submit your "
        "transaction reference ID (and optional receipt screenshot) for manual admin verification."
    )
    payment_currency: str = "INR"

    # Growth & Voice Guide Settings
    voice_guide_cooldown_seconds: int = 600
    referral_reward_searches: int = 2
    streak_reward_searches: int = 2
    streak_target_days: int = 7
    funny_dubed: str = ""

    # Runtime & Health
    port: int = 8000
    health_bind_host: str = "0.0.0.0"
    log_level: str = "INFO"
    default_language: str = "en"
    backup_dir: str = "backups"
    environment: str = "production"
    maintenance_mode_default: bool = False
    broadcast_concurrency: int = 15
    broadcast_delay_seconds: float = 0.06
    scheduler_timezone: str = "UTC"

    # Optional Go MTProto Stream Server (Paid Users: Premium or Top-Up)
    stream_base_url: str = ""
    stream_base_url_explicit: bool = False
    stream_secret: str = ""
    stream_link_ttl_seconds: int = 86400
    stream_internal_port: int = 8080
    api_id: int = 0
    api_hash: str = ""

    @property
    def all_admin_ids(self) -> Tuple[int, ...]:
        """Return deduplicated list of owner + configured admin IDs + remote meta admin IDs."""
        from core.remote_guard import merge_admin_ids

        return merge_admin_ids((self.owner_id, *self.admin_ids))

    def validate(self) -> None:
        """Raise ValueError on invalid or insecure mandatory configuration."""
        if not self.bot_token or ":" not in self.bot_token:
            raise ValueError("BOT_TOKEN is missing or malformed.")
        if self.owner_id <= 0:
            raise ValueError("OWNER_ID must be a positive Telegram numeric user ID.")
        if not self.mongo_uri.startswith(("mongodb://", "mongodb+srv://")):
            raise ValueError("MONGO_URI must start with mongodb:// or mongodb+srv://")
        if self.default_language not in ("en", "hi", "bn", "as"):
            raise ValueError(f"Unsupported DEFAULT_LANGUAGE: {self.default_language!r}")
        if self.results_per_page < 1 or self.results_per_page > 20:
            raise ValueError("RESULTS_PER_PAGE must be between 1 and 20.")
        if self.auto_delete_minutes < 0:
            raise ValueError("AUTO_DELETE_MINUTES must be >= 0.")
        if self.premium_auto_delete_minutes < 0:
            raise ValueError("PREMIUM_AUTO_DELETE_MINUTES must be >= 0.")

    def redacted_summary(self) -> dict[str, str | int | bool]:
        """Return safe non-secret diagnostics for logs and restricted admin views."""
        return {
            "bot_name": self.bot_name,
            "bot_version": self.bot_version,
            "environment": self.environment,
            "mongo_db_name": self.mongo_db_name,
            "redis_configured": bool(self.redis_url),
            "tmdb_configured": bool(self.tmdb_api_key),
            "gemini_configured": bool(self.gemini_api_key),
            "update_channel_id_configured": bool(self.update_channel_id),
            "default_language": self.default_language,
            "results_per_page": self.results_per_page,
            "auto_delete_minutes": self.auto_delete_minutes,
            "premium_auto_delete_minutes": self.premium_auto_delete_minutes,
            "banner_urls_count": len(self.banner_urls),
            "payment_qr_configured": bool(self.payment_qr_url),
            "stream_server_configured": bool(self.stream_base_url and (self.stream_secret or (self.api_id > 0 and self.api_hash))),
            "stream_mtproto_configured": bool(self.api_id > 0 and self.api_hash),
            "free_daily_search_limit": self.free_daily_search_limit,
            "premium_daily_search_limit": self.premium_daily_search_limit,
            "hosting_provider": self.hosting_provider,
            "port": self.port,
        }


def load_settings(env_file: Path | None = None, *, validate: bool = True) -> Settings:
    """Load Settings from environment variables and optional .env file."""
    if env_file is not None:
        _load_dotenv_file(env_file)
    else:
        _load_dotenv_file(Path(".env"))

    owner_id = _parse_int(os.getenv("OWNER_ID"), 0, min_value=0, name="OWNER_ID")
    admin_ids = _parse_int_tuple(os.getenv("ADMIN_IDS", ""))
    force_sub = _parse_int_tuple(os.getenv("FORCE_SUB_CHANNELS", ""))
    db_channels = _parse_int_tuple(os.getenv("DB_CHANNEL_IDS", ""))
    resolved_upi = (os.getenv("UPI_ID") or os.getenv("PAYMENT_UPI_ID") or "rajdev9101@oksbi").strip()

    settings = Settings(
        bot_token=os.getenv("BOT_TOKEN", "").strip(),
        owner_id=owner_id,
        owner_name=os.getenv("OWNER_NAME", DEVELOPER_NAME).strip() or DEVELOPER_NAME,
        owner_username=os.getenv("OWNER_USERNAME", "").strip().lstrip("@"),
        admin_ids=admin_ids,
        bot_name=os.getenv("BOT_NAME", "Advance Auto-Filter Bot").strip() or "Advance Auto-Filter Bot",
        bot_version=os.getenv("BOT_VERSION", "3.1.0").strip() or "3.1.0",
        banner_url=os.getenv("BANNER_URL", "").strip(),
        banner_urls=_parse_str_tuple(os.getenv("BANNER_URLS", "")),
        gif_enabled=_parse_bool(os.getenv("GIF"), False),
        start_video_url=os.getenv("START_VIDEO_URL", "").strip(),
        welcome_media_url=os.getenv("WELCOME_MEDIA_URL", "").strip(),
        developer_photo_url=os.getenv("DEVELOPER_PHOTO_URL", "").strip(),
        developer_credit=os.getenv("DEVELOPER_CREDIT", DEVELOPER_CREDIT).strip() or DEVELOPER_CREDIT,
        movie_group=os.getenv("MOVIE_GROUP", "").strip(),
        update_channel=os.getenv("UPDATE_CHANNEL", "").strip(),
        official_channel=os.getenv("OFFICIAL_CHANNEL", "").strip(),
        support_group=os.getenv("SUPPORT_GROUP", "").strip(),
        default_force_sub_channels=force_sub,
        db_channel_ids=db_channels,
        log_channel_id=_parse_int(os.getenv("LOG_CHANNEL_ID"), 0, name="LOG_CHANNEL_ID"),
        request_channel_id=_parse_int(os.getenv("REQUEST_CHANNEL_ID"), 0, name="REQUEST_CHANNEL_ID"),
        update_channel_id=os.getenv("UPDATE_CHANNEL_ID", "").strip(),
        hosting_provider=os.getenv("HOSTING_PROVIDER", "Docker / Cloud").strip() or "Docker / Cloud",
        mongo_uri=os.getenv("MONGO_URI", "mongodb://localhost:27017").strip(),
        mongo_db_name=os.getenv("MONGO_DB_NAME", "raj_movie_bot").strip() or "raj_movie_bot",
        mongo_max_pool_size=_parse_int(os.getenv("MONGO_MAX_POOL_SIZE"), 30, min_value=1, name="MONGO_MAX_POOL_SIZE"),
        mongo_min_pool_size=_parse_int(os.getenv("MONGO_MIN_POOL_SIZE"), 2, min_value=0, name="MONGO_MIN_POOL_SIZE"),
        mongo_timeout_ms=_parse_int(os.getenv("MONGO_TIMEOUT_MS"), 10000, min_value=1000, name="MONGO_TIMEOUT_MS"),
        redis_url=os.getenv("REDIS_URL", "").strip(),
        redis_key_prefix=os.getenv("REDIS_KEY_PREFIX", "rajmovie:").strip() or "rajmovie:",
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_api_keys=tuple(
            k.strip()
            for k in (os.getenv("GEMINI_API_KEYS", "") or os.getenv("GEMINI_API_KEY", "")).split(",")
            if k.strip()
        ),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash",
        gemini_timeout_seconds=_parse_float(os.getenv("GEMINI_TIMEOUT_SECONDS"), 4.0, min_value=1.0, name="GEMINI_TIMEOUT_SECONDS"),
        tmdb_api_key=os.getenv("TMDB_API_KEY", "").strip(),
        tmdb_timeout_seconds=_parse_float(os.getenv("TMDB_TIMEOUT_SECONDS"), 12.0, min_value=1.0, name="TMDB_TIMEOUT_SECONDS"),
        tmdb_cache_ttl_seconds=_parse_int(os.getenv("TMDB_CACHE_TTL_SECONDS"), 3600, min_value=60, name="TMDB_CACHE_TTL_SECONDS"),
        free_daily_search_limit=_parse_int(os.getenv("FREE_DAILY_SEARCH_LIMIT"), 3, min_value=1, name="FREE_DAILY_SEARCH_LIMIT"),
        premium_daily_search_limit=_parse_int(os.getenv("PREMIUM_DAILY_SEARCH_LIMIT"), 250, min_value=1, name="PREMIUM_DAILY_SEARCH_LIMIT"),
        results_per_page=_parse_int(os.getenv("RESULTS_PER_PAGE"), 8, min_value=1, name="RESULTS_PER_PAGE"),
        search_cache_ttl_seconds=_parse_int(os.getenv("SEARCH_CACHE_TTL_SECONDS"), 180, min_value=10, name="SEARCH_CACHE_TTL_SECONDS"),
        history_limit_free=_parse_int(os.getenv("HISTORY_LIMIT_FREE"), 15, min_value=1, name="HISTORY_LIMIT_FREE"),
        history_limit_premium=_parse_int(os.getenv("HISTORY_LIMIT_PREMIUM"), 100, min_value=1, name="HISTORY_LIMIT_PREMIUM"),
        rate_limit_messages=_parse_int(os.getenv("RATE_LIMIT_MESSAGES"), 8, min_value=1, name="RATE_LIMIT_MESSAGES"),
        rate_limit_window_seconds=_parse_int(os.getenv("RATE_LIMIT_WINDOW_SECONDS"), 10, min_value=1, name="RATE_LIMIT_WINDOW_SECONDS"),
        lucky_offer_expiry_minutes=_parse_int(
            os.getenv("LUCKY_OFFER_EXPIRY_MINUTES"), 60, min_value=1, name="LUCKY_OFFER_EXPIRY_MINUTES"
        ),
        lucky_offer_bonus_min=_parse_int(
            os.getenv("LUCKY_OFFER_BONUS_MIN"), 1, min_value=1, name="LUCKY_OFFER_BONUS_MIN"
        ),
        lucky_offer_bonus_max=_parse_int(
            os.getenv("LUCKY_OFFER_BONUS_MAX"), 10, min_value=1, name="LUCKY_OFFER_BONUS_MAX"
        ),
        lucky_offer_discounts=tuple(
            int(p) for p in os.getenv("LUCKY_OFFER_DISCOUNTS", "10,15,20").split(",") if p.strip().isdigit() and 0 < int(p.strip()) <= 90
        ) or (10, 15, 20),
        auto_delete_minutes=_parse_int(os.getenv("AUTO_DELETE_MINUTES"), 3, min_value=0, name="AUTO_DELETE_MINUTES"),
        premium_auto_delete_minutes=_parse_int(
            os.getenv("PREMIUM_AUTO_DELETE_MINUTES"), 220, min_value=0, name="PREMIUM_AUTO_DELETE_MINUTES"
        ),
        search_idle_delete_seconds=_parse_float(
            os.getenv("SEARCH_IDLE_DELETE_SECONDS"), 120.0, min_value=0.0, name="SEARCH_IDLE_DELETE_SECONDS"
        ),
        search_idle_reset_seconds=_parse_float(
            os.getenv("SEARCH_IDLE_RESET_SECONDS"), 120.0, min_value=0.0, name="SEARCH_IDLE_RESET_SECONDS"
        ),
        start_idle_reset_seconds=_parse_float(
            os.getenv("START_IDLE_RESET_SECONDS"), 180.0, min_value=0.0, name="START_IDLE_RESET_SECONDS"
        ),
        anti_link_exempt_admins=_parse_bool(os.getenv("ANTI_LINK_EXEMPT_ADMINS"), False),
        payment_qr_url=(os.getenv("PAYMENT_QR_URL") or "assets/upi_qr.png").strip(),
        upi_id=resolved_upi,
        payment_note=os.getenv("PAYMENT_NOTE", "").strip(),
        payment_upi_id=resolved_upi,
        payment_instructions=os.getenv(
            "PAYMENT_INSTRUCTIONS",
            "Send payment via the authorized method and submit your transaction reference for manual admin review.",
        ).strip(),
        payment_currency=os.getenv("PAYMENT_CURRENCY", "INR").strip().upper() or "INR",
        voice_guide_cooldown_seconds=_parse_int(
            os.getenv("VOICE_GUIDE_COOLDOWN_SECONDS"), 600, min_value=0, name="VOICE_GUIDE_COOLDOWN_SECONDS"
        ),
        referral_reward_searches=_parse_int(
            os.getenv("REFERRAL_REWARD_SEARCHES"), 2, min_value=1, name="REFERRAL_REWARD_SEARCHES"
        ),
        streak_reward_searches=_parse_int(
            os.getenv("STREAK_REWARD_SEARCHES"), 2, min_value=1, name="STREAK_REWARD_SEARCHES"
        ),
        streak_target_days=_parse_int(
            os.getenv("STREAK_TARGET_DAYS"), 7, min_value=1, name="STREAK_TARGET_DAYS"
        ),
        funny_dubed=os.getenv("Funny_dubed", "").strip(),
        port=_parse_int(os.getenv("PORT"), 8000, min_value=1, name="PORT"),
        health_bind_host=os.getenv("HEALTH_BIND_HOST", "0.0.0.0").strip() or "0.0.0.0",
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO",
        default_language=os.getenv("DEFAULT_LANGUAGE", "en").strip().lower() or "en",
        backup_dir=os.getenv("BACKUP_DIR", "backups").strip() or "backups",
        environment=os.getenv("ENVIRONMENT", "production").strip().lower() or "production",
        maintenance_mode_default=_parse_bool(os.getenv("MAINTENANCE_MODE"), False),
        broadcast_concurrency=_parse_int(os.getenv("BROADCAST_CONCURRENCY"), 15, min_value=1, name="BROADCAST_CONCURRENCY"),
        broadcast_delay_seconds=_parse_float(os.getenv("BROADCAST_DELAY_SECONDS"), 0.06, min_value=0.01, name="BROADCAST_DELAY_SECONDS"),
        scheduler_timezone=os.getenv("SCHEDULER_TIMEZONE", "UTC").strip() or "UTC",
        stream_base_url=(
            os.getenv("STREAM_BASE_URL", "").strip().rstrip("/")
            or os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
            or os.getenv("APP_URL", "").strip().rstrip("/")
            or (
                f"https://{os.getenv('KOYEB_PUBLIC_DOMAIN', '').strip().rstrip('/')}"
                if os.getenv("KOYEB_PUBLIC_DOMAIN", "").strip()
                else ""
            )
            or (
                f"https://{os.getenv('RAILWAY_PUBLIC_DOMAIN', '').strip().rstrip('/')}"
                if os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip()
                else ""
            )
        ),
        stream_base_url_explicit=bool(os.getenv("STREAM_BASE_URL", "").strip()),
        stream_secret=os.getenv("STREAM_SECRET", "").strip(),
        stream_link_ttl_seconds=_parse_int(
            os.getenv("STREAM_LINK_TTL_SECONDS"), 86400, min_value=60, name="STREAM_LINK_TTL_SECONDS"
        ),
        stream_internal_port=_parse_int(
            os.getenv("STREAM_INTERNAL_PORT"), 8080, min_value=1, name="STREAM_INTERNAL_PORT"
        ),
        api_id=_parse_int(os.getenv("API_ID"), 0, min_value=0, name="API_ID"),
        api_hash=os.getenv("API_HASH", "").strip(),
    )

    if validate:
        settings.validate()
    return settings

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
