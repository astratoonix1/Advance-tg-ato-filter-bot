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
        if tokens:
            query["$and"] = [
                {
                    "$or": [
                        {"normalized_title": {"$regex": tok, "$options": "i"}},
                        {"file_name": {"$regex": tok, "$options": "i"}},
                        {"caption": {"$regex": tok, "$options": "i"}},
                    ]
                }
                for tok in tokens
            ]
        if quality:
            query["quality"] = quality
        if language:
            query["languages"] = {"$in": [language.lower()]}
        if year:
            query["year"] = year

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
        reference_id: str,
        proof_file_id: str = "",
        payment_type: str = "premium",
        topup_searches: int = 0,
    ) -> dict[str, Any]:
        payment_id = f"PAY-{uuid.uuid4().hex[:10].upper()}"
        doc = {
            "payment_id": payment_id,
            "user_id": user_id,
            "plan_id": plan_id,
            "payment_type": str(payment_type or "premium"),
            "topup_searches": max(0, int(topup_searches or 0)),
            "duration_days": duration_days,
            "amount": amount,
            "currency": currency,
            "reference_id": reference_id,
            "proof_file_id": proof_file_id,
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
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "normalized_title": normalized_title[:120],
            "query_token": query_token[:32],
            "title": title[:120],
            "query": query[:120],
            "channel_message_id": int(channel_message_id or 0),
            "posted_at": now,
        }
        await self.db[Collections.UPDATE_CHANNEL_POSTS].update_one(
            {"query_token": doc["query_token"]},
            {"$set": doc},
            upsert=True,
        )
        return doc

    async def get_update_post_by_token(self, query_token: str) -> dict[str, Any] | None:
        return await self.db[Collections.UPDATE_CHANNEL_POSTS].find_one({"query_token": query_token})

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

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
