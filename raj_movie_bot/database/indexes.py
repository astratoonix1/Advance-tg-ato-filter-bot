# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Idempotent MongoDB index creation across all 17 collections."""

from __future__ import annotations

import logging

from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, TEXT, IndexModel

from database.collections import Collections

logger = logging.getLogger(__name__)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create all indexes and unique constraints safely and idempotently."""

    index_map: dict[str, list[IndexModel]] = {
        Collections.USERS: [
            IndexModel([("user_id", ASCENDING)], unique=True, name="uniq_user_id"),
            IndexModel([("is_banned", ASCENDING)], name="idx_user_banned"),
            IndexModel([("last_active_at", DESCENDING)], name="idx_user_last_active"),
            IndexModel([("language", ASCENDING)], name="idx_user_language"),
        ],
        Collections.ADMINS: [
            IndexModel([("user_id", ASCENDING)], unique=True, name="uniq_admin_user_id"),
            IndexModel([("role", ASCENDING)], name="idx_admin_role"),
        ],
        Collections.MOVIES: [
            IndexModel([("normalized_title", ASCENDING), ("year", ASCENDING)], name="idx_movie_title_year"),
            IndexModel([("tmdb_id", ASCENDING)], sparse=True, name="idx_movie_tmdb_id"),
            IndexModel([("imdb_id", ASCENDING)], sparse=True, name="idx_movie_imdb_id"),
            IndexModel(
                [("title", TEXT), ("original_title", TEXT), ("aliases", TEXT)],
                name="txt_movie_search",
                default_language="none",
            ),
            IndexModel([("popularity", DESCENDING)], name="idx_movie_popularity"),
            IndexModel([("rating", DESCENDING)], name="idx_movie_rating"),
            IndexModel([("created_at", DESCENDING)], name="idx_movie_created"),
        ],
        Collections.FILES: [
            IndexModel([("fingerprint", ASCENDING)], unique=True, name="uniq_file_fingerprint"),
            IndexModel([("channel_id", ASCENDING), ("message_id", ASCENDING)], unique=True, name="uniq_file_origin"),
            IndexModel([("normalized_title", ASCENDING)], name="idx_file_norm_title"),
            IndexModel([("year", ASCENDING)], name="idx_file_year"),
            IndexModel([("quality", ASCENDING)], name="idx_file_quality"),
            IndexModel([("languages", ASCENDING)], name="idx_file_languages"),
            IndexModel([("movie_id", ASCENDING)], name="idx_file_movie_id"),
            IndexModel([("indexed_at", DESCENDING)], name="idx_file_indexed_at"),
            IndexModel(
                [("title", TEXT), ("file_name", TEXT), ("caption", TEXT)],
                name="txt_file_search",
                default_language="none",
            ),
        ],
        Collections.CHANNELS: [
            IndexModel([("channel_id", ASCENDING)], unique=True, name="uniq_channel_id"),
            IndexModel([("channel_type", ASCENDING), ("enabled", ASCENDING)], name="idx_channel_type_enabled"),
        ],
        Collections.SUBSCRIPTIONS: [
            IndexModel([("plan_id", ASCENDING)], unique=True, name="uniq_plan_id"),
            IndexModel([("active", ASCENDING), ("duration_days", ASCENDING)], name="idx_plan_active_days"),
        ],
        Collections.PREMIUM_USERS: [
            IndexModel([("user_id", ASCENDING)], unique=True, name="uniq_premium_user_id"),
            IndexModel([("expires_at", ASCENDING)], name="idx_premium_expires"),
            IndexModel([("active", ASCENDING), ("expires_at", ASCENDING)], name="idx_premium_active_exp"),
        ],
        Collections.PAYMENTS: [
            IndexModel([("payment_id", ASCENDING)], unique=True, name="uniq_payment_id"),
            IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="idx_payment_user"),
            IndexModel([("status", ASCENDING), ("created_at", DESCENDING)], name="idx_payment_status"),
            IndexModel([("reference_id", ASCENDING)], sparse=True, name="idx_payment_ref"),
        ],
        Collections.BOT_SETTINGS: [
            IndexModel([("key", ASCENDING)], unique=True, name="uniq_setting_key"),
        ],
        Collections.SEARCH_HISTORY: [
            IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="idx_hist_user_time"),
            IndexModel([("day_key", ASCENDING)], name="idx_hist_day"),
            IndexModel([("month_key", ASCENDING)], name="idx_hist_month"),
            # Auto-expire raw history after 180 days to bound storage
            IndexModel([("created_at", ASCENDING)], expireAfterSeconds=180 * 86400, name="ttl_hist_180d"),
        ],
        Collections.BROADCASTS: [
            IndexModel([("broadcast_id", ASCENDING)], unique=True, name="uniq_broadcast_id"),
            IndexModel([("created_at", DESCENDING)], name="idx_broadcast_created"),
        ],
        Collections.ACTIVITY_LOGS: [
            IndexModel([("created_at", DESCENDING)], name="idx_activity_created"),
            IndexModel([("event_type", ASCENDING)], name="idx_activity_event"),
            IndexModel([("level", ASCENDING)], name="idx_activity_level"),
            # Keep activity logs for 90 days
            IndexModel([("created_at", ASCENDING)], expireAfterSeconds=90 * 86400, name="ttl_activity_90d"),
        ],
        Collections.INDEXING_JOBS: [
            IndexModel([("job_id", ASCENDING)], unique=True, name="uniq_job_id"),
            IndexModel([("channel_id", ASCENDING), ("status", ASCENDING)], name="idx_job_channel_status"),
            IndexModel([("started_at", DESCENDING)], name="idx_job_started"),
        ],
        Collections.PENDING_DELETES: [
            IndexModel([("delete_at", ASCENDING)], name="idx_pending_delete_at"),
            IndexModel([("chat_id", ASCENDING), ("message_id", ASCENDING)], unique=True, name="uniq_pending_delete_msg"),
        ],
        Collections.MOVIE_REQUESTS: [
            IndexModel([("request_id", ASCENDING)], unique=True, name="uniq_movie_request_id"),
            IndexModel([("user_id", ASCENDING), ("normalized_query", ASCENDING), ("created_at", DESCENDING)], name="idx_mreq_user_query_time"),
            IndexModel([("status", ASCENDING), ("created_at", DESCENDING)], name="idx_mreq_status_time"),
        ],
        Collections.UPDATE_CHANNEL_POSTS: [
            IndexModel([("query_token", ASCENDING)], unique=True, name="uniq_update_post_token"),
            IndexModel([("movie_key", ASCENDING)], sparse=True, name="idx_update_post_movie_key"),
            IndexModel([("normalized_title", ASCENDING), ("posted_at", DESCENDING)], name="idx_update_post_title_time"),
        ],
        Collections.DAILY_USAGE: [
            IndexModel([("user_id", ASCENDING), ("date_key", ASCENDING)], unique=True, name="uniq_daily_usage_user_date"),
            IndexModel([("date_key", ASCENDING)], name="idx_daily_usage_date"),
        ],
        Collections.PROMO_CODES: [
            IndexModel([("code", ASCENDING)], unique=True, name="uniq_promo_code"),
            IndexModel([("active", ASCENDING), ("expires_at", ASCENDING)], name="idx_promo_active_exp"),
        ],
        Collections.GROUPS: [
            IndexModel([("chat_id", ASCENDING)], unique=True, name="uniq_group_chat_id"),
            IndexModel([("is_active", ASCENDING)], name="idx_group_active"),
        ],
    }

    for collection_name, models in index_map.items():
        try:
            await db[collection_name].create_indexes(models)
        except Exception as exc:
            logger.error("Failed creating indexes for '%s': %s", collection_name, exc)
            raise

    logger.info("Ensured MongoDB indexes across %d collections.", len(index_map))

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
