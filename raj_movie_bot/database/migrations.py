# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Versioned MongoDB schema migrations and initial configuration seeding."""

from __future__ import annotations

import logging
from typing import Awaitable, Callable

from motor.motor_asyncio import AsyncIOMotorDatabase

from config import Settings
from database.collections import DEFAULT_PLANS, Collections
from utils.time_utils import utc_now

logger = logging.getLogger(__name__)

MigrationFn = Callable[[AsyncIOMotorDatabase, Settings], Awaitable[None]]


async def _migration_001_seed_settings_and_plans(
    db: AsyncIOMotorDatabase, settings: Settings
) -> None:
    """Seed initial owner admin, editable plans, and core bot settings."""
    now = utc_now()

    # Seed owner record
    await db[Collections.ADMINS].update_one(
        {"user_id": settings.owner_id},
        {
            "$setOnInsert": {
                "user_id": settings.owner_id,
                "role": "owner",
                "username": settings.owner_username,
                "added_by": settings.owner_id,
                "created_at": now,
            }
        },
        upsert=True,
    )

    for admin_id in settings.admin_ids:
        if admin_id == settings.owner_id:
            continue
        await db[Collections.ADMINS].update_one(
            {"user_id": admin_id},
            {
                "$setOnInsert": {
                    "user_id": admin_id,
                    "role": "admin",
                    "username": "",
                    "added_by": settings.owner_id,
                    "created_at": now,
                }
            },
            upsert=True,
        )

    # Seed default subscription plans
    for plan in DEFAULT_PLANS:
        await db[Collections.SUBSCRIPTIONS].update_one(
            {"plan_id": plan["plan_id"]},
            {"$setOnInsert": {**plan, "currency": settings.payment_currency, "created_at": now}},
            upsert=True,
        )

    # Seed default bot_settings documents
    defaults = {
        "bot_profile": {
            "owner_name": settings.owner_name,
            "owner_username": settings.owner_username,
            "bot_name": settings.bot_name,
            "bot_version": settings.bot_version,
            "developer_credit": settings.developer_credit,
            "update_channel": settings.update_channel,
            "official_channel": settings.official_channel,
            "support_group": settings.support_group,
            "hosting_provider": settings.hosting_provider,
            "welcome_message": "",
            "about_message": "",
            "force_sub_message": "",
        },
        "runtime_flags": {
            "maintenance_mode": settings.maintenance_mode_default,
            "force_sub_enabled": bool(settings.default_force_sub_channels),
            "free_daily_search_limit": settings.free_daily_search_limit,
            "premium_daily_search_limit": settings.premium_daily_search_limit,
            "results_per_page": settings.results_per_page,
            "fuzzy_search_enabled": True,
            "auto_index_enabled": True,
            "tmdb_banner_enabled": True,
            "update_channel_autopost": True,
            "button_style_mode": "colorful",
            "protect_content": False,
        },
        "payment_config": {
            "upi_id": settings.payment_upi_id,
            "instructions": settings.payment_instructions,
            "currency": settings.payment_currency,
        },
        "translation_overrides": {},
    }

    for key, value in defaults.items():
        await db[Collections.BOT_SETTINGS].update_one(
            {"key": key},
            {"$setOnInsert": {"key": key, "value": value, "updated_at": now}},
            upsert=True,
        )

    # Seed default force-subscribe channels from environment
    for ch_id in settings.default_force_sub_channels:
        await db[Collections.CHANNELS].update_one(
            {"channel_id": ch_id},
            {
                "$setOnInsert": {
                    "channel_id": ch_id,
                    "title": f"Force-Sub Channel {ch_id}",
                    "username": "",
                    "invite_link": "",
                    "channel_type": "force_sub",
                    "enabled": True,
                    "last_message_id": 0,
                    "added_by": settings.owner_id,
                    "created_at": now,
                }
            },
            upsert=True,
        )


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

async def _migration_002_normalize_file_fields(
    db: AsyncIOMotorDatabase, _settings: Settings
) -> None:
    """Backfill optional fields on older indexed file documents."""
    await db[Collections.FILES].update_many(
        {"languages": {"$exists": False}},
        {"$set": {"languages": []}},
    )
    await db[Collections.FILES].update_many(
        {"access_count": {"$exists": False}},
        {"$set": {"access_count": 0}},
    )


async def _migration_003_update_inr_plans_and_pending_deletes(
    db: AsyncIOMotorDatabase, settings: Settings
) -> None:
    """Upsert the 5 INR (₹) subscription plans and ensure pending_deletes indexes exist."""
    from pymongo import ASCENDING, IndexModel

    now = utc_now()
    premium_limit = int(settings.premium_daily_search_limit)

    for plan in DEFAULT_PLANS:
        doc = {
            **plan,
            "currency": "INR",
            "daily_search_limit": premium_limit,
            "active": True,
            "updated_at": now,
        }
        await db[Collections.SUBSCRIPTIONS].update_one(
            {"plan_id": plan["plan_id"]},
            {
                "$set": doc,
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
        )

    await db[Collections.PENDING_DELETES].create_indexes(
        [
            IndexModel([("delete_at", ASCENDING)], name="idx_pending_delete_at"),
            IndexModel([("chat_id", ASCENDING), ("message_id", ASCENDING)], unique=True, name="uniq_pending_delete_msg"),
        ]
    )

    if settings.upi_id:
        await db[Collections.BOT_SETTINGS].update_one(
            {"key": "payment_config"},
            {
                "$set": {
                    "value.currency": "INR",
                    "value.upi_id": settings.upi_id,
                    "updated_at": now,
                }
            },
            upsert=True,
        )
    else:
        await db[Collections.BOT_SETTINGS].update_one(
            {"key": "payment_config"},
            {
                "$set": {
                    "value.currency": "INR",
                    "updated_at": now,
                }
            },
            upsert=True,
        )


async def _migration_004_requests_and_autopost(
    db: AsyncIOMotorDatabase, _settings: Settings
) -> None:
    """Backfill tmdb_banner_enabled / update_channel_autopost flags and ensure new indexes."""
    from pymongo import ASCENDING, DESCENDING, IndexModel

    now = utc_now()
    await db[Collections.BOT_SETTINGS].update_one(
        {"key": "runtime_flags", "value.tmdb_banner_enabled": {"$exists": False}},
        {"$set": {"value.tmdb_banner_enabled": True, "updated_at": now}},
    )
    await db[Collections.BOT_SETTINGS].update_one(
        {"key": "runtime_flags", "value.update_channel_autopost": {"$exists": False}},
        {"$set": {"value.update_channel_autopost": True, "updated_at": now}},
    )

    await db[Collections.MOVIE_REQUESTS].create_indexes(
        [
            IndexModel([("request_id", ASCENDING)], unique=True, name="uniq_movie_request_id"),
            IndexModel([("user_id", ASCENDING), ("normalized_query", ASCENDING), ("created_at", DESCENDING)], name="idx_mreq_user_query_time"),
            IndexModel([("status", ASCENDING), ("created_at", DESCENDING)], name="idx_mreq_status_time"),
        ]
    )
    await db[Collections.UPDATE_CHANNEL_POSTS].create_indexes(
        [
            IndexModel([("query_token", ASCENDING)], unique=True, name="uniq_update_post_token"),
            IndexModel([("normalized_title", ASCENDING), ("posted_at", DESCENDING)], name="idx_update_post_title_time"),
        ]
    )


async def _migration_005_daily_quota_ist_and_limit_3(
    db: AsyncIOMotorDatabase, settings: Settings
) -> None:
    """Set free_daily_search_limit to 3 in existing runtime_flags and index daily_usage."""
    from pymongo import ASCENDING, IndexModel

    now = utc_now()
    target_limit = int(settings.free_daily_search_limit or 3)
    if target_limit > 3:
        target_limit = 3
    await db[Collections.BOT_SETTINGS].update_one(
        {"key": "runtime_flags"},
        {"$set": {"value.free_daily_search_limit": target_limit, "updated_at": now}},
        upsert=True,
    )
    await db[Collections.DAILY_USAGE].create_indexes(
        [
            IndexModel([("user_id", ASCENDING), ("date_key", ASCENDING)], unique=True, name="uniq_daily_usage_user_date"),
            IndexModel([("date_key", ASCENDING)], name="idx_daily_usage_date"),
        ]
    )


async def _migration_006_update_plan_tiers_and_quotas(
    db: AsyncIOMotorDatabase, _settings: Settings
) -> None:
    """Upsert updated INR plan pricing, badges, benefits, and per-plan daily search quotas."""
    now = utc_now()
    for plan in DEFAULT_PLANS:
        doc = {
            **plan,
            "currency": "INR",
            "active": True,
            "updated_at": now,
        }
        await db[Collections.SUBSCRIPTIONS].update_one(
            {"plan_id": plan["plan_id"]},
            {
                "$set": doc,
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
        )
        await db[Collections.PREMIUM_USERS].update_many(
            {"plan_id": plan["plan_id"]},
            {"$set": {"daily_search_limit": int(plan["daily_search_limit"]), "updated_at": now}},
        )


async def _migration_007_button_style_mode_default(
    db: AsyncIOMotorDatabase, _settings: Settings
) -> None:
    """Backfill runtime_flags.button_style_mode='colorful' when missing."""
    await db[Collections.BOT_SETTINGS].update_one(
        {"key": "runtime_flags", "value.button_style_mode": {"$exists": False}},
        {"$set": {"value.button_style_mode": "colorful", "updated_at": utc_now()}},
    )


MIGRATIONS: list[tuple[int, str, MigrationFn]] = [
    (1, "seed_settings_and_plans", _migration_001_seed_settings_and_plans),
    (2, "normalize_file_fields", _migration_002_normalize_file_fields),
    (3, "update_inr_plans_and_pending_deletes", _migration_003_update_inr_plans_and_pending_deletes),
    (4, "requests_and_autopost", _migration_004_requests_and_autopost),
    (5, "daily_quota_ist_and_limit_3", _migration_005_daily_quota_ist_and_limit_3),
    (6, "update_plan_tiers_and_quotas", _migration_006_update_plan_tiers_and_quotas),
    (7, "button_style_mode_default", _migration_007_button_style_mode_default),
]


async def run_migrations(db: AsyncIOMotorDatabase, settings: Settings) -> int:
    """Execute any pending schema migrations in order."""
    meta = await db[Collections.BOT_SETTINGS].find_one({"key": "schema_version"})
    current_version = int(meta["value"]["version"]) if meta and "value" in meta else 0
    applied = 0

    for version, name, fn in MIGRATIONS:
        if version <= current_version:
            continue
        logger.info("Applying database migration %03d: %s", version, name)
        await fn(db, settings)
        await db[Collections.BOT_SETTINGS].update_one(
            {"key": "schema_version"},
            {
                "$set": {
                    "key": "schema_version",
                    "value": {"version": version, "last_migration": name},
                    "updated_at": utc_now(),
                }
            },
            upsert=True,
        )
        applied += 1

    logger.info("Database schema ready at version %d (%d applied).", max(current_version, MIGRATIONS[-1][0]), applied)
    return applied

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
