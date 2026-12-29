# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Async MongoDB backup and restore utilities with SHA-256 integrity checks."""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
from pathlib import Path
from typing import Any

from bson import json_util
from motor.motor_asyncio import AsyncIOMotorDatabase

from database.collections import ALL_COLLECTIONS
from utils.security import safe_backup_path
from utils.time_utils import utc_now

logger = logging.getLogger(__name__)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class BackupManager:
    """Exports and restores MongoDB collections as verified gzip JSON archives."""

    def __init__(self, db: AsyncIOMotorDatabase, backup_dir: str = "backups") -> None:
        self._db = db
        self._backup_dir = Path(backup_dir)
        self._backup_dir.mkdir(parents=True, exist_ok=True)

    async def create_backup(self, *, collections: tuple[str, ...] = ALL_COLLECTIONS) -> dict[str, Any]:
        """Dump requested collections to a compressed archive with SHA-256 checksum."""
        timestamp = utc_now().strftime("%Y%m%d_%H%M%S")
        filename = f"raj_movie_backup_{timestamp}.json.gz"
        target = safe_backup_path(self._backup_dir, filename)

        payload: dict[str, list[Any]] = {}
        total_docs = 0

        for name in collections:
            docs = await self._db[name].find().to_list(length=None)
            payload[name] = docs
            total_docs += len(docs)

        envelope = {
            "meta": {
                "created_at": utc_now().isoformat(),
                "collections": list(collections),
                "total_documents": total_docs,
                "format_version": 1,
            },
            "data": payload,
        }
        raw_bytes = json_util.dumps(envelope).encode("utf-8")
        digest = hashlib.sha256(raw_bytes).hexdigest()

        with gzip.open(target, "wb") as fh:
            fh.write(raw_bytes)

        meta_path = target.with_suffix(target.suffix + ".sha256")
        meta_path.write_text(digest, encoding="utf-8")

        logger.info("Created backup %s (%d docs, %d bytes)", filename, total_docs, target.stat().st_size)
        return {
            "filename": filename,
            "path": str(target),
            "size_bytes": target.stat().st_size,
            "total_documents": total_docs,
            "sha256": digest,
        }

    def list_backups(self) -> list[dict[str, Any]]:
        """List available local backup archives sorted newest first."""
        files = sorted(self._backup_dir.glob("raj_movie_backup_*.json.gz"), reverse=True)
        return [
            {
                "filename": f.name,
                "size_bytes": f.stat().st_size,
            }
            for f in files
        ]

    async def restore_backup(self, filename: str, *, replace_existing: bool = False) -> dict[str, Any]:
        """Verify checksum (if present) and restore documents into MongoDB."""
        target = safe_backup_path(self._backup_dir, filename)
        if not target.is_file():
            raise FileNotFoundError(f"Backup archive not found: {filename}")

        with gzip.open(target, "rb") as fh:
            raw_bytes = fh.read()

        sha_file = target.with_suffix(target.suffix + ".sha256")
        if sha_file.is_file():
            expected = sha_file.read_text(encoding="utf-8").strip()
            actual = hashlib.sha256(raw_bytes).hexdigest()
            if actual != expected:
                raise ValueError("Backup checksum verification failed; aborting restore.")

        envelope = json.loads(raw_bytes.decode("utf-8"), object_hook=json_util.object_hook)
        data: dict[str, list[dict[str, Any]]] = envelope.get("data", {})

        restored_counts: dict[str, int] = {}
        for collection_name, docs in data.items():
            if collection_name not in ALL_COLLECTIONS:
                continue
            coll = self._db[collection_name]
            if replace_existing:
                await coll.delete_many({})
            inserted = 0
            for doc in docs:
                doc_id = doc.get("_id")
                if doc_id is not None:
                    await coll.replace_one({"_id": doc_id}, doc, upsert=True)
                else:
                    await coll.insert_one(doc)
                inserted += 1
            restored_counts[collection_name] = inserted

        logger.info("Restored backup %s: %s", filename, restored_counts)
        return {
            "filename": filename,
            "collections": restored_counts,
            "total_restored": sum(restored_counts.values()),
        }

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
