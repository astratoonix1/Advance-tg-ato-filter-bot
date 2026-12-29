# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Plain UTF-8 .json exporter for all saved MongoDB movie/file documents with 45 MB splitting."""

from __future__ import annotations

import base64
import json
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any

from utils.time_utils import utc_now

TELEGRAM_SAFE_SPLIT_BYTES = 45 * 1024 * 1024


def json_safe_value(value: Any) -> Any:
    """Recursively convert MongoDB ObjectId, datetime, bytes, and sets to JSON-safe values."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray)):
        return base64.b64encode(bytes(value)).decode("ascii")
    if isinstance(value, dict):
        return {str(k): json_safe_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe_value(item) for item in value]
    return str(value)


def build_export_payload(
    docs: list[dict[str, Any]],
    *,
    collection_name: str,
    exported_at: str | None = None,
) -> dict[str, Any]:
    """Wrap raw MongoDB documents in the standard plain .json export envelope."""
    safe_docs = [json_safe_value(doc) for doc in docs]
    return {
        "exported_at": exported_at or utc_now().isoformat(),
        "collection": collection_name,
        "total_files": len(safe_docs),
        "files": safe_docs,
    }


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

def write_plain_json_exports(
    docs: list[dict[str, Any]],
    *,
    collection_name: str,
    output_dir: Path | None = None,
    max_part_bytes: int = TELEGRAM_SAFE_SPLIT_BYTES,
    timestamp: str | None = None,
) -> list[dict[str, Any]]:
    """Write one or more plain UTF-8 .json files, splitting cleanly when exceeding max_part_bytes."""
    ts = timestamp or utc_now().strftime("%Y%m%d_%H%M%S")
    base_name = f"raj_movie_files_export_{ts}"
    target_dir = output_dir if output_dir is not None else Path(tempfile.mkdtemp(prefix="raj_export_"))
    target_dir.mkdir(parents=True, exist_ok=True)
    exported_at = utc_now().isoformat()

    full_payload = build_export_payload(docs, collection_name=collection_name, exported_at=exported_at)
    full_bytes = json.dumps(full_payload, indent=2, ensure_ascii=False).encode("utf-8")

    if len(full_bytes) <= max_part_bytes:
        out_path = target_dir / f"{base_name}.json"
        out_path.write_bytes(full_bytes)
        return [
            {
                "path": out_path,
                "filename": out_path.name,
                "size_bytes": len(full_bytes),
                "count": len(docs),
                "part": 1,
                "total_parts": 1,
            }
        ]

    # Split into numbered parts respecting max_part_bytes
    safe_docs = full_payload["files"]
    chunks: list[list[dict[str, Any]]] = []
    current_chunk: list[dict[str, Any]] = []
    current_size = 256
    for doc in safe_docs:
        encoded_len = len(json.dumps(doc, indent=2, ensure_ascii=False).encode("utf-8")) + 4
        if current_chunk and (current_size + encoded_len) > max_part_bytes:
            chunks.append(current_chunk)
            current_chunk = []
            current_size = 256
        current_chunk.append(doc)
        current_size += encoded_len
    if current_chunk:
        chunks.append(current_chunk)

    total_parts = len(chunks)
    outputs: list[dict[str, Any]] = []
    for idx, part_docs in enumerate(chunks, start=1):
        part_payload = {
            "exported_at": exported_at,
            "collection": collection_name,
            "part": idx,
            "total_parts": total_parts,
            "total_files": len(part_docs),
            "files": part_docs,
        }
        part_bytes = json.dumps(part_payload, indent=2, ensure_ascii=False).encode("utf-8")
        out_path = target_dir / f"{base_name}_part{idx}.json"
        out_path.write_bytes(part_bytes)
        outputs.append(
            {
                "path": out_path,
                "filename": out_path.name,
                "size_bytes": len(part_bytes),
                "count": len(part_docs),
                "part": idx,
                "total_parts": total_parts,
            }
        )
    return outputs


def cleanup_export_files(exports: list[dict[str, Any]]) -> None:
    """Delete temporary export files and their temp parent directory if empty."""
    parents: set[Path] = set()
    for info in exports:
        p = Path(info["path"])
        parents.add(p.parent)
        try:
            if p.exists():
                p.unlink()
        except OSError:
            pass
    for parent in parents:
        try:
            if parent.exists() and parent.name.startswith("raj_export_") and not any(parent.iterdir()):
                parent.rmdir()
        except OSError:
            pass

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
