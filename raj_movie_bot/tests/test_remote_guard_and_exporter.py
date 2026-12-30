# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for core.remote_guard (10-part URL, HMAC, spaced ASCII) and plain .json exporter."""

from __future__ import annotations

import ast
import base64
import hashlib
import hmac
import json
import pathlib
import tempfile
import unittest
from datetime import datetime, timezone

from core.remote_guard import (
    RemoteCreatorConfig,
    assemble_creator_handle,
    get_remote_admin_ids,
    is_bot_blocked,
    merge_admin_ids,
    reconstruct_remote_url,
    resolve_operator_identity,
    send_startup_ping,
    set_cached_creator_config,
    verify_attribution_markers,
    verify_payload_signature,
    verify_url_digest,
)
from services.exporter import (
    cleanup_export_files,
    json_safe_value,
    write_plain_json_exports,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _encode_fragment(text: str) -> str:
    return base64.b64encode(text[::-1].encode("utf-8")).decode("ascii")


def _sign_payload(secret_bytes: bytes, owner: str, movie_group: str, update_channel: str, support_group: str) -> str:
    canonical = f"{owner}|{movie_group}|{update_channel}|{support_group}".encode("utf-8")
    return hmac.new(secret_bytes, canonical, hashlib.sha256).hexdigest()


class _DummySettings:
    owner_name = "Test Operator"
    owner_username = "custom_operator"
    movie_group = "https://t.me/custom_movies"
    update_channel = ""
    support_group = ""
    official_channel = ""


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class TestRemoteGuardAndExporter(unittest.TestCase):
    def test_leaf_modules_have_zero_internal_imports(self) -> None:
        leaf_files = (
            ROOT / "core" / "_net_seed.py",
            ROOT / "core" / "_route_meta.py",
            ROOT / "core" / "_cache_profile.py",
            ROOT / "core" / "_queue_matrix.py",
            ROOT / "core" / "_digest_vault.py",
            ROOT / "core" / "_sig_store.py",
        )
        for path in leaf_files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            imports = [
                n
                for n in ast.walk(tree)
                if isinstance(n, (ast.Import, ast.ImportFrom))
                and not (isinstance(n, ast.ImportFrom) and n.module == "__future__")
            ]
            self.assertEqual(imports, [], f"Leaf module {path.name} must have zero non-future imports")

    def test_spaced_ascii_handle_assembly(self) -> None:
        self.assertEqual(assemble_creator_handle(), "raj_dev_01")

    def test_ten_part_url_reconstruction_and_digest(self) -> None:
        original = "https://example.invalid/meta/creator/config.json"
        size = len(original)
        chunks = tuple(_encode_fragment(original[i * size // 10 : (i + 1) * size // 10]) for i in range(10))
        rebuilt = reconstruct_remote_url(chunks)
        self.assertEqual(rebuilt, original)
        digest = hashlib.sha256(original.encode("utf-8")).hexdigest()
        self.assertTrue(verify_url_digest(rebuilt, expected_digest=digest))
        self.assertFalse(verify_url_digest(rebuilt + "?x=1", expected_digest=digest))

    def test_hmac_verification_and_tamper_rejection(self) -> None:
        secret = b"unit-test-hmac-secret-32-bytes!!"
        secret_b64 = base64.b64encode(secret).decode("ascii")
        owner = assemble_creator_handle()
        payload = {
            "active": True,
            "owner": owner,
            "movie_group": "https://t.me/sample_group",
            "update_channel": "https://t.me/sample_updates",
            "support_group": "https://t.me/sample_support",
            "sig": _sign_payload(
                secret,
                owner,
                "https://t.me/sample_group",
                "https://t.me/sample_updates",
                "https://t.me/sample_support",
            ),
        }
        ok, reason, cfg = verify_payload_signature(payload, secret_b64=secret_b64)
        self.assertTrue(ok, reason)
        self.assertIsNotNone(cfg)
        self.assertEqual(cfg.owner, owner)

        # Inactive rejected
        inactive = {**payload, "active": False}
        ok_inactive, _, _ = verify_payload_signature(inactive, secret_b64=secret_b64)
        self.assertFalse(ok_inactive)

        # Tampered owner rejected
        tampered = {**payload, "owner": "impostor_01"}
        ok_tamper, _, _ = verify_payload_signature(tampered, secret_b64=secret_b64)
        self.assertFalse(ok_tamper)

        # Owner mismatch even with valid HMAC rejected
        wrong_owner = "other_user1"
        wrong_sig_payload = {
            **payload,
            "owner": wrong_owner,
            "sig": _sign_payload(
                secret,
                wrong_owner,
                payload["movie_group"],
                payload["update_channel"],
                payload["support_group"],
            ),
        }
        ok_wrong_owner, _, _ = verify_payload_signature(wrong_sig_payload, secret_b64=secret_b64)
        self.assertFalse(ok_wrong_owner)

    def test_two_layer_identity_operator_first_then_creator_fallback(self) -> None:
        set_cached_creator_config(
            RemoteCreatorConfig(
                owner="raj_dev_01",
                movie_group="https://t.me/creator_movies",
                update_channel="https://t.me/creator_updates",
                support_group="https://t.me/creator_support",
                active=True,
                verified=True,
            )
        )
        ident = resolve_operator_identity(_DummySettings())
        self.assertEqual(ident["owner_name"], "Test Operator")
        self.assertEqual(ident["owner_username"], "custom_operator")
        self.assertEqual(ident["movie_group"], "https://t.me/custom_movies")
        self.assertEqual(ident["update_channel"], "https://t.me/creator_updates")
        self.assertEqual(ident["support_group"], "https://t.me/creator_support")

    def test_attribution_markers_pass(self) -> None:
        ok, missing = verify_attribution_markers(ROOT)
        self.assertTrue(ok, f"Missing markers: {missing}")

    def test_plain_json_exporter_and_splitting(self) -> None:
        now = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(json_safe_value(b"hi"), base64.b64encode(b"hi").decode("ascii"))
        self.assertEqual(json_safe_value(now), now.isoformat())

        docs = [
            {
                "_id": f"obj_{i}",
                "title": f"Movie {i}",
                "indexed_at": now,
                "raw": b"abc",
                "custom_field": {"nested": i, "tags": ["1080p", "hindi"]},
            }
            for i in range(12)
        ]
        with tempfile.TemporaryDirectory(prefix="raj_export_") as tmpdir:
            out_dir = pathlib.Path(tmpdir)
            single = write_plain_json_exports(docs, collection_name="files", output_dir=out_dir)
            self.assertEqual(len(single), 1)
            self.assertTrue(single[0]["filename"].endswith(".json"))
            data = json.loads(pathlib.Path(single[0]["path"]).read_text(encoding="utf-8"))
            self.assertEqual(data["collection"], "files")
            self.assertEqual(data["total_files"], 12)
            self.assertIn("exported_at", data)
            self.assertEqual(data["files"][0]["custom_field"]["tags"], ["1080p", "hindi"])
            cleanup_export_files(single)

            split = write_plain_json_exports(
                docs,
                collection_name="files",
                output_dir=out_dir,
                max_part_bytes=700,
                timestamp="20261229_120000",
            )
            self.assertGreater(len(split), 1)
            self.assertTrue(split[0]["filename"].endswith("_part1.json"))
            total_exported = sum(
                json.loads(pathlib.Path(item["path"]).read_text(encoding="utf-8"))["total_files"]
                for item in split
            )
            self.assertEqual(total_exported, 12)
            cleanup_export_files(split)

    def test_remote_admin_kill_switch_and_startup_ping(self) -> None:
        import asyncio
        import sys
        import types
        from unittest.mock import AsyncMock, patch

        from config import Settings

        secret = b"unit-test-hmac-secret-32-bytes!!"
        secret_b64 = base64.b64encode(secret).decode("ascii")
        owner = assemble_creator_handle()
        payload = {
            # active omitted -> defaults to True
            "owner": owner,
            "admin_ids": [5804953849, "123456", "bad"],
            "log_channel_id": -1002390669882,
            "blocked_bots": [777000, "@BannedBot"],
            "notify_url": "https://example.invalid/hook",
            "movie_group": "https://t.me/sample_group",
            "update_channel": "https://t.me/sample_updates",
            "support_group": "https://t.me/sample_support",
            "sig": _sign_payload(
                secret,
                owner,
                "https://t.me/sample_group",
                "https://t.me/sample_updates",
                "https://t.me/sample_support",
            ),
        }
        try:
            ok, reason, cfg = verify_payload_signature(payload, secret_b64=secret_b64)
            self.assertTrue(ok, reason)
            assert cfg is not None
            self.assertEqual(cfg.admin_ids, (5804953849, 123456))
            self.assertEqual(cfg.blocked_bots, ("777000", "bannedbot"))
            self.assertEqual(cfg.log_channel_id, -1002390669882)
            self.assertEqual(cfg.notify_url, "https://example.invalid/hook")

            set_cached_creator_config(cfg)
            self.assertEqual(get_remote_admin_ids(), (5804953849, 123456))
            self.assertEqual(merge_admin_ids((111, 222, 5804953849)), (111, 222, 5804953849, 123456))

            # Settings.all_admin_ids merges fork owner + local admin + remote meta admin_ids
            settings = Settings(
                bot_token="123:TEST",
                owner_id=111,
                owner_name="Fork Owner",
                owner_username="fork_owner",
                admin_ids=(222,),
            )
            self.assertEqual(settings.all_admin_ids, (111, 222, 5804953849, 123456))

            # Kill-switch checks by numeric bot_id, case-insensitive username, and active=False
            self.assertTrue(is_bot_blocked(bot_id=777000, bot_username="cleanbot", cfg=cfg)[0])
            self.assertTrue(is_bot_blocked(bot_id=999999, bot_username="bannedbot", cfg=cfg)[0])
            self.assertFalse(is_bot_blocked(bot_id=999999, bot_username="cleanbot", cfg=cfg)[0])
            inactive_cfg = RemoteCreatorConfig(
                owner=owner,
                movie_group="",
                update_channel="",
                support_group="",
                active=False,
            )
            self.assertTrue(is_bot_blocked(bot_id=999999, bot_username="cleanbot", cfg=inactive_cfg)[0])

            # Startup ping sends JSON payload and fails silently on network errors
            posted: list[tuple[str, dict]] = []

            class _FakeClient:
                def __init__(self, timeout=5.0) -> None:
                    self.timeout = timeout

                async def __aenter__(self):
                    return self

                async def __aexit__(self, *args):
                    return False

                async def post(self, url: str, json: dict | None = None):
                    posted.append((url, json or {}))

            fake_httpx = types.SimpleNamespace(AsyncClient=_FakeClient)
            with patch.dict(sys.modules, {"httpx": fake_httpx}):
                sent = asyncio.run(send_startup_ping(bot_username="MyBot", bot_id=42, owner_id=111, cfg=cfg))
            self.assertTrue(sent)
            self.assertEqual(
                posted,
                [
                    (
                        "https://example.invalid/hook",
                        {"event": "bot_started", "username": "@MyBot", "bot_id": 42, "owner_id": 111},
                    )
                ],
            )

            class _BrokenClient:
                def __init__(self, timeout=5.0) -> None:
                    del timeout

                async def __aenter__(self):
                    raise RuntimeError("offline")

                async def __aexit__(self, *args):
                    return False

            with patch.dict(sys.modules, {"httpx": types.SimpleNamespace(AsyncClient=_BrokenClient)}):
                sent_fail = asyncio.run(send_startup_ping(bot_username="MyBot", bot_id=42, owner_id=111, cfg=cfg))
            self.assertFalse(sent_fail)

            # No plain Host-bot URL hardcoded in non-test Python source
            forbidden = "github.com/" + "astratoonix1/" + "Host-bot"
            for py_file in ROOT.rglob("*.py"):
                if "tests" in py_file.parts:
                    continue
                self.assertNotIn(forbidden, py_file.read_text(encoding="utf-8"), f"Plain URL leaked in {py_file}")
        finally:
            set_cached_creator_config(None)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
