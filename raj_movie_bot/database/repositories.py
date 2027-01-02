# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Async MongoDB repository layer covering all 17 collections."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from database.collections import Collections
from utils.time_utils import ensure_utc, month_key, today_key, utc_now


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class DatabaseRepositories:
    """Centralized, validated async CRUD access for all bot collections."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db

    # ---------- USERS ----------

    async def upsert_user(
        self,
        *,
        user_id: int,
        first_name: str,
        last_name: str = "",
        username: str = "",
        default_language: str = "en",
    ) -> dict[str, Any]:
        now = utc_now()
        doc = await self.db[Collections.USERS].find_one_and_update(
            {"user_id": user_id},
            {
                "$set": {
                    "first_name": first_name[:64],
                    "last_name": last_name[:64],
                    "username": username.lstrip("@")[:64],
                    "last_active_at": now,
                },
                "$setOnInsert": {
                    "user_id": user_id,
                    "language": default_language,
                    "is_banned": False,
                    "ban_reason": "",
                    "daily_searches": 0,
                    "daily_search_date": today_key(now),
                    "total_searches": 0,
                    "extra_searches": 0,
                    "is_vip": False,
                    "protect_content": False,
                    "stream_online_enabled": True,
                    "search_mute_until": None,
                    "admin_note": "",
                    "warnings": 0,
                    "last_searches": [],
                    "total_files_received": 0,
                    "joined_at": now,
                },
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return doc or {}

    async def get_user(self, user_id: int) -> dict[str, Any] | None:
        return await self.db[Collections.USERS].find_one({"user_id": user_id})

    async def set_user_language(self, user_id: int, language: str) -> None:
        now = utc_now()
        await self.db[Collections.USERS].update_one(
            {"user_id": user_id},
            {
                "$set": {"language": language, "last_active_at": now},
                "$setOnInsert": {
                    "user_id": user_id,
                    "first_name": "User",
                    "last_name": "",
                    "username": "",
                    "is_banned": False,
                    "ban_reason": "",
                    "daily_searches": 0,
                    "daily_search_date": today_key(now),
                    "total_searches": 0,
                    "extra_searches": 0,
                    "joined_at": now,
                },
            },
            upsert=True,
        )

    async def set_user_ban(self, user_id: int, banned: bool, reason: str = "") -> bool:
        now = utc_now()
        updates: dict[str, Any] = {
            "is_banned": banned,
            "is_blocked": banned,
            "ban_reason": reason[:200] if banned else "",
            "block_reason": reason[:200] if banned else "",
            "blocked_at": now if banned else None,
        }
        result = await self.db[Collections.USERS].update_one({"user_id": user_id}, {"$set": updates})
        return result.matched_count > 0

    async def block_user(self, user_id: int, *, reason: str = "", blocked_by: int = 0) -> bool:
        now = utc_now()
        result = await self.db[Collections.USERS].update_one(
            {"user_id": user_id},
            {
                "$set": {
                    "is_blocked": True,
                    "is_banned": True,
                    "block_reason": reason[:200] or "Restricted by administrator",
                    "ban_reason": reason[:200] or "Restricted by administrator",
                    "blocked_at": now,
                    "blocked_by": blocked_by,
                    "last_active_at": now,
                },
                "$setOnInsert": {
                    "user_id": user_id,
                    "first_name": "User",
                    "last_name": "",
                    "username": "",
                    "language": "en",
                    "daily_searches": 0,
                    "daily_search_date": today_key(now),
                    "total_searches": 0,
                    "extra_searches": 0,
                    "joined_at": now,
                },
            },
            upsert=True,
        )
        return result.acknowledged

    async def unblock_user(self, user_id: int) -> bool:
        result = await self.db[Collections.USERS].update_one(
            {"user_id": user_id},
            {
                "$set": {
                    "is_blocked": False,
                    "is_banned": False,
                    "block_reason": "",
                    "ban_reason": "",
                    "blocked_at": None,
                    "blocked_by": None,
                }
            },
        )
        return result.matched_count > 0

    async def list_blocked_users(self, *, skip: int = 0, limit: int = 20) -> list[dict[str, Any]]:
        query = {"$or": [{"is_blocked": True}, {"is_banned": True}]}
        cursor = self.db[Collections.USERS].find(query).sort("blocked_at", DESCENDING).skip(skip).limit(limit)
        return await cursor.to_list(length=limit)

    async def delete_user_and_data(self, user_id: int) -> dict[str, int]:
        u_res = await self.db[Collections.USERS].delete_one({"user_id": user_id})
        h_res = await self.db[Collections.SEARCH_HISTORY].delete_many({"user_id": user_id})
        p_res = await self.db[Collections.PREMIUM_USERS].delete_many({"user_id": user_id})
        pay_res = await self.db[Collections.PAYMENTS].delete_many({"user_id": user_id})
        return {
            "users": int(u_res.deleted_count),
            "history": int(h_res.deleted_count),
            "premium": int(p_res.deleted_count),
            "payments": int(pay_res.deleted_count),
        }

    async def get_daily_usage(self, user_id: int, date_key: str | None = None) -> int:
        """Read today's (Asia/Kolkata IST) consumed request count from daily_usage."""
        day = date_key or today_key()
        doc = await self.db[Collections.DAILY_USAGE].find_one(
            {"user_id": int(user_id), "date_key": day},
            {"count": 1},
        )
        return int(doc.get("count", 0)) if doc else 0

    async def try_consume_daily_usage(
        self,
        user_id: int,
        limit: int,
        date_key: str | None = None,
    ) -> tuple[bool, int]:
        """Atomically consume 1 daily quota unit if count < limit (race/double-click safe).

        Returns (allowed, current_count_after_operation).
        """
        day = date_key or today_key()
        safe_limit = max(0, int(limit))
        now = utc_now()
        if safe_limit <= 0:
            current = await self.get_daily_usage(user_id, day)
            return False, current

        # Ensure document exists atomically without altering existing count
        try:
            await self.db[Collections.DAILY_USAGE].update_one(
                {"user_id": int(user_id), "date_key": day},
                {"$setOnInsert": {"user_id": int(user_id), "date_key": day, "count": 0, "created_at": now}},
                upsert=True,
            )
        except DuplicateKeyError:
            # Another concurrent write already created the (user_id, date_key) doc; continue to atomic guard
            pass

        # Atomic conditional increment prevents concurrent spam/double-click bypass
        try:
            updated = await self.db[Collections.DAILY_USAGE].find_one_and_update(
                {"user_id": int(user_id), "date_key": day, "count": {"$lt": safe_limit}},
                {"$inc": {"count": 1}, "$set": {"updated_at": now}},
                return_document=ReturnDocument.AFTER,
            )
        except DuplicateKeyError:
            # Guard against upsert+DuplicateKeyError races: re-read non-upsert count and deny if >= limit
            current = await self.get_daily_usage(user_id, day)
            return False, max(current, safe_limit)
        if updated is None:
            current = await self.get_daily_usage(user_id, day)
            return False, current

        new_count = int(updated.get("count", 1))
        # Mirror onto users doc for legacy admin/stats views
        await self.db[Collections.USERS].update_one(
            {"user_id": int(user_id)},
            {
                "$set": {"daily_search_date": day, "daily_searches": new_count, "last_active_at": now},
                "$inc": {"total_searches": 1},
            },
        )
        return True, new_count

    async def decrement_daily_usage(self, user_id: int, date_key: str | None = None) -> int:
        """Safely refund 1 quota unit when delivery could not complete (e.g. PM forbidden)."""
        day = date_key or today_key()
        updated = await self.db[Collections.DAILY_USAGE].find_one_and_update(
            {"user_id": int(user_id), "date_key": day, "count": {"$gt": 0}},
            {"$inc": {"count": -1}, "$set": {"updated_at": utc_now()}},
            return_document=ReturnDocument.AFTER,
        )
        new_count = int(updated.get("count", 0)) if updated else 0
        await self.db[Collections.USERS].update_one(
            {"user_id": int(user_id), "daily_search_date": day},
            {"$set": {"daily_searches": new_count}},
        )
        return new_count

    async def reset_daily_usage(self, user_id: int, date_key: str | None = None) -> int:
        """Reset today's (IST) consumed daily quota counter to 0 (e.g., on fresh Premium activation)."""
        uid = int(user_id)
        day = date_key or today_key()
        now = utc_now()
        await self.db[Collections.DAILY_USAGE].update_one(
            {"user_id": uid, "date_key": day},
            {
                "$set": {"count": 0, "updated_at": now},
                "$setOnInsert": {"user_id": uid, "date_key": day, "created_at": now},
            },
            upsert=True,
        )
        await self.db[Collections.USERS].update_one(
            {"user_id": uid},
            {"$set": {"daily_search_date": day, "daily_searches": 0}},
        )
        return 0

    async def get_extra_searches(self, user_id: int) -> int:
        """Read persistent non-expiring Search Top-Up balance from users.extra_searches."""
        doc = await self.db[Collections.USERS].find_one(
            {"user_id": int(user_id)},
            {"extra_searches": 1},
        )
        if not doc:
            return 0
        try:
            return max(0, int(doc.get("extra_searches", 0) or 0))
        except (TypeError, ValueError):
            return 0

    async def add_extra_searches(self, user_id: int, amount: int) -> int:
        """Atomically credit purchased top-up searches (never reset at midnight IST)."""
        safe_amount = max(0, int(amount))
        if safe_amount <= 0:
            return await self.get_extra_searches(user_id)
        now = utc_now()
        updated = await self.db[Collections.USERS].find_one_and_update(
            {"user_id": int(user_id)},
            {
                "$inc": {"extra_searches": safe_amount},
                "$set": {"last_active_at": now},
                "$setOnInsert": {
                    "user_id": int(user_id),
                    "first_name": "User",
                    "last_name": "",
                    "username": "",
                    "language": "en",
                    "is_banned": False,
                    "ban_reason": "",
                    "daily_searches": 0,
                    "daily_search_date": today_key(now),
                    "total_searches": 0,
                    "joined_at": now,
                },
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return max(0, int((updated or {}).get("extra_searches", safe_amount) or 0))

    async def try_consume_extra_search(self, user_id: int) -> tuple[bool, int]:
        """Atomically decrement extra_searches by 1 if balance >= 1."""
        now = utc_now()
        updated = await self.db[Collections.USERS].find_one_and_update(
            {"user_id": int(user_id), "extra_searches": {"$gte": 1}},
            {"$inc": {"extra_searches": -1, "total_searches": 1}, "$set": {"last_active_at": now}},
            return_document=ReturnDocument.AFTER,
        )
        if updated is None:
            current = await self.get_extra_searches(user_id)
            return False, current
        return True, max(0, int(updated.get("extra_searches", 0) or 0))

    async def get_active_lucky_offer(self, user_id: int) -> dict[str, Any] | None:
        """Return active, unexpired, unclaimed Lucky Offer saved on the user record."""
        from utils.time_utils import ensure_utc

        doc = await self.db[Collections.USERS].find_one(
            {"user_id": int(user_id)},
            {"lucky_offer": 1},
        )
        offer = (doc or {}).get("lucky_offer")
        if not isinstance(offer, dict) or offer.get("claimed"):
            return None
        expires_at = offer.get("expires_at")
        if expires_at is None:
            return None
        if ensure_utc(expires_at) <= utc_now():
            return None
        return dict(offer)

    async def get_or_create_lucky_offer(
        self,
        user_id: int,
        *,
        bonus_min: int = 1,
        bonus_max: int = 10,
        discount_choices: tuple[int, ...] = (10, 15, 20),
        expiry_minutes: int = 60,
    ) -> dict[str, Any]:
        """Return existing active Lucky Offer or roll & persist a new one (prevents refresh cheating)."""
        import random
        from datetime import timedelta

        existing = await self.get_active_lucky_offer(user_id)
        if existing is not None:
            return existing

        low_b = max(1, int(bonus_min))
        high_b = max(low_b, int(bonus_max))
        safe_discounts = tuple(int(d) for d in discount_choices if 0 < int(d) <= 90) or (10, 15, 20)
        safe_expiry = max(1, int(expiry_minutes))
        now = utc_now()
        offer: dict[str, Any] = {
            "lucky_bonus": random.randint(low_b, high_b),
            "discount_percent": random.choice(safe_discounts),
            "expiry_minutes": safe_expiry,
            "created_at": now,
            "expires_at": now + timedelta(minutes=safe_expiry),
            "claimed": False,
        }
        await self.db[Collections.USERS].update_one(
            {"user_id": int(user_id)},
            {
                "$set": {"lucky_offer": offer, "last_active_at": now},
                "$setOnInsert": {
                    "user_id": int(user_id),
                    "first_name": "User",
                    "last_name": "",
                    "username": "",
                    "language": "en",
                    "is_banned": False,
                    "ban_reason": "",
                    "daily_searches": 0,
                    "daily_search_date": today_key(now),
                    "total_searches": 0,
                    "extra_searches": 0,
                    "joined_at": now,
                },
            },
            upsert=True,
        )
        return dict(offer)

    async def mark_lucky_offer_claimed(self, user_id: int) -> None:
        """Mark the user's current Lucky Offer as claimed after admin payment approval."""
        await self.db[Collections.USERS].update_one(
            {"user_id": int(user_id)},
            {"$set": {"lucky_offer.claimed": True, "lucky_offer.claimed_at": utc_now()}},
        )

    async def increment_user_search(self, user_id: int) -> int:
        """Atomically increment daily & total searches, resetting on a new IST day."""
        day = today_key()
        now = utc_now()
        try:
            await self.db[Collections.DAILY_USAGE].update_one(
                {"user_id": int(user_id), "date_key": day},
                {"$setOnInsert": {"user_id": int(user_id), "date_key": day, "count": 0, "created_at": now}},
                upsert=True,
            )
        except DuplicateKeyError:
            pass
        updated = await self.db[Collections.DAILY_USAGE].find_one_and_update(
            {"user_id": int(user_id), "date_key": day},
            {"$inc": {"count": 1}, "$set": {"updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )
        count = int((updated or {}).get("count", 1))
        await self.db[Collections.USERS].update_one(
            {"user_id": int(user_id)},
            {
                "$set": {"daily_search_date": day, "daily_searches": count, "last_active_at": now},
                "$inc": {"total_searches": 1},
            },
        )
        return count

    async def list_users(self, *, skip: int = 0, limit: int = 20, only_active: bool = False) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"is_banned": False, "is_blocked": {"$ne": True}} if only_active else {}
        cursor = self.db[Collections.USERS].find(query).sort("last_active_at", DESCENDING).skip(skip).limit(limit)
        return await cursor.to_list(length=limit)

    async def count_users(self, *, only_blocked: bool = False) -> int:
        query = {"$or": [{"is_blocked": True}, {"is_banned": True}]} if only_blocked else {}
        return await self.db[Collections.USERS].count_documents(query)

    async def iter_broadcast_user_ids(self) -> list[int]:
        cursor = self.db[Collections.USERS].find(
            {"is_banned": False, "is_blocked": {"$ne": True}}, {"user_id": 1}
        )
        docs = await cursor.to_list(length=None)
        return [int(doc["user_id"]) for doc in docs if "user_id" in doc]

    # ---------- GROUPS ----------

    async def upsert_group(self, chat_id: int, *, title: str = "", chat_type: str = "supergroup") -> None:
        now = utc_now()
        await self.db[Collections.GROUPS].update_one(
            {"chat_id": int(chat_id)},
            {
                "$set": {
                    "title": (title or "")[:200],
                    "chat_type": chat_type or "supergroup",
                    "is_active": True,
                    "last_active_at": now,
                },
                "$setOnInsert": {"joined_at": now},
            },
            upsert=True,
        )

    async def mark_group_inactive(self, chat_id: int) -> None:
        await self.db[Collections.GROUPS].update_one(
            {"chat_id": int(chat_id)},
            {"$set": {"is_active": False, "updated_at": utc_now()}},
        )

    async def count_groups(self) -> int:
        return await self.db[Collections.GROUPS].count_documents({"is_active": {"$ne": False}})

    async def iter_broadcast_group_ids(self) -> list[int]:
        cursor = self.db[Collections.GROUPS].find({"is_active": {"$ne": False}}, {"chat_id": 1})
        docs = await cursor.to_list(length=None)
        return [int(doc["chat_id"]) for doc in docs if "chat_id" in doc]

    # ---------- ADMINS ----------

    async def is_admin(self, user_id: int) -> bool:
        doc = await self.db[Collections.ADMINS].find_one({"user_id": user_id}, {"_id": 1})
        return doc is not None

    async def get_admin(self, user_id: int) -> dict[str, Any] | None:
        return await self.db[Collections.ADMINS].find_one({"user_id": user_id})

    async def add_admin(self, user_id: int, added_by: int, username: str = "", role: str = "admin") -> None:
        await self.db[Collections.ADMINS].update_one(
            {"user_id": user_id},
            {
                "$set": {"role": role, "username": username.lstrip("@"), "added_by": added_by},
                "$setOnInsert": {"created_at": utc_now()},
            },
            upsert=True,
        )

    async def remove_admin(self, user_id: int) -> bool:
        result = await self.db[Collections.ADMINS].delete_one({"user_id": user_id, "role": {"$ne": "owner"}})
        return result.deleted_count > 0

    async def list_admins(self) -> list[dict[str, Any]]:
        return await self.db[Collections.ADMINS].find().sort("created_at", 1).to_list(length=100)

    # ---------- CHANNELS ----------

    async def upsert_channel(
        self,
        *,
        channel_id: int,
        title: str,
        channel_type: str,
        username: str = "",
        invite_link: str = "",
        added_by: int = 0,
    ) -> dict[str, Any]:
        doc = await self.db[Collections.CHANNELS].find_one_and_update(
            {"channel_id": channel_id},
            {
                "$set": {
                    "title": title[:128],
                    "channel_type": channel_type,
                    "username": username.lstrip("@"),
                    "invite_link": invite_link,
                    "enabled": True,
                    "updated_at": utc_now(),
                },
                "$setOnInsert": {
                    "channel_id": channel_id,
                    "last_message_id": 0,
                    "added_by": added_by,
                    "created_at": utc_now(),
                },
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return doc or {}

    async def remove_channel(self, channel_id: int, channel_type: str | None = None) -> bool:
        query: dict[str, Any] = {"channel_id": channel_id}
        if channel_type:
            query["channel_type"] = channel_type
        result = await self.db[Collections.CHANNELS].delete_one(query)
        return result.deleted_count > 0

    async def list_channels(self, channel_type: str | None = None, *, enabled_only: bool = False) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if channel_type:
            query["channel_type"] = channel_type
        if enabled_only:
            query["enabled"] = True
        return await self.db[Collections.CHANNELS].find(query).sort("created_at", 1).to_list(length=200)

    async def update_channel_cursor(self, channel_id: int, message_id: int) -> None:
        await self.db[Collections.CHANNELS].update_one(
            {"channel_id": channel_id},
            {"$max": {"last_message_id": message_id}, "$set": {"updated_at": utc_now()}},
        )

    async def get_active_db_channel_ids(self, env_channel_ids: tuple[int, ...] = ()) -> set[int]:
        """Merge env DB_CHANNEL_IDS with enabled source channels stored in MongoDB."""
        channels = await self.list_channels(channel_type="source", enabled_only=True)
        merged = {int(cid) for cid in env_channel_ids if int(cid) != 0}
        merged.update(int(ch["channel_id"]) for ch in channels if ch.get("channel_id"))
        return merged

    # ---------- MOVIES ----------

    async def upsert_movie(self, movie_doc: dict[str, Any]) -> str:
        now = utc_now()
        query: dict[str, Any]
        if movie_doc.get("tmdb_id"):
            query = {"tmdb_id": movie_doc["tmdb_id"]}
        else:
            query = {
                "normalized_title": movie_doc["normalized_title"],
                "year": movie_doc.get("year"),
            }
        doc = await self.db[Collections.MOVIES].find_one_and_update(
            query,
            {
                "$set": {**movie_doc, "updated_at": now},
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return str(doc["_id"]) if doc else ""

    async def get_movie_by_tmdb_id(self, tmdb_id: int) -> dict[str, Any] | None:
        return await self.db[Collections.MOVIES].find_one({"tmdb_id": tmdb_id})

    async def get_movie_by_id(self, movie_id: str) -> dict[str, Any] | None:
        from bson import ObjectId
        from bson.errors import InvalidId

        try:
            oid = ObjectId(str(movie_id))
        except (InvalidId, TypeError, ValueError):
            return None
        return await self.db[Collections.MOVIES].find_one({"_id": oid})

    async def list_movies(self, *, sort_field: str = "created_at", limit: int = 20, skip: int = 0) -> list[dict[str, Any]]:
        allowed = {"created_at", "popularity", "rating", "year"}
        field = sort_field if sort_field in allowed else "created_at"
        return await self.db[Collections.MOVIES].find().sort(field, DESCENDING).skip(skip).limit(limit).to_list(length=limit)

    # ---------- FILES ----------

    async def insert_file(self, file_doc: dict[str, Any]) -> tuple[bool, str]:
        """Insert an indexed file; returns (inserted, status_reason)."""
        file_doc.setdefault("indexed_at", utc_now())
        file_doc.setdefault("access_count", 0)
        try:
            await self.db[Collections.FILES].insert_one(file_doc)
            return True, "inserted"
        except DuplicateKeyError:
            return False, "duplicate"

    async def get_file_by_origin(self, channel_id: int, message_id: int) -> dict[str, Any] | None:
        return await self.db[Collections.FILES].find_one({"channel_id": channel_id, "message_id": message_id})

    async def get_file_by_fingerprint(self, fingerprint: str) -> dict[str, Any] | None:
        return await self.db[Collections.FILES].find_one({"fingerprint": fingerprint})

    async def get_file_by_unique_id(self, file_unique_id: str) -> dict[str, Any] | None:
        clean_uid = str(file_unique_id or "").strip()
        if not clean_uid:
            return None
        return await self.db[Collections.FILES].find_one({"file_unique_id": clean_uid})

    async def file_exists_by_identity(self, *, file_unique_id: str = "", fingerprint: str = "") -> bool:
        """Fast pre-clone duplicate check against fingerprint or Telegram file_unique_id."""
        if fingerprint and await self.get_file_by_fingerprint(fingerprint):
            return True
        if file_unique_id and await self.get_file_by_unique_id(file_unique_id):
            return True
        return False

    async def increment_file_access(self, fingerprint: str) -> None:
        await self.db[Collections.FILES].update_one(
            {"fingerprint": fingerprint},
            {"$inc": {"access_count": 1}},
        )

    async def list_all_file_titles(self, limit: int = 5000) -> list[str]:
        cursor = self.db[Collections.FILES].find({}, {"title": 1, "_id": 0}).limit(limit)
        docs = await cursor.to_list(length=limit)
        return list({str(doc["title"]) for doc in docs if doc.get("title")})

    async def search_files(
        self,
        *,
        tokens: list[str],
        quality: str | None = None,
        language: str | None = None,
        year: int | None = None,
        limit: int = 60,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        and_clauses: list[dict[str, Any]] = []
        if tokens:
            and_clauses.extend(
                {
                    "$or": [
                        {"normalized_title": {"$regex": tok, "$options": "i"}},
                        {"file_name": {"$regex": tok, "$options": "i"}},
                        {"caption": {"$regex": tok, "$options": "i"}},
                    ]
                }
                for tok in tokens
            )
        if quality:
            query["quality"] = quality
        if language:
            lang_norm = language.strip().lower()
            if lang_norm in ("dual audio", "dual", "dual_audio"):
                and_clauses.append(
                    {
                        "$or": [
                            {"languages": {"$in": ["dual audio", "dual"]}},
                            {"file_name": {"$regex": r"dual[\s._-]*audio|\bdual\b", "$options": "i"}},
                            {"caption": {"$regex": r"dual[\s._-]*audio|\bdual\b", "$options": "i"}},
                        ]
                    }
                )
            elif lang_norm in ("multi audio", "multi", "multi_audio"):
                and_clauses.append(
                    {
                        "$or": [
                            {"languages": {"$in": ["multi audio", "multi"]}},
                            {"file_name": {"$regex": r"multi[\s._-]*audio|\bmulti\b", "$options": "i"}},
                            {"caption": {"$regex": r"multi[\s._-]*audio|\bmulti\b", "$options": "i"}},
                        ]
                    }
                )
            else:
                query["languages"] = {"$in": [lang_norm]}
        if year:
            query["year"] = year
        if and_clauses:
            query["$and"] = and_clauses

        cursor = self.db[Collections.FILES].find(query).sort("indexed_at", DESCENDING).limit(limit)
        return await cursor.to_list(length=limit)

    async def get_latest_files(self, limit: int = 12) -> list[dict[str, Any]]:
        return await self.db[Collections.FILES].find().sort("indexed_at", DESCENDING).limit(limit).to_list(length=limit)

    async def count_files_for_channel(self, channel_id: int) -> int:
        return await self.db[Collections.FILES].count_documents({"channel_id": channel_id})

    async def count_all_files(self) -> int:
        return await self.db[Collections.FILES].count_documents({})

    async def find_files_for_movie(
        self,
        *,
        tmdb_id: int | None = None,
        title: str = "",
        year: int | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Match indexed files by tmdb_id first, falling back to normalized title/year."""
        if tmdb_id:
            by_tmdb = (
                await self.db[Collections.FILES]
                .find({"tmdb_id": int(tmdb_id)})
                .sort("indexed_at", DESCENDING)
                .limit(limit)
                .to_list(length=limit)
            )
            if by_tmdb:
                return by_tmdb

        clean = re.sub(r"[^a-z0-9\s]", " ", (title or "").lower())
        tokens = [re.escape(tok) for tok in clean.split() if len(tok) >= 2][:6]
        if not tokens:
            return []

        norm_title = " ".join(clean.split())
        exact_query: dict[str, Any] = {"normalized_title": norm_title}
        if year:
            exact_query["year"] = int(year)
        exact_hits = (
            await self.db[Collections.FILES]
            .find(exact_query)
            .sort("indexed_at", DESCENDING)
            .limit(limit)
            .to_list(length=limit)
        )
        if exact_hits:
            return exact_hits

        return await self.search_files(tokens=tokens, year=int(year) if year else None, limit=limit)

    async def count_files_for_movie(
        self,
        *,
        tmdb_id: int | None = None,
        title: str = "",
        year: int | None = None,
    ) -> int:
        hits = await self.find_files_for_movie(tmdb_id=tmdb_id, title=title, year=year, limit=50)
        return len(hits)

    async def export_all_files(self) -> list[dict[str, Any]]:
        """Fetch every indexed movie/file document preserving all original MongoDB fields."""
        return await self.db[Collections.FILES].find({}).to_list(length=None)

    async def delete_all_files(self) -> int:
        """Delete ALL documents from the indexed files collection."""
        res = await self.db[Collections.FILES].delete_many({})
        return int(res.deleted_count)

    async def reset_full_database(self, settings: Any) -> dict[str, int]:
        """Wipe all user-data collections while keeping schema/indexes intact and re-seeding defaults."""
        from database.migrations import run_migrations

        target_collections = (
            Collections.FILES,
            Collections.MOVIES,
            Collections.USERS,
            Collections.SEARCH_HISTORY,
            Collections.PAYMENTS,
            Collections.PREMIUM_USERS,
            Collections.BROADCASTS,
            Collections.ACTIVITY_LOGS,
            Collections.INDEXING_JOBS,
            Collections.BOT_SETTINGS,
        )
        deleted: dict[str, int] = {}
        for col_name in target_collections:
            res = await self.db[col_name].delete_many({})
            deleted[col_name] = int(res.deleted_count)
        await run_migrations(self.db, settings)
        return deleted

    # ---------- SUBSCRIPTIONS ----------

    async def list_plans(self, *, active_only: bool = True) -> list[dict[str, Any]]:
        query = {"active": True} if active_only else {}
        return await self.db[Collections.SUBSCRIPTIONS].find(query).sort("duration_days", 1).to_list(length=50)

    async def get_plan(self, plan_id: str) -> dict[str, Any] | None:
        return await self.db[Collections.SUBSCRIPTIONS].find_one({"plan_id": plan_id})

    async def update_plan_price(self, plan_id: str, price: int, currency: str | None = None) -> bool:
        updates: dict[str, Any] = {"price": price, "updated_at": utc_now()}
        if currency:
            updates["currency"] = currency.upper()
        result = await self.db[Collections.SUBSCRIPTIONS].update_one({"plan_id": plan_id}, {"$set": updates})
        return result.matched_count > 0

    # ---------- PREMIUM USERS ----------

    async def get_premium(self, user_id: int) -> dict[str, Any] | None:
        doc = await self.db[Collections.PREMIUM_USERS].find_one({"user_id": user_id})
        if not doc:
            return None
        expires = ensure_utc(doc.get("expires_at"))
        if not doc.get("active") or expires is None or expires <= utc_now():
            return None
        return doc

    async def grant_premium(
        self,
        *,
        user_id: int,
        duration_days: int,
        plan_id: str,
        daily_search_limit: int,
        granted_by: int,
        reset_usage: bool = True,
    ) -> dict[str, Any]:
        now = utc_now()
        existing = await self.get_premium(user_id)
        base_time = ensure_utc(existing["expires_at"]) if existing and ensure_utc(existing.get("expires_at")) and ensure_utc(existing["expires_at"]) > now else now
        new_expiry = base_time + timedelta(days=duration_days)
        doc = await self.db[Collections.PREMIUM_USERS].find_one_and_update(
            {"user_id": user_id},
            {
                "$set": {
                    "user_id": user_id,
                    "plan_id": plan_id,
                    "active": True,
                    "daily_search_limit": daily_search_limit,
                    "expires_at": new_expiry,
                    "granted_by": granted_by,
                    "reminder_sent": False,
                    "updated_at": now,
                },
                "$setOnInsert": {"started_at": now},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        if reset_usage:
            await self.reset_daily_usage(int(user_id), date_key=today_key(now))
        return doc or {}

    async def revoke_premium(self, user_id: int) -> bool:
        result = await self.db[Collections.PREMIUM_USERS].update_one(
            {"user_id": user_id},
            {"$set": {"active": False, "updated_at": utc_now()}},
        )
        return result.matched_count > 0

    async def expire_due_premiums(self) -> list[int]:
        now = utc_now()
        due = await self.db[Collections.PREMIUM_USERS].find(
            {"active": True, "expires_at": {"$lte": now}},
            {"user_id": 1},
        ).to_list(length=500)
        if not due:
            return []
        ids = [int(d["user_id"]) for d in due]
        await self.db[Collections.PREMIUM_USERS].update_many(
            {"user_id": {"$in": ids}},
            {"$set": {"active": False, "expired_at": now}},
        )
        return ids

    async def find_expiring_soon(self, within_hours: int = 48) -> list[dict[str, Any]]:
        now = utc_now()
        cutoff = now + timedelta(hours=within_hours)
        return await self.db[Collections.PREMIUM_USERS].find(
            {
                "active": True,
                "reminder_sent": {"$ne": True},
                "expires_at": {"$gt": now, "$lte": cutoff},
            }
        ).to_list(length=200)

    async def mark_reminder_sent(self, user_id: int) -> None:
        await self.db[Collections.PREMIUM_USERS].update_one(
            {"user_id": user_id},
            {"$set": {"reminder_sent": True}},
        )

    # ---------- PAYMENTS ----------

    async def create_payment_request(
        self,
        *,
        user_id: int,
        plan_id: str,
        duration_days: int,
        amount: int,
        currency: str,
        reference_id: str = "",
        proof_file_id: str = "",
        payment_type: str = "premium",
        topup_searches: int = 0,
        lucky_bonus: int = 0,
        discount_percent: int = 0,
        status_chat_id: int = 0,
        status_message_id: int = 0,
    ) -> dict[str, Any]:
        payment_id = f"PAY-{uuid.uuid4().hex[:10].upper()}"
        clean_ref = str(reference_id or "").strip()
        doc = {
            "payment_id": payment_id,
            "user_id": user_id,
            "plan_id": plan_id,
            "payment_type": str(payment_type or "premium"),
            "topup_searches": max(0, int(topup_searches or 0)),
            "lucky_bonus": max(0, int(lucky_bonus or 0)),
            "discount_percent": max(0, int(discount_percent or 0)),
            "duration_days": duration_days,
            "amount": amount,
            "currency": currency,
            "reference_id": clean_ref,
            "utr": clean_ref,
            "proof_file_id": proof_file_id,
            "status_chat_id": int(status_chat_id or 0),
            "status_message_id": int(status_message_id or 0),
            "status": "pending",
            "reviewed_by": None,
            "review_note": "",
            "created_at": utc_now(),
            "updated_at": utc_now(),
        }
        await self.db[Collections.PAYMENTS].insert_one(doc)
        return doc

    async def get_payment(self, payment_id: str) -> dict[str, Any] | None:
        return await self.db[Collections.PAYMENTS].find_one({"payment_id": payment_id})

    async def list_payments(self, status: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        query = {"status": status} if status else {}
        return await self.db[Collections.PAYMENTS].find(query).sort("created_at", DESCENDING).limit(limit).to_list(length=limit)

    async def update_payment_tracker(
        self,
        *,
        payment_id: str,
        status_chat_id: int,
        status_message_id: int,
    ) -> None:
        """Persist user progress tracker message coordinates for Stage 3 finalize."""
        await self.db[Collections.PAYMENTS].update_one(
            {"payment_id": payment_id},
            {
                "$set": {
                    "status_chat_id": int(status_chat_id or 0),
                    "status_message_id": int(status_message_id or 0),
                    "updated_at": utc_now(),
                }
            },
        )

    async def update_payment_utr(
        self,
        *,
        payment_id: str,
        user_id: int,
        reference_id: str,
    ) -> dict[str, Any] | None:
        """Attach an optional UTR number to a user's pending payment record."""
        clean_ref = str(reference_id or "").strip()
        return await self.db[Collections.PAYMENTS].find_one_and_update(
            {
                "payment_id": payment_id,
                "user_id": int(user_id),
                "status": "pending",
            },
            {
                "$set": {
                    "reference_id": clean_ref,
                    "utr": clean_ref,
                    "updated_at": utc_now(),
                }
            },
            return_document=ReturnDocument.AFTER,
        )

    async def get_latest_pending_payment_without_utr(self, user_id: int) -> dict[str, Any] | None:
        """Return the user's most recent pending payment with no UTR yet."""
        return await self.db[Collections.PAYMENTS].find_one(
            {
                "user_id": int(user_id),
                "status": "pending",
                "$or": [{"reference_id": ""}, {"reference_id": None}, {"utr": ""}],
            },
            sort=[("created_at", DESCENDING)],
        )

    async def update_payment_status(
        self,
        *,
        payment_id: str,
        new_status: str,
        reviewed_by: int,
        review_note: str = "",
    ) -> dict[str, Any] | None:
        return await self.db[Collections.PAYMENTS].find_one_and_update(
            {"payment_id": payment_id, "status": "pending"},
            {
                "$set": {
                    "status": new_status,
                    "reviewed_by": reviewed_by,
                    "review_note": review_note[:300],
                    "reviewed_at": utc_now(),
                    "updated_at": utc_now(),
                }
            },
            return_document=ReturnDocument.AFTER,
        )

    # ---------- BOT SETTINGS ----------

    async def get_setting(self, key: str, default: Any = None) -> Any:
        doc = await self.db[Collections.BOT_SETTINGS].find_one({"key": key})
        return doc.get("value", default) if doc else default

    async def set_setting(self, key: str, value: Any) -> None:
        await self.db[Collections.BOT_SETTINGS].update_one(
            {"key": key},
            {"$set": {"key": key, "value": value, "updated_at": utc_now()}},
            upsert=True,
        )

    async def update_setting_field(self, key: str, field: str, value: Any) -> None:
        await self.db[Collections.BOT_SETTINGS].update_one(
            {"key": key},
            {"$set": {f"value.{field}": value, "updated_at": utc_now()}},
            upsert=True,
        )

    # ---------- SEARCH HISTORY ----------

    async def record_search(self, user_id: int, query: str, results_count: int) -> None:
        now = utc_now()
        await self.db[Collections.SEARCH_HISTORY].insert_one(
            {
                "user_id": user_id,
                "query": query[:120],
                "results_count": int(results_count),
                "day_key": today_key(now),
                "month_key": month_key(now),
                "created_at": now,
            }
        )

    async def get_user_history(self, user_id: int, limit: int = 15) -> list[dict[str, Any]]:
        return (
            await self.db[Collections.SEARCH_HISTORY]
            .find({"user_id": user_id})
            .sort("created_at", DESCENDING)
            .limit(limit)
            .to_list(length=limit)
        )

    async def clear_user_history(self, user_id: int) -> int:
        res = await self.db[Collections.SEARCH_HISTORY].delete_many({"user_id": user_id})
        return int(res.deleted_count)

    # ---------- BROADCASTS ----------

    async def create_broadcast(self, admin_id: int, mode: str, total_targets: int) -> dict[str, Any]:
        doc = {
            "broadcast_id": f"BC-{uuid.uuid4().hex[:8].upper()}",
            "admin_id": admin_id,
            "mode": mode,
            "total_targets": total_targets,
            "sent": 0,
            "failed": 0,
            "blocked": 0,
            "status": "running",
            "created_at": utc_now(),
        }
        await self.db[Collections.BROADCASTS].insert_one(doc)
        return doc

    async def finish_broadcast(self, broadcast_id: str, sent: int, failed: int, blocked: int) -> None:
        await self.db[Collections.BROADCASTS].update_one(
            {"broadcast_id": broadcast_id},
            {
                "$set": {
                    "sent": sent,
                    "failed": failed,
                    "blocked": blocked,
                    "status": "completed",
                    "completed_at": utc_now(),
                }
            },
        )

    # ---------- ACTIVITY LOGS ----------

    async def log_activity(
        self,
        event_type: str,
        message: str,
        *,
        level: str = "INFO",
        actor_id: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        await self.db[Collections.ACTIVITY_LOGS].insert_one(
            {
                "event_type": event_type,
                "level": level.upper(),
                "message": message[:500],
                "actor_id": actor_id,
                "metadata": metadata or {},
                "created_at": utc_now(),
            }
        )

    async def list_activity_logs(self, *, level: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        query = {"level": level.upper()} if level else {}
        return (
            await self.db[Collections.ACTIVITY_LOGS]
            .find(query)
            .sort("created_at", DESCENDING)
            .limit(limit)
            .to_list(length=limit)
        )

    # ---------- INDEXING JOBS ----------

    async def create_indexing_job(self, channel_id: int, started_by: int, mode: str = "bulk") -> dict[str, Any]:
        doc = {
            "job_id": f"IDX-{uuid.uuid4().hex[:8].upper()}",
            "channel_id": channel_id,
            "started_by": started_by,
            "mode": mode,
            "status": "running",
            "processed": 0,
            "inserted": 0,
            "duplicates": 0,
            "failed": 0,
            "failed_message_ids": [],
            "started_at": utc_now(),
            "updated_at": utc_now(),
        }
        await self.db[Collections.INDEXING_JOBS].insert_one(doc)
        return doc

    async def update_indexing_job(self, job_id: str, **fields: Any) -> None:
        fields["updated_at"] = utc_now()
        await self.db[Collections.INDEXING_JOBS].update_one({"job_id": job_id}, {"$set": fields})

    async def list_indexing_jobs(self, limit: int = 10) -> list[dict[str, Any]]:
        return (
            await self.db[Collections.INDEXING_JOBS]
            .find()
            .sort("started_at", DESCENDING)
            .limit(limit)
            .to_list(length=limit)
        )

    # ---------- PENDING DELETES (AUTO-DELETE TIMER) ----------

    async def schedule_pending_delete(
        self,
        *,
        chat_id: int,
        message_id: int,
        delete_at: datetime,
    ) -> None:
        """Persist a scheduled auto-delete entry so timers survive restarts."""
        now = utc_now()
        await self.db[Collections.PENDING_DELETES].update_one(
            {"chat_id": int(chat_id), "message_id": int(message_id)},
            {
                "$set": {
                    "chat_id": int(chat_id),
                    "message_id": int(message_id),
                    "delete_at": ensure_utc(delete_at),
                    "updated_at": now,
                },
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
        )

    async def list_due_pending_deletes(
        self,
        *,
        now: datetime | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        cutoff = ensure_utc(now) or utc_now()
        return (
            await self.db[Collections.PENDING_DELETES]
            .find({"delete_at": {"$lte": cutoff}})
            .sort("delete_at", 1)
            .limit(limit)
            .to_list(length=limit)
        )

    async def remove_pending_delete(self, chat_id: int, message_id: int) -> None:
        await self.db[Collections.PENDING_DELETES].delete_one(
            {"chat_id": int(chat_id), "message_id": int(message_id)}
        )

    # ---------- MOVIE REQUESTS ----------

    async def find_recent_movie_request(
        self,
        *,
        user_id: int,
        normalized_query: str,
        within_hours: int = 24,
    ) -> dict[str, Any] | None:
        cutoff = utc_now() - timedelta(hours=max(1, within_hours))
        return await self.db[Collections.MOVIE_REQUESTS].find_one(
            {
                "user_id": int(user_id),
                "normalized_query": normalized_query,
                "created_at": {"$gte": cutoff},
            }
        )

    async def create_movie_request(
        self,
        *,
        user_id: int,
        full_name: str,
        username: str,
        query: str,
        normalized_query: str,
        tmdb_id: int = 0,
    ) -> dict[str, Any]:
        req_id = f"REQ-{uuid.uuid4().hex[:8].upper()}"
        now = utc_now()
        doc = {
            "request_id": req_id,
            "user_id": int(user_id),
            "full_name": (full_name or "User")[:100],
            "username": (username or "").lstrip("@")[:64],
            "query": (query or "")[:120],
            "normalized_query": normalized_query[:120],
            "tmdb_id": int(tmdb_id or 0),
            "status": "pending",
            "reviewed_by": None,
            "created_at": now,
            "updated_at": now,
        }
        await self.db[Collections.MOVIE_REQUESTS].insert_one(doc)
        return doc

    async def get_movie_request(self, request_id: str) -> dict[str, Any] | None:
        return await self.db[Collections.MOVIE_REQUESTS].find_one({"request_id": request_id})

    async def update_movie_request_status(
        self,
        request_id: str,
        *,
        status: str,
        reviewed_by: int,
    ) -> dict[str, Any] | None:
        return await self.db[Collections.MOVIE_REQUESTS].find_one_and_update(
            {"request_id": request_id},
            {
                "$set": {
                    "status": status,
                    "reviewed_by": int(reviewed_by),
                    "updated_at": utc_now(),
                }
            },
            return_document=ReturnDocument.AFTER,
        )

    # ---------- UPDATE CHANNEL AUTO-POSTS ----------

    async def has_recent_update_post(
        self,
        normalized_title: str,
        *,
        within_hours: int = 24,
    ) -> bool:
        cutoff = utc_now() - timedelta(hours=max(1, within_hours))
        doc = await self.db[Collections.UPDATE_CHANNEL_POSTS].find_one(
            {
                "normalized_title": normalized_title,
                "posted_at": {"$gte": cutoff},
            },
            {"_id": 1},
        )
        return doc is not None

    async def record_update_post(
        self,
        *,
        normalized_title: str,
        query_token: str,
        title: str,
        query: str,
        channel_message_id: int = 0,
        movie_key: str = "",
        channel_id: int | str = 0,
        is_photo: bool = True,
        available_qualities: list[str] | None = None,
        available_languages: list[str] | None = None,
        rating: float = 0.0,
        genres: list[str] | None = None,
    ) -> dict[str, Any]:
        now = utc_now()
        doc: dict[str, Any] = {
            "normalized_title": normalized_title[:120],
            "query_token": query_token[:32],
            "title": title[:120],
            "query": query[:120],
            "channel_message_id": int(channel_message_id or 0),
            "message_id": int(channel_message_id or 0),
            "posted_at": now,
            "updated_at": now,
        }
        if movie_key:
            doc["movie_key"] = movie_key[:58]
        if channel_id:
            doc["channel_id"] = channel_id
        doc["is_photo"] = bool(is_photo)
        if available_qualities is not None:
            doc["available_qualities"] = list(available_qualities)
        if available_languages is not None:
            doc["available_languages"] = list(available_languages)
        if rating:
            doc["rating"] = float(rating)
        if genres is not None:
            doc["genres"] = list(genres)
        await self.db[Collections.UPDATE_CHANNEL_POSTS].update_one(
            {"query_token": doc["query_token"]},
            {"$set": doc},
            upsert=True,
        )
        return doc

    async def get_update_post_by_token(self, query_token: str) -> dict[str, Any] | None:
        return await self.db[Collections.UPDATE_CHANNEL_POSTS].find_one({"query_token": query_token})

    async def get_update_post_by_movie_key(self, movie_key: str) -> dict[str, Any] | None:
        clean = (movie_key or "").strip().lower()
        if not clean:
            return None
        return await self.db[Collections.UPDATE_CHANNEL_POSTS].find_one({"movie_key": clean})

    async def upsert_update_channel_post(
        self,
        *,
        movie_key: str,
        channel_id: int | str,
        message_id: int,
        title: str,
        normalized_title: str,
        query: str,
        query_token: str,
        available_qualities: list[str],
        available_languages: list[str],
        year: int | None = None,
        is_photo: bool = True,
        rating: float = 0.0,
        genres: list[str] | None = None,
    ) -> dict[str, Any]:
        now = utc_now()
        clean_key = movie_key.strip().lower()[:58]
        doc: dict[str, Any] = {
            "movie_key": clean_key,
            "channel_id": channel_id,
            "message_id": int(message_id or 0),
            "channel_message_id": int(message_id or 0),
            "title": title[:120],
            "normalized_title": normalized_title[:120],
            "query": query[:120],
            "query_token": query_token[:32],
            "available_qualities": list(available_qualities),
            "available_languages": list(available_languages),
            "year": int(year) if year else None,
            "is_photo": bool(is_photo),
            "rating": float(rating or 0.0),
            "genres": list(genres or []),
            "updated_at": now,
        }
        await self.db[Collections.UPDATE_CHANNEL_POSTS].update_one(
            {"movie_key": clean_key},
            {"$set": doc, "$setOnInsert": {"posted_at": now}},
            upsert=True,
        )
        return doc

    # ---------- STATS ----------

    async def collect_dashboard_counts(self) -> dict[str, int]:
        now = utc_now()
        active_since = now - timedelta(days=7)
        day = today_key(now)
        month = month_key(now)

        total_users = await self.db[Collections.USERS].count_documents({})
        active_users = await self.db[Collections.USERS].count_documents({"last_active_at": {"$gte": active_since}})
        banned_users = await self.db[Collections.USERS].count_documents(
            {"$or": [{"is_banned": True}, {"is_blocked": True}]}
        )
        premium_users = await self.db[Collections.PREMIUM_USERS].count_documents(
            {"active": True, "expires_at": {"$gt": now}}
        )
        total_movies = await self.db[Collections.MOVIES].count_documents({})
        total_files = await self.db[Collections.FILES].count_documents({})
        total_channels = await self.db[Collections.CHANNELS].count_documents({"enabled": True})
        pending_payments = await self.db[Collections.PAYMENTS].count_documents({"status": "pending"})
        daily_searches = await self.db[Collections.SEARCH_HISTORY].count_documents({"day_key": day})
        monthly_searches = await self.db[Collections.SEARCH_HISTORY].count_documents({"month_key": month})

        return {
            "total_users": total_users,
            "active_users": active_users,
            "banned_users": banned_users,
            "premium_users": premium_users,
            "total_movies": total_movies,
            "total_files": total_files,
            "total_channels": total_channels,
            "pending_payments": pending_payments,
            "daily_searches": daily_searches,
            "monthly_searches": monthly_searches,
        }

    # ---------- REFERRAL SYSTEM (INVITE & EARN) ----------

    async def set_referred_by(self, user_id: int, referrer_id: int) -> bool:
        """Attach referrer_id strictly once to a brand-new user (blocks self/existing referrals)."""
        uid = int(user_id or 0)
        ref = int(referrer_id or 0)
        if uid <= 0 or ref <= 0 or uid == ref:
            return False
        now = utc_now()
        result = await self.db[Collections.USERS].update_one(
            {
                "user_id": uid,
                "referred_by": {"$in": [None, 0]},
                "referral_rewarded": {"$ne": True},
                "total_searches": {"$in": [None, 0]},
            },
            {"$set": {"referred_by": ref, "referred_at": now}},
        )
        return bool(getattr(result, "modified_count", 0))

    async def claim_referral_reward(
        self,
        referred_user_id: int,
        *,
        reward_searches: int = 2,
    ) -> dict[str, Any] | None:
        """Atomically award the referrer once when the invited user finishes their first search."""
        uid = int(referred_user_id or 0)
        reward = max(1, int(reward_searches or 2))
        if uid <= 0:
            return None
        now = utc_now()
        claimed = await self.db[Collections.USERS].find_one_and_update(
            {
                "user_id": uid,
                "referred_by": {"$gt": 0},
                "referral_rewarded": {"$ne": True},
            },
            {"$set": {"referral_rewarded": True, "referral_rewarded_at": now}},
            return_document=ReturnDocument.BEFORE,
        )
        if not claimed:
            return None
        referrer_id = int(claimed.get("referred_by") or 0)
        if referrer_id <= 0 or referrer_id == uid:
            return None
        updated_ref = await self.db[Collections.USERS].find_one_and_update(
            {"user_id": referrer_id},
            {
                "$inc": {
                    "extra_searches": reward,
                    "referral_count": 1,
                    "referral_earned_searches": reward,
                },
                "$set": {"last_active_at": now},
                "$setOnInsert": {
                    "user_id": referrer_id,
                    "first_name": "User",
                    "last_name": "",
                    "username": "",
                    "language": "en",
                    "is_banned": False,
                    "ban_reason": "",
                    "daily_searches": 0,
                    "daily_search_date": today_key(now),
                    "total_searches": 0,
                    "joined_at": now,
                },
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return {
            "referrer_id": referrer_id,
            "referred_user_id": uid,
            "reward_searches": reward,
            "extra_searches": int((updated_ref or {}).get("extra_searches", 0) or 0),
            "referral_count": int((updated_ref or {}).get("referral_count", 0) or 0),
            "referral_earned_searches": int((updated_ref or {}).get("referral_earned_searches", 0) or 0),
        }

    async def get_referral_stats(self, user_id: int) -> dict[str, int]:
        doc = await self.db[Collections.USERS].find_one(
            {"user_id": int(user_id)},
            {"referral_count": 1, "referral_earned_searches": 1, "extra_searches": 1},
        )
        return {
            "referral_count": int((doc or {}).get("referral_count", 0) or 0),
            "referral_earned_searches": int((doc or {}).get("referral_earned_searches", 0) or 0),
            "extra_searches": int((doc or {}).get("extra_searches", 0) or 0),
        }

    # ---------- DAILY STREAK / CHECK-IN REWARD ----------

    async def get_streak_info(self, user_id: int, *, now: datetime | None = None) -> dict[str, Any]:
        current = ensure_utc(now) or utc_now()
        today = today_key(current)
        doc = await self.db[Collections.USERS].find_one(
            {"user_id": int(user_id)},
            {"streak_count": 1, "last_claim_date": 1, "extra_searches": 1},
        )
        last_date = str((doc or {}).get("last_claim_date") or "")
        return {
            "streak_count": int((doc or {}).get("streak_count", 0) or 0),
            "last_claim_date": last_date,
            "claimed_today": last_date == today,
            "extra_searches": int((doc or {}).get("extra_searches", 0) or 0),
        }

    async def claim_daily_streak(
        self,
        user_id: int,
        *,
        target_days: int = 7,
        reward_searches: int = 2,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """Atomically record a daily IST check-in; reward bonus searches on a full streak."""
        uid = int(user_id)
        target = max(1, int(target_days or 7))
        reward = max(1, int(reward_searches or 2))
        current = ensure_utc(now) or utc_now()
        today = today_key(current)
        yesterday = today_key(current - timedelta(days=1))

        existing = await self.db[Collections.USERS].find_one(
            {"user_id": uid},
            {"streak_count": 1, "last_claim_date": 1, "extra_searches": 1},
        )
        last_date = str((existing or {}).get("last_claim_date") or "")
        prev_streak = int((existing or {}).get("streak_count", 0) or 0)

        if last_date == today:
            return {
                "claimed": False,
                "already_claimed": True,
                "streak_count": prev_streak,
                "display_streak": prev_streak or target,
                "target_days": target,
                "completed_streak": False,
                "reward_searches": 0,
                "extra_searches": int((existing or {}).get("extra_searches", 0) or 0),
            }

        new_streak = (prev_streak + 1) if last_date == yesterday else 1
        completed = new_streak >= target
        stored_streak = 0 if completed else new_streak
        update_doc: dict[str, Any] = {
            "$set": {
                "last_claim_date": today,
                "streak_count": stored_streak,
                "last_active_at": current,
            },
            "$setOnInsert": {
                "user_id": uid,
                "first_name": "User",
                "last_name": "",
                "username": "",
                "language": "en",
                "is_banned": False,
                "ban_reason": "",
                "daily_searches": 0,
                "daily_search_date": today,
                "total_searches": 0,
                "joined_at": current,
            },
        }
        if completed:
            update_doc["$inc"] = {"extra_searches": reward}

        updated = await self.db[Collections.USERS].find_one_and_update(
            {"user_id": uid, "last_claim_date": {"$ne": today}},
            update_doc,
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        if not updated:
            return {
                "claimed": False,
                "already_claimed": True,
                "streak_count": prev_streak,
                "display_streak": prev_streak,
                "target_days": target,
                "completed_streak": False,
                "reward_searches": 0,
                "extra_searches": int((existing or {}).get("extra_searches", 0) or 0),
            }

        return {
            "claimed": True,
            "already_claimed": False,
            "streak_count": stored_streak,
            "display_streak": new_streak,
            "target_days": target,
            "completed_streak": completed,
            "reward_searches": reward if completed else 0,
            "extra_searches": int(updated.get("extra_searches", 0) or 0),
        }

    # ---------- PROMO / REDEEM CODES ----------

    async def create_promo_code(
        self,
        *,
        code: str,
        reward_type: str,
        reward_value: int,
        max_uses: int,
        expiry_days: int,
        created_by: int,
    ) -> dict[str, Any]:
        norm_code = (code or "").strip().upper()
        rtype = (reward_type or "").strip().lower()
        if rtype in ("topup", "search", "searches", "extra"):
            canonical_type = "searches"
        elif rtype in ("premium", "day", "days", "plan"):
            canonical_type = "premium"
        else:
            raise ValueError("TYPE must be 'searches' or 'premium'.")
        if (
            not norm_code
            or len(norm_code) < 3
            or len(norm_code) > 32
            or not norm_code.replace("_", "").replace("-", "").isalnum()
        ):
            raise ValueError("CODE must be 3-32 letters/numbers (optional - or _).")
        val = int(reward_value)
        muses = int(max_uses)
        exp_days = int(expiry_days)
        if val <= 0 or muses <= 0 or exp_days <= 0:
            raise ValueError("VALUE, MAX_USES, and EXPIRY_DAYS must all be positive integers.")

        now = utc_now()
        doc = {
            "code": norm_code,
            "reward_type": canonical_type,
            "reward_value": val,
            "max_uses": muses,
            "uses_count": 0,
            "redeemed_by": [],
            "expires_at": now + timedelta(days=exp_days),
            "active": True,
            "created_by": int(created_by),
            "created_at": now,
        }
        await self.db[Collections.PROMO_CODES].insert_one(doc)
        return doc

    async def get_promo_code(self, code: str) -> dict[str, Any] | None:
        norm_code = (code or "").strip().upper()
        if not norm_code:
            return None
        return await self.db[Collections.PROMO_CODES].find_one({"code": norm_code})

    async def redeem_promo_code(
        self,
        *,
        user_id: int,
        code: str,
        default_premium_limit: int = 250,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """Atomically validate and redeem a promo code once per user within max_uses & expiry."""
        uid = int(user_id)
        norm_code = (code or "").strip().upper()
        current = ensure_utc(now) or utc_now()

        existing = await self.get_promo_code(norm_code)
        if not existing or not existing.get("active", True):
            return {"ok": False, "reason": "invalid"}
        exp = ensure_utc(existing.get("expires_at"))
        if exp is None or exp <= current:
            return {"ok": False, "reason": "expired"}
        redeemed_list = [int(x) for x in (existing.get("redeemed_by") or [])]
        if uid in redeemed_list:
            return {"ok": False, "reason": "already_redeemed"}
        if int(existing.get("uses_count", 0) or 0) >= int(existing.get("max_uses", 0) or 0):
            return {"ok": False, "reason": "max_uses"}

        updated = await self.db[Collections.PROMO_CODES].find_one_and_update(
            {
                "code": norm_code,
                "active": True,
                "expires_at": {"$gt": current},
                "redeemed_by": {"$ne": uid},
                "$expr": {"$lt": ["$uses_count", "$max_uses"]},
            },
            {
                "$inc": {"uses_count": 1},
                "$addToSet": {"redeemed_by": uid},
            },
            return_document=ReturnDocument.AFTER,
        )
        if not updated:
            return {"ok": False, "reason": "unavailable"}

        rtype = str(updated.get("reward_type") or "searches")
        rval = int(updated.get("reward_value") or 0)
        if rtype == "premium":
            prem_doc = await self.grant_premium(
                user_id=uid,
                duration_days=rval,
                plan_id=f"promo_{norm_code}",
                daily_search_limit=max(1, int(default_premium_limit or 250)),
                granted_by=0,
            )
            return {
                "ok": True,
                "code": norm_code,
                "reward_type": "premium",
                "reward_value": rval,
                "expires_at": prem_doc.get("expires_at"),
            }

        new_balance = await self.add_extra_searches(uid, rval)
        return {
            "ok": True,
            "code": norm_code,
            "reward_type": "searches",
            "reward_value": rval,
            "extra_searches": int(new_balance),
        }

    # ---------- FREE TRIAL CONFIG & USER TRIALS ----------

    async def get_free_trial_config(self) -> dict[str, Any]:
        """Return normalized Free Trial settings persisted in bot_settings."""
        raw = await self.get_setting("free_trial_config", {}) or {}
        if not isinstance(raw, dict):
            raw = {}
        unit = str(raw.get("unit") or "days").strip().lower()
        if unit not in ("minutes", "hours", "days"):
            unit = "days"
        try:
            value = max(0, int(raw.get("value") or 0))
        except (TypeError, ValueError):
            value = 0
        unit_mult = {"minutes": 60, "hours": 3600, "days": 86400}[unit]
        duration_seconds = value * unit_mult
        try:
            daily_limit = max(0, int(raw.get("daily_search_limit") or raw.get("daily_limit") or 0))
        except (TypeError, ValueError):
            daily_limit = 0
        enabled = bool(raw.get("enabled", False)) and duration_seconds > 0
        return {
            "enabled": enabled,
            "unit": unit,
            "value": value,
            "duration_seconds": duration_seconds,
            "daily_limit": daily_limit,
            "daily_search_limit": daily_limit,
        }

    async def set_free_trial_config(
        self,
        *,
        enabled: bool,
        unit: str = "days",
        value: int = 0,
        daily_limit: int = 0,
    ) -> dict[str, Any]:
        """Persist Free Trial configuration in MongoDB bot_settings."""
        norm_unit = str(unit or "days").strip().lower()
        if norm_unit not in ("minutes", "hours", "days"):
            norm_unit = "days"
        norm_value = max(0, int(value))
        unit_mult = {"minutes": 60, "hours": 3600, "days": 86400}[norm_unit]
        duration_seconds = norm_value * unit_mult
        norm_limit = max(0, int(daily_limit))
        norm_enabled = bool(enabled) and duration_seconds > 0
        payload = {
            "enabled": norm_enabled,
            "unit": norm_unit,
            "value": norm_value,
            "duration_seconds": duration_seconds,
            "daily_limit": norm_limit,
            "daily_search_limit": norm_limit,
            "updated_at": utc_now(),
        }
        await self.set_setting("free_trial_config", payload)
        return {
            "enabled": norm_enabled,
            "unit": norm_unit,
            "value": norm_value,
            "duration_seconds": duration_seconds,
            "daily_limit": norm_limit,
            "daily_search_limit": norm_limit,
        }

    async def get_user_trial(self, user_id: int) -> dict[str, Any] | None:
        """Return trial tracking fields for a user from MongoDB users collection."""
        uid = int(user_id)
        doc = await self.db[Collections.USERS].find_one(
            {"user_id": uid},
            {
                "user_id": 1,
                "trial_active": 1,
                "trial_used": 1,
                "trial_started_at": 1,
                "trial_expires_at": 1,
                "trial_daily_limit": 1,
                "daily_search_limit": 1,
                "custom_daily_limit": 1,
            },
        )
        if not doc:
            return None
        resolved_limit = int(
            doc.get("daily_search_limit")
            or doc.get("custom_daily_limit")
            or doc.get("trial_daily_limit")
            or 0
        )
        return {
            "user_id": uid,
            "trial_active": bool(doc.get("trial_active", False)),
            "trial_used": bool(doc.get("trial_used", False)),
            "trial_started_at": doc.get("trial_started_at"),
            "trial_expires_at": doc.get("trial_expires_at"),
            "trial_daily_limit": resolved_limit,
            "daily_search_limit": resolved_limit,
        }

    async def grant_free_trial(
        self,
        user_id: int,
        *,
        duration_seconds: int,
        daily_limit: int,
    ) -> dict[str, Any]:
        """Atomically grant a one-time Free Trial to an eligible user."""
        uid = int(user_id)
        dur = max(1, int(duration_seconds))
        limit = max(1, int(daily_limit))
        now = utc_now()
        expires_at = now + timedelta(seconds=dur)
        doc = await self.db[Collections.USERS].find_one_and_update(
            {"user_id": uid, "trial_used": {"$ne": True}},
            {
                "$set": {
                    "trial_active": True,
                    "trial_used": True,
                    "trial_started_at": now,
                    "trial_expires_at": expires_at,
                    "trial_daily_limit": limit,
                    "daily_search_limit": limit,
                    "updated_at": now,
                },
                "$setOnInsert": {
                    "user_id": uid,
                    "language": "en",
                    "blocked": False,
                    "created_at": now,
                },
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return doc or {}

    async def expire_user_trial(self, user_id: int) -> None:
        """Mark an expired user trial inactive without clearing trial_used."""
        await self.db[Collections.USERS].update_one(
            {"user_id": int(user_id)},
            {"$set": {"trial_active": False, "updated_at": utc_now()}},
        )

    async def is_vip_user(self, user_id: int) -> bool:
        """Return whether a user currently holds VIP status (defaults False)."""
        doc = await self.db[Collections.USERS].find_one(
            {"user_id": int(user_id)},
            {"is_vip": 1},
        )
        return bool(doc.get("is_vip", False)) if isinstance(doc, dict) else False

    async def set_user_vip(self, user_id: int, is_vip: bool) -> bool:
        """Enable or disable VIP status on a user document."""
        uid = int(user_id)
        now = utc_now()
        res = await self.db[Collections.USERS].update_one(
            {"user_id": uid},
            {
                "$set": {"is_vip": bool(is_vip), "updated_at": now},
                "$setOnInsert": {
                    "user_id": uid,
                    "first_name": "User",
                    "last_name": "",
                    "username": "",
                    "language": "en",
                    "is_banned": False,
                    "ban_reason": "",
                    "daily_searches": 0,
                    "daily_search_date": today_key(now),
                    "total_searches": 0,
                    "extra_searches": 0,
                    "joined_at": now,
                },
            },
            upsert=True,
        )
        return bool(res.matched_count or res.upserted_id is not None)

    async def reset_user_credits(self, user_id: int, date_key: str | None = None) -> None:
        """Reset bonus/redeem/top-up credits and today's daily usage counter to 0."""
        uid = int(user_id)
        now = utc_now()
        await self.db[Collections.USERS].update_one(
            {"user_id": uid},
            {
                "$set": {
                    "extra_searches": 0,
                    "bonus_credits": 0,
                    "updated_at": now,
                }
            },
        )
        await self.reset_daily_usage(uid, date_key=date_key)

    async def remove_user_trial(self, user_id: int) -> bool:
        """Cancel an active free trial and clear its trial credit limits."""
        uid = int(user_id)
        now = utc_now()
        res = await self.db[Collections.USERS].update_one(
            {"user_id": uid},
            {
                "$set": {
                    "trial_active": False,
                    "trial_expires_at": None,
                    "trial_daily_limit": 0,
                    "daily_search_limit": 0,
                    "updated_at": now,
                }
            },
        )
        return bool(res.matched_count > 0)

    async def get_user_protect_content(self, user_id: int) -> bool:
        """Return whether per-user protect_content is enabled (defaults False)."""
        doc = await self.db[Collections.USERS].find_one(
            {"user_id": int(user_id)},
            {"protect_content": 1},
        )
        return bool(doc.get("protect_content", False)) if isinstance(doc, dict) else False

    async def set_user_protect_content(self, user_id: int, enabled: bool) -> bool:
        """Enable or disable per-user protect_content on a single user document."""
        uid = int(user_id)
        now = utc_now()
        res = await self.db[Collections.USERS].update_one(
            {"user_id": uid},
            {
                "$set": {"protect_content": bool(enabled), "updated_at": now},
                "$setOnInsert": {
                    "user_id": uid,
                    "first_name": "User",
                    "last_name": "",
                    "username": "",
                    "language": "en",
                    "is_banned": False,
                    "ban_reason": "",
                    "daily_searches": 0,
                    "daily_search_date": today_key(now),
                    "total_searches": 0,
                    "extra_searches": 0,
                    "is_vip": False,
                    "joined_at": now,
                },
            },
            upsert=True,
        )
        return bool(res.matched_count or res.upserted_id is not None)

    async def get_bonus_credits(self, user_id: int) -> int:
        """Read persistent bonus credits balance from users.bonus_credits (floor 0)."""
        doc = await self.db[Collections.USERS].find_one(
            {"user_id": int(user_id)},
            {"bonus_credits": 1},
        )
        if not doc:
            return 0
        try:
            return max(0, int(doc.get("bonus_credits", 0) or 0))
        except (TypeError, ValueError):
            return 0

    async def try_consume_bonus_credit(self, user_id: int) -> tuple[bool, int]:
        """Atomically decrement users.bonus_credits by 1 if balance >= 1."""
        uid = int(user_id)
        now = utc_now()
        updated = await self.db[Collections.USERS].find_one_and_update(
            {"user_id": uid, "bonus_credits": {"$gte": 1}},
            {"$inc": {"bonus_credits": -1, "total_searches": 1}, "$set": {"last_active_at": now}},
            return_document=ReturnDocument.AFTER,
        )
        if updated is None:
            current = await self.get_bonus_credits(uid)
            return False, current
        return True, max(0, int(updated.get("bonus_credits", 0) or 0))

    async def adjust_user_bonus_credits(self, user_id: int, delta: int) -> int:
        """Adjust users.bonus_credits by delta (floor 0) and return the new balance."""
        uid = int(user_id)
        now = utc_now()
        doc = await self.db[Collections.USERS].find_one({"user_id": uid}, {"bonus_credits": 1})
        current = max(0, int((doc or {}).get("bonus_credits", 0) or 0))
        new_val = max(0, current + int(delta))
        await self.db[Collections.USERS].update_one(
            {"user_id": uid},
            {"$set": {"bonus_credits": new_val, "updated_at": now}},
            upsert=True,
        )
        return new_val

    async def adjust_premium_days(self, user_id: int, days_delta: int) -> dict[str, Any] | None:
        """Shift an active premium user's expiry date by days_delta. Returns None if no active premium."""
        uid = int(user_id)
        existing = await self.get_premium(uid)
        if not existing:
            return None
        current_exp = ensure_utc(existing.get("expires_at"))
        if current_exp is None:
            return None
        now = utc_now()
        new_exp = current_exp + timedelta(days=int(days_delta))
        still_active = new_exp > now
        doc = await self.db[Collections.PREMIUM_USERS].find_one_and_update(
            {"user_id": uid},
            {
                "$set": {
                    "expires_at": new_exp if still_active else now,
                    "active": still_active,
                    "updated_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        return doc or None

    async def set_user_stream_online(self, user_id: int, enabled: bool) -> bool:
        """Enable or disable online streaming for a single user."""
        uid = int(user_id)
        res = await self.db[Collections.USERS].update_one(
            {"user_id": uid},
            {"$set": {"stream_online_enabled": bool(enabled), "updated_at": utc_now()}},
            upsert=True,
        )
        return bool(res.matched_count or res.upserted_id is not None)

    async def is_user_stream_online_enabled(self, user_id: int) -> bool:
        """Return whether Watch Online is enabled for a user (defaults True)."""
        doc = await self.db[Collections.USERS].find_one(
            {"user_id": int(user_id)},
            {"stream_online_enabled": 1},
        )
        if not isinstance(doc, dict) or "stream_online_enabled" not in doc:
            return True
        return bool(doc.get("stream_online_enabled", True))

    async def set_user_search_mute(self, user_id: int, mute_until: datetime | None) -> bool:
        """Set or clear temporary search mute timestamp for a user."""
        uid = int(user_id)
        res = await self.db[Collections.USERS].update_one(
            {"user_id": uid},
            {"$set": {"search_mute_until": ensure_utc(mute_until) if mute_until else None, "updated_at": utc_now()}},
            upsert=True,
        )
        return bool(res.matched_count or res.upserted_id is not None)

    async def increment_user_warnings(self, user_id: int, max_warnings: int = 3) -> int:
        """Increment user's warning counter (capped at max_warnings) and return new count."""
        uid = int(user_id)
        doc = await self.db[Collections.USERS].find_one({"user_id": uid}, {"warnings": 1})
        current = max(0, int((doc or {}).get("warnings", 0) or 0))
        new_val = min(max_warnings, current + 1)
        await self.db[Collections.USERS].update_one(
            {"user_id": uid},
            {"$set": {"warnings": new_val, "updated_at": utc_now()}},
            upsert=True,
        )
        return new_val

    async def reset_user_warnings(self, user_id: int) -> bool:
        """Reset user's warning counter back to 0."""
        res = await self.db[Collections.USERS].update_one(
            {"user_id": int(user_id)},
            {"$set": {"warnings": 0, "updated_at": utc_now()}},
        )
        return bool(res.matched_count > 0)

    async def set_user_admin_note(self, user_id: int, note: str) -> bool:
        """Set or clear a private admin note (max 300 chars) on a user record."""
        clean = str(note or "").strip()[:300]
        res = await self.db[Collections.USERS].update_one(
            {"user_id": int(user_id)},
            {"$set": {"admin_note": clean, "updated_at": utc_now()}},
            upsert=True,
        )
        return bool(res.matched_count or res.upserted_id is not None)

    async def record_user_last_search(self, user_id: int, query: str) -> None:
        """Prepend query to users.last_searches (capped to latest 5 entries)."""
        clean = str(query or "").strip()[:80]
        if not clean:
            return
        await self.db[Collections.USERS].update_one(
            {"user_id": int(user_id)},
            {
                "$push": {
                    "last_searches": {
                        "$each": [clean],
                        "$position": 0,
                        "$slice": 5,
                    }
                },
                "$set": {"last_active_at": utc_now()},
            },
        )

    async def increment_user_files_received(self, user_id: int) -> None:
        """Increment users.total_files_received counter by 1."""
        await self.db[Collections.USERS].update_one(
            {"user_id": int(user_id)},
            {"$inc": {"total_files_received": 1}, "$set": {"last_active_at": utc_now()}},
        )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
