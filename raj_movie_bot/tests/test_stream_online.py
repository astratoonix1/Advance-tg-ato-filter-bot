# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for Go MTProto Stream Online integration and paid-user gating."""

from __future__ import annotations

import asyncio
import pathlib
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from handlers.user.stream import cb_stream_online
from keyboards.user_kb import file_delivery_keyboard, stream_access_keyboard
from services.file_delivery import send_file_to_pm
from services.stream_links import (
    build_signed_stream_token,
    build_watch_url,
    format_file_size,
    guess_mime_type,
    is_stream_eligible,
    to_internal_channel_id,
    verify_signed_stream_token,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEST_SECRET = "unit-test-stream-secret-key-123456"


def _make_settings(**overrides):
    defaults = dict(
        owner_id=100,
        all_admin_ids=(100, 101),
        movie_group="https://t.me/example_movies",
        update_channel="https://t.me/example_updates",
        auto_delete_minutes=0,
        stream_base_url="https://stream.example.com",
        stream_secret=TEST_SECRET,
        stream_link_ttl_seconds=3600,
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _make_doc(**overrides):
    doc = {
        "fingerprint": "fp_abc123def456",
        "channel_id": -1001234567890,
        "message_id": 42,
        "title": "Sample Movie",
        "file_name": "Sample.Movie.2026.1080p.mp4",
        "file_size": 1073741824,  # 1.0 GB
        "quality": "1080p",
        "media_type": "video",
    }
    doc.update(overrides)
    return doc


def _make_repos(*, premium=None, extra_searches=0, file_doc=None, raise_error=False):
    async def get_premium(_uid):
        if raise_error:
            raise RuntimeError("db down")
        return premium

    async def get_extra(_uid):
        if raise_error:
            raise RuntimeError("db down")
        return extra_searches

    async def get_setting(_key, default=None):
        return default

    async def get_file(_fp):
        return file_doc

    return SimpleNamespace(
        get_premium=get_premium,
        get_extra_searches=get_extra,
        get_setting=get_setting,
        get_file_by_fingerprint=get_file,
        increment_file_access=AsyncMock(),
    )


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---


class TestStreamOnlineIntegration(unittest.TestCase):
    def test_channel_id_mime_and_size_helpers(self) -> None:
        self.assertEqual(to_internal_channel_id(-1001234567890), 1234567890)
        self.assertEqual(to_internal_channel_id(-98765), 98765)
        self.assertEqual(to_internal_channel_id(555), 555)
        self.assertEqual(guess_mime_type("movie.mkv"), "video/x-matroska")
        self.assertEqual(guess_mime_type("clip.mp4"), "video/mp4")
        self.assertEqual(format_file_size(0), "Unknown")
        self.assertEqual(format_file_size(512), "512 B")
        self.assertEqual(format_file_size(1024 * 1024), "1.0 MB")
        self.assertEqual(format_file_size(4 * 1024 * 1024 * 1024), "4.0 GB")

    def test_signed_token_roundtrip_tamper_and_expiry(self) -> None:
        now = 1_700_000_000
        token = build_signed_stream_token(
            channel_id=-1001234567890,
            message_id=77,
            file_name="Test.1080p.mp4",
            file_size=2_500_000_000,
            mime_type="video/mp4",
            user_id=999,
            secret=TEST_SECRET,
            ttl_seconds=3600,
            now=now,
        )
        claims = verify_signed_stream_token(token, secret=TEST_SECRET, now=now + 60)
        self.assertIsNotNone(claims)
        assert claims is not None
        self.assertEqual(claims["cid"], 1234567890)
        self.assertEqual(claims["mid"], 77)
        self.assertEqual(claims["fs"], 2_500_000_000)
        self.assertEqual(claims["uid"], 999)

        # Wrong secret rejected
        self.assertIsNone(verify_signed_stream_token(token, secret="wrong-secret-key-00000", now=now + 10))
        # Tampered payload rejected
        payload_b64, sig_hex = token.split(".", 1)
        tampered = f"{payload_b64}A.{sig_hex}"
        self.assertIsNone(verify_signed_stream_token(tampered, secret=TEST_SECRET, now=now + 10))
        # Expired rejected
        self.assertIsNone(verify_signed_stream_token(token, secret=TEST_SECRET, now=now + 4000))

    def test_build_watch_url_requires_base_and_secret(self) -> None:
        doc = _make_doc()
        url = build_watch_url(_make_settings(), doc=doc, user_id=500)
        self.assertTrue(url.startswith("https://stream.example.com/watch/"))
        token = url.split("/watch/", 1)[1]
        self.assertIsNotNone(verify_signed_stream_token(token, secret=TEST_SECRET))

        self.assertEqual(build_watch_url(_make_settings(stream_base_url=""), doc=doc, user_id=500), "")
        self.assertEqual(build_watch_url(_make_settings(stream_secret=""), doc=doc, user_id=500), "")
        self.assertEqual(build_watch_url(_make_settings(stream_base_url="ftp://bad.host"), doc=doc, user_id=500), "")

    def test_stream_eligibility_matrix(self) -> None:
        settings = _make_settings()

        # Free user -> denied
        self.assertFalse(asyncio.run(is_stream_eligible(_make_repos(), settings, 500)))
        # Active Premium plan -> allowed
        self.assertTrue(asyncio.run(is_stream_eligible(_make_repos(premium={"plan_id": "monthly"}), settings, 500)))
        # Search Top-Up wallet > 0 WITHOUT active Premium -> denied
        self.assertFalse(asyncio.run(is_stream_eligible(_make_repos(extra_searches=5), settings, 500)))
        # Owner & Admin -> allowed
        self.assertTrue(asyncio.run(is_stream_eligible(_make_repos(), settings, 100)))
        self.assertTrue(asyncio.run(is_stream_eligible(_make_repos(), settings, 101)))
        self.assertTrue(asyncio.run(is_stream_eligible(_make_repos(), settings, 500, is_admin=True)))
        # DB error -> fails closed
        self.assertFalse(asyncio.run(is_stream_eligible(_make_repos(raise_error=True), settings, 500)))

    def test_file_delivery_keyboard_stream_variants(self) -> None:
        paid_kb = file_delivery_keyboard(
            movie_group="https://t.me/g",
            update_channel="https://t.me/u",
            stream_url="https://stream.example.com/watch/tok.sig",
        )
        self.assertEqual(paid_kb.inline_keyboard[0][0].text, "📺 Watch Online")
        self.assertEqual(paid_kb.inline_keyboard[0][0].url, "https://stream.example.com/watch/tok.sig")
        self.assertEqual(paid_kb.inline_keyboard[0][1].callback_data, "fmore:open")
        self.assertEqual(paid_kb.inline_keyboard[1][0].text, "📢 Update Channel")

        free_kb = file_delivery_keyboard(
            movie_group="https://t.me/g",
            update_channel="https://t.me/u",
            stream_callback="stream:fp_123",
        )
        self.assertEqual(free_kb.inline_keyboard[0][0].text, "📺 Watch Online")
        self.assertEqual(free_kb.inline_keyboard[0][0].callback_data, "stream:fp_123")
        self.assertIsNone(getattr(free_kb.inline_keyboard[0][0], "url", None))

    def test_send_file_to_pm_attaches_stream_button_by_tier(self) -> None:
        settings = _make_settings()
        doc = _make_doc()

        # Owner/Admin gets direct unlimited URL (exempt from metering)
        bot_admin = SimpleNamespace(copy_message=AsyncMock(return_value=SimpleNamespace(message_id=1)))
        res_admin = asyncio.run(
            send_file_to_pm(
                bot_admin,
                user_id=100,
                doc=doc,
                settings=settings,
                repos=_make_repos(),
            )
        )
        self.assertTrue(res_admin["ok"])
        kb_admin = bot_admin.copy_message.call_args.kwargs["reply_markup"]
        self.assertEqual(kb_admin.inline_keyboard[0][0].text, "📺 Watch Online")
        self.assertTrue(kb_admin.inline_keyboard[0][0].url.startswith("https://stream.example.com/watch/"))

        # Non-admin paid (Top-Up/Premium) gets metered callback (prevents bypassing stream credit limit)
        bot_paid = SimpleNamespace(copy_message=AsyncMock(return_value=SimpleNamespace(message_id=2)))
        res_paid = asyncio.run(
            send_file_to_pm(
                bot_paid,
                user_id=500,
                doc=doc,
                settings=settings,
                repos=_make_repos(extra_searches=3),
            )
        )
        self.assertTrue(res_paid["ok"])
        kb_paid = bot_paid.copy_message.call_args.kwargs["reply_markup"]
        self.assertEqual(kb_paid.inline_keyboard[0][0].text, "📺 Watch Online")
        self.assertIsNone(getattr(kb_paid.inline_keyboard[0][0], "url", None))
        self.assertEqual(kb_paid.inline_keyboard[0][0].callback_data, "stream:fp_abc123def456")

        # Free user gets gating callback (no stream URL leaked)
        bot_free = SimpleNamespace(copy_message=AsyncMock(return_value=SimpleNamespace(message_id=3)))
        res_free = asyncio.run(
            send_file_to_pm(
                bot_free,
                user_id=500,
                doc=doc,
                settings=settings,
                repos=_make_repos(premium=None, extra_searches=0),
            )
        )
        self.assertTrue(res_free["ok"])
        kb_free = bot_free.copy_message.call_args.kwargs["reply_markup"]
        self.assertEqual(kb_free.inline_keyboard[0][0].text, "📺 Watch Online")
        self.assertIsNone(getattr(kb_free.inline_keyboard[0][0], "url", None))
        self.assertEqual(kb_free.inline_keyboard[0][0].callback_data, "stream:fp_abc123def456")

    def test_stream_callback_blocks_free_and_allows_upgraded_user(self) -> None:
        settings = _make_settings()
        doc = _make_doc()

        # Free user receives Premium + Top-Up buttons
        cb_free = SimpleNamespace(
            from_user=SimpleNamespace(id=777),
            data="stream:fp_abc123def456",
            answer=AsyncMock(),
            message=SimpleNamespace(answer=AsyncMock()),
        )
        asyncio.run(cb_stream_online(cb_free, _make_repos(file_doc=doc), settings))
        cb_free.message.answer.assert_awaited_once()
        sent_text = cb_free.message.answer.call_args.args[0]
        sent_kb = cb_free.message.answer.call_args.kwargs["reply_markup"]
        self.assertIn("active Premium Plan", sent_text)
        cbs = [btn.callback_data for row in sent_kb.inline_keyboard for btn in row]
        self.assertIn("menu:premium", cbs)
        self.assertNotIn("menu:topup", cbs)

        # Upgraded Premium user receives direct player URL
        cb_prem = SimpleNamespace(
            from_user=SimpleNamespace(id=777),
            data="stream:fp_abc123def456",
            answer=AsyncMock(),
            message=SimpleNamespace(answer=AsyncMock()),
        )
        asyncio.run(
            cb_stream_online(
                cb_prem,
                _make_repos(premium={"plan_id": "starter"}, file_doc=doc),
                settings,
            )
        )
        cb_prem.message.answer.assert_awaited_once()
        prem_kb = cb_prem.message.answer.call_args.kwargs["reply_markup"]
        self.assertEqual(prem_kb.inline_keyboard[0][0].text, "📺 Open Stream Player")
        self.assertTrue(prem_kb.inline_keyboard[0][0].url.startswith("https://stream.example.com/watch/"))

    def test_stream_online_resolves_full_and_truncated_sha256_fingerprints(self) -> None:
        settings = _make_settings()
        full_fp = "a1b2c3d4e5f60718293a4b5c6d7e8f90"  # exact 32-char indexing/dedup.py length
        doc = _make_doc(fingerprint=full_fp)

        # send_file_to_pm preserves the full 32-char fingerprint (not truncated to 24)
        bot_free = SimpleNamespace(copy_message=AsyncMock(return_value=SimpleNamespace(message_id=10)))
        asyncio.run(
            send_file_to_pm(
                bot_free,
                user_id=500,
                doc=doc,
                settings=settings,
                repos=_make_repos(premium=None, extra_searches=0),
            )
        )
        kb_free = bot_free.copy_message.call_args.kwargs["reply_markup"]
        self.assertEqual(kb_free.inline_keyboard[0][0].callback_data, f"stream:{full_fp}")

        # Old already-delivered messages with 24-char truncated prefix MUST still resolve via prefix lookup
        truncated_fp = full_fp[:24]
        captured_queries: list[dict] = []

        async def _fake_find_one(query):
            captured_queries.append(query)
            prefix = query["fingerprint"]["$regex"].lstrip("^")
            return doc if full_fp.startswith(prefix) else None

        repos = _make_repos(premium={"plan_id": "monthly"}, file_doc=None)
        repos.db = {"files": SimpleNamespace(find_one=_fake_find_one)}

        cb_old = SimpleNamespace(
            from_user=SimpleNamespace(id=777),
            data=f"stream:{truncated_fp}",
            answer=AsyncMock(),
            message=SimpleNamespace(answer=AsyncMock()),
        )
        asyncio.run(cb_stream_online(cb_old, repos, settings))
        self.assertEqual(len(captured_queries), 1)
        self.assertEqual(captured_queries[0], {"fingerprint": {"$regex": f"^{truncated_fp}"}})
        cb_old.message.answer.assert_awaited_once()
        old_kb = cb_old.message.answer.call_args.kwargs["reply_markup"]
        self.assertEqual(old_kb.inline_keyboard[0][0].text, "📺 Open Stream Player")
        self.assertTrue(old_kb.inline_keyboard[0][0].url.startswith("https://stream.example.com/watch/"))

    def test_go_stream_server_files_preserve_engine_without_password_gate(self) -> None:
        stream_dir = ROOT / "stream_server"
        main_go = (stream_dir / "main.go").read_text(encoding="utf-8")
        index_html = (stream_dir / "index.html").read_text(encoding="utf-8")
        dockerfile = (stream_dir / "Dockerfile").read_text(encoding="utf-8")
        go_mod = (stream_dir / "go.mod").read_text(encoding="utf-8")

        # Preserves exact Go MTProto engine features
        self.assertIn("go 1.24", go_mod)
        self.assertIn("github.com/gotd/td", go_mod)
        self.assertIn("FROM scratch", dockerfile)
        self.assertIn("TgFileReader", main_go)
        self.assertIn("calculateBlockSize", main_go)
        self.assertIn("StatusPartialContent", main_go)
        self.assertIn("UploadGetFile", main_go)
        self.assertIn("hmac.Equal", main_go)
        self.assertIn("formatSize", main_go)

        # No password prompt or manual Access ID approval gate
        for forbidden in ("renderPasswordPrompt", "renderPendingApproval", "getOrCreateApproval", "PasswordHash"):
            self.assertNotIn(forbidden, main_go)
        self.assertNotIn("password chahiye", index_html.lower())

        # Preserves rich player features & exact 4GB note
        for feature in ("Works up to 4GB files", "openInApp('playit')", "openInApp('vlc')", "btnSubtitle", "btnPiP", "btnScreenshot", "vpnNote", "/heartbeat/", "/livecount/"):
            self.assertIn(feature, index_html)

    def test_sidecar_auto_detect_admin_checklist_and_dockerfile_build(self) -> None:
        import os
        from unittest.mock import patch
        from services.stream_sidecar import StreamSidecar, resolve_public_stream_url

        # PaaS public URL auto-detection (Render / Koyeb / Railway / APP_URL)
        with patch.dict(os.environ, {"RENDER_EXTERNAL_URL": "https://my-bot.onrender.com/"}, clear=False):
            self.assertEqual(
                resolve_public_stream_url(_make_settings(stream_base_url="")),
                "https://my-bot.onrender.com",
            )
        with patch.dict(
            os.environ,
            {"RENDER_EXTERNAL_URL": "", "APP_URL": "", "KOYEB_PUBLIC_DOMAIN": "raj-bot.koyeb.app"},
            clear=False,
        ):
            self.assertEqual(
                resolve_public_stream_url(_make_settings(stream_base_url="")),
                "https://raj-bot.koyeb.app",
            )

        # External mode returns explicit URL & secret without spawning a local process
        ext_settings = _make_settings(
            stream_base_url="https://stream.example.com",
            stream_base_url_explicit=True,
            stream_secret=TEST_SECRET,
        )
        sidecar = StreamSidecar(ext_settings)
        url, secret, proxy = asyncio.run(sidecar.start())
        self.assertEqual(url, "https://stream.example.com")
        self.assertEqual(secret, TEST_SECRET)
        self.assertEqual(proxy, "")

        # Admin sees missing env checklist (no secrets leaked) when not configured
        unconfigured = _make_settings(stream_base_url="", stream_secret="", api_id=0, api_hash="")
        cb_admin = SimpleNamespace(
            from_user=SimpleNamespace(id=100),
            data="stream:fp_abc123def456",
            answer=AsyncMock(),
            message=SimpleNamespace(answer=AsyncMock()),
        )
        asyncio.run(cb_stream_online(cb_admin, _make_repos(file_doc=_make_doc()), unconfigured, is_admin=True))
        cb_admin.message.answer.assert_awaited_once()
        admin_msg = cb_admin.message.answer.call_args.args[0]
        self.assertIn("API_ID", admin_msg)
        self.assertIn("API_HASH", admin_msg)
        self.assertIn("STREAM_BASE_URL", admin_msg)

        # Regular user sees clean non-leaky alert when not configured
        cb_user = SimpleNamespace(
            from_user=SimpleNamespace(id=777),
            data="stream:fp_abc123def456",
            answer=AsyncMock(),
            message=SimpleNamespace(answer=AsyncMock()),
        )
        asyncio.run(
            cb_stream_online(
                cb_user,
                _make_repos(premium={"plan_id": "monthly"}, file_doc=_make_doc()),
                unconfigured,
                is_admin=False,
            )
        )
        cb_user.answer.assert_awaited_once()
        self.assertIn("not configured yet", cb_user.answer.call_args.args[0])

        # Main Dockerfile compiles Go stream_server binary into single container
        root_dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("FROM golang:1.24-alpine AS go-builder", root_dockerfile)
        self.assertIn("/app/stream_server/raj", root_dockerfile)

        # Repo-root Dockerfile (used by Render/Koyeb root render.yaml/koyeb.yaml) also compiles Go binary
        repo_root_dockerfile = ROOT.parent / "Dockerfile"
        if repo_root_dockerfile.is_file():
            repo_df = repo_root_dockerfile.read_text(encoding="utf-8")
            self.assertIn("FROM golang:1.24-alpine AS go-builder", repo_df)
            self.assertIn("raj_movie_bot/stream_server/main.go", repo_df)
            self.assertIn("/app/stream_server/raj", repo_df)

        # HealthServer wires loopback proxy routes with strict token validation
        health_py = (ROOT / "utils" / "health.py").read_text(encoding="utf-8")
        self.assertIn("stream_proxy_url", health_py)
        self.assertIn("_SAFE_TOKEN_RE", health_py)
        self.assertIn("/watch/{token}", health_py)
        self.assertIn("/stream/{token}", health_py)

    def test_same_host_stream_base_url_uses_embedded_sidecar_and_no_404(self) -> None:
        import os
        from pathlib import Path
        from unittest.mock import patch
        from services.stream_sidecar import StreamSidecar

        fake_proc = SimpleNamespace(returncode=None, terminate=lambda: None, kill=lambda: None)

        async def _fake_exec(*_args, **_kwargs):
            return fake_proc

        # 1) Same host as RENDER_EXTERNAL_URL MUST start embedded sidecar instead of skipping it!
        same_host_settings = _make_settings(
            bot_token="123456:TESTTOKEN",
            api_id=12345,
            api_hash="testhashvalue12345",
            port=8000,
            stream_internal_port=8080,
            stream_base_url="https://tonny-bot.onrender.com/",
            stream_base_url_explicit=True,
            stream_secret=TEST_SECRET,
        )
        with (
            patch.dict(os.environ, {"RENDER_EXTERNAL_URL": "https://tonny-bot.onrender.com"}, clear=False),
            patch("services.stream_sidecar.find_stream_server_binary", return_value=Path("/app/stream_server/raj")),
            patch("services.stream_sidecar.asyncio.create_subprocess_exec", side_effect=_fake_exec) as mock_exec,
            patch("services.stream_sidecar.asyncio.sleep", new=AsyncMock()),
        ):
            sc = StreamSidecar(same_host_settings)
            url, secret, proxy = asyncio.run(sc.start())
            mock_exec.assert_awaited_once()
            self.assertEqual(sc.mode, "embedded")
            self.assertEqual(url, "https://tonny-bot.onrender.com")
            self.assertEqual(secret, TEST_SECRET)
            self.assertEqual(proxy, "http://127.0.0.1:8080")
            self.assertEqual(sc.inactive_reason, "")

        # 2) Loopback STREAM_BASE_URL with RENDER_EXTERNAL_URL upgrades public URL & uses embedded mode
        local_settings = _make_settings(
            bot_token="123456:TESTTOKEN",
            api_id=12345,
            api_hash="testhashvalue12345",
            port=8000,
            stream_internal_port=8080,
            stream_base_url="http://127.0.0.1:8080",
            stream_base_url_explicit=True,
            stream_secret=TEST_SECRET,
        )
        with (
            patch.dict(os.environ, {"RENDER_EXTERNAL_URL": "https://tonny-bot.onrender.com"}, clear=False),
            patch("services.stream_sidecar.find_stream_server_binary", return_value=Path("/app/stream_server/raj")),
            patch("services.stream_sidecar.asyncio.create_subprocess_exec", side_effect=_fake_exec) as mock_exec,
            patch("services.stream_sidecar.asyncio.sleep", new=AsyncMock()),
        ):
            sc_local = StreamSidecar(local_settings)
            url, _secret, proxy = asyncio.run(sc_local.start())
            mock_exec.assert_awaited_once()
            self.assertEqual(sc_local.mode, "embedded")
            self.assertEqual(url, "https://tonny-bot.onrender.com")
            self.assertEqual(proxy, "http://127.0.0.1:8080")

        # 3) Different external host MUST stay external (no local subprocess spawned)
        ext_settings = _make_settings(
            bot_token="123456:TESTTOKEN",
            api_id=12345,
            api_hash="testhashvalue12345",
            stream_base_url="https://other-stream.example.com",
            stream_base_url_explicit=True,
            stream_secret=TEST_SECRET,
        )
        with (
            patch.dict(os.environ, {"RENDER_EXTERNAL_URL": "https://tonny-bot.onrender.com"}, clear=False),
            patch("services.stream_sidecar.asyncio.create_subprocess_exec", side_effect=_fake_exec) as mock_exec,
        ):
            sc_ext = StreamSidecar(ext_settings)
            url, _secret, proxy = asyncio.run(sc_ext.start())
            mock_exec.assert_not_awaited()
            self.assertEqual(sc_ext.mode, "external")
            self.assertEqual(url, "https://other-stream.example.com")
            self.assertEqual(proxy, "")

        # 4) Inactive embedded sidecar records non-secret reason & HealthServer returns 503 (never silent 404)
        missing_settings = _make_settings(
            bot_token="123456:TESTTOKEN",
            api_id=0,
            api_hash="",
            stream_base_url="https://tonny-bot.onrender.com",
            stream_base_url_explicit=True,
            stream_secret="",
        )
        with (
            patch.dict(os.environ, {"RENDER_EXTERNAL_URL": "https://tonny-bot.onrender.com"}, clear=False),
            patch("services.stream_sidecar.find_stream_server_binary", return_value=None),
        ):
            sc_off = StreamSidecar(missing_settings)
            url, secret, proxy = asyncio.run(sc_off.start())
            self.assertEqual((url, secret, proxy), ("", "", ""))
            self.assertEqual(sc_off.mode, "inactive")
            self.assertIn("API_ID", sc_off.inactive_reason)
            self.assertIn("API_HASH", sc_off.inactive_reason)
            self.assertIn("stream_server/raj binary", sc_off.inactive_reason)

        # Verify HealthServer handles /watch/{token} with 503 instead of 404 when proxy is disabled
        try:
            from utils.health import HealthServer
            from datetime import datetime, timezone

            hs = HealthServer(
                host="127.0.0.1",
                port=0,
                bot_name="test",
                bot_version="1.0",
                started_at=datetime.now(timezone.utc),
                readiness_probe=AsyncMock(return_value={"database_ok": True}),
                stream_proxy_url="",
                stream_status_reason="missing: API_ID",
            )
            fake_req = SimpleNamespace(match_info={"token": "abc.def"}, path="/watch/abc.def")
            resp = asyncio.run(hs._handle_stream_proxy(fake_req))
            self.assertEqual(resp.status, 503)
            self.assertIn("missing: API_ID", resp.text or "")
        except ModuleNotFoundError:
            health_py = (ROOT / "utils" / "health.py").read_text(encoding="utf-8")
            self.assertIn("'/watch/{token}/'", health_py.replace('"', "'"))
            self.assertIn("status=503", health_py)

    def test_inactive_sidecar_clears_stale_settings_and_shows_docker_tip(self) -> None:
        # Ensure bot.py clears stale stream_base_url / stream_secret when sidecar does not start
        bot_py = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn(
            'stream_base_url=active_stream_url if (active_stream_url and active_stream_secret) else ""',
            bot_py,
        )
        self.assertIn(
            'stream_secret=active_stream_secret if (active_stream_url and active_stream_secret) else ""',
            bot_py,
        )
        self.assertIn('dp.workflow_data["stream_status_reason"] = stream_sidecar.inactive_reason', bot_py)

        # Admin sees sidecar reason + Docker tip when Go binary is missing (no dead 404 URL)
        cleared_settings = _make_settings(stream_base_url="", stream_secret="", api_id=12345, api_hash="hash123")
        cb_admin = SimpleNamespace(
            from_user=SimpleNamespace(id=100),
            data="stream:fp_abc123def456",
            answer=AsyncMock(),
            message=SimpleNamespace(answer=AsyncMock()),
        )
        asyncio.run(
            cb_stream_online(
                cb_admin,
                _make_repos(file_doc=_make_doc()),
                cleared_settings,
                is_admin=True,
                stream_status_reason="missing: stream_server/raj binary",
            )
        )
        cb_admin.message.answer.assert_awaited_once()
        admin_text = cb_admin.message.answer.call_args.args[0]
        self.assertIn("missing: stream_server/raj binary", admin_text)
        self.assertIn("Docker runtime", admin_text)

    def test_quota_backed_stream_online_and_disclaimer(self) -> None:
        from database.collections import DEFAULT_PLANS
        from payments.plans import format_plan_line

        # 1) Every plan advertises Stream Online up to its exact daily quota (no separate credit bucket)
        for plan in DEFAULT_PLANS:
            line = format_plan_line(plan)
            limit = int(plan["daily_search_limit"])
            self.assertIn(f"📺 Stream Online: <b>Up to {limit}/day</b> (uses your daily quota)", line)

        # Disclaimer exists on Premium Plans screen & states Free users don't get streaming
        from localization.strings import TRANSLATIONS
        from handlers.user.payments import _build_payment_caption

        en_plans_hdr = TRANSLATIONS["en"]["plans_header_text"]
        self.assertIn("Paid members only", en_plans_hdr)
        self.assertIn("1 stream = 1 quota", en_plans_hdr)
        sample_cap = _build_payment_caption(
            DEFAULT_PLANS[0],
            upi_id="test@upi",
            payment_note="",
            instructions="Pay now",
        )
        self.assertIn(f"Stream Online: Up to {DEFAULT_PLANS[0]['daily_search_limit']}/day", sample_cap)

        # 2) Full atomic quota metering test
        async def run() -> None:
            daily: dict[int, int] = {}
            extras: dict[int, int] = {}
            premiums: dict[int, dict] = {}

            class _Repos:
                async def get_premium(self, uid: int):
                    return premiums.get(uid)

                async def get_extra_searches(self, uid: int) -> int:
                    return extras.get(uid, 0)

                async def try_consume_daily_usage(self, uid: int, limit: int, date_key: str | None = None):
                    used = daily.get(uid, 0)
                    if used >= limit:
                        return False, used
                    daily[uid] = used + 1
                    return True, daily[uid]

                async def try_consume_extra_search(self, uid: int):
                    cur = extras.get(uid, 0)
                    if cur < 1:
                        return False, cur
                    extras[uid] = cur - 1
                    return True, extras[uid]

                async def get_file_by_fingerprint(self, _fp: str):
                    return _make_doc()

            repos = _Repos()
            settings = _make_settings(premium_daily_search_limit=2)

            # Free user -> BLOCKED, daily usage untouched
            cb_free = SimpleNamespace(
                from_user=SimpleNamespace(id=800),
                data="stream:fp_abc123def456",
                answer=AsyncMock(),
                message=SimpleNamespace(answer=AsyncMock()),
            )
            await cb_stream_online(cb_free, repos, settings)
            self.assertIn("active Premium Plan", cb_free.message.answer.call_args.args[0])
            self.assertEqual(daily.get(800, 0), 0)

            # Premium user with daily_search_limit=2 & extra_searches=1
            premiums[801] = {"user_id": 801, "plan_id": "plan_7d", "daily_search_limit": 2, "active": True}
            extras[801] = 1

            # Unconfigured server MUST NOT consume quota or extra_searches
            cb_unconf = SimpleNamespace(
                from_user=SimpleNamespace(id=801),
                data="stream:fp_abc123def456",
                answer=AsyncMock(),
                message=SimpleNamespace(answer=AsyncMock()),
            )
            await cb_stream_online(cb_unconf, repos, _make_settings(stream_base_url="", stream_secret=""))
            self.assertEqual(daily.get(801, 0), 0)
            self.assertEqual(extras[801], 1)

            # Stream 1 & 2 consume daily quota (1/2 left, then 0/2 left)
            for expected_rem in (1, 0):
                cb = SimpleNamespace(
                    from_user=SimpleNamespace(id=801),
                    data="stream:fp_abc123def456",
                    answer=AsyncMock(),
                    message=SimpleNamespace(answer=AsyncMock()),
                )
                await cb_stream_online(cb, repos, settings)
                self.assertIn(f"Daily Quota Remaining: <b>{expected_rem} / 2</b>", cb.message.answer.call_args.args[0])

            # Stream 3 falls back to extra_searches wallet (1 -> 0)
            cb_extra = SimpleNamespace(
                from_user=SimpleNamespace(id=801),
                data="stream:fp_abc123def456",
                answer=AsyncMock(),
                message=SimpleNamespace(answer=AsyncMock()),
            )
            await cb_stream_online(cb_extra, repos, settings)
            self.assertIn("Extra Top-Up Balance: <b>0</b> searches left", cb_extra.message.answer.call_args.args[0])
            self.assertEqual(extras[801], 0)

            # Stream 4 blocked when BOTH daily quota and extra_searches are exhausted
            cb_block = SimpleNamespace(
                from_user=SimpleNamespace(id=801),
                data="stream:fp_abc123def456",
                answer=AsyncMock(),
                message=SimpleNamespace(answer=AsyncMock()),
            )
            await cb_stream_online(cb_block, repos, settings)
            self.assertIn("𝗤𝗨𝗢𝗧𝗔 𝗘𝗫𝗛𝗔𝗨𝗦𝗧𝗘𝗗", cb_block.message.answer.call_args.args[0])

            # Top-Up-only user (no Premium): strictly blocked; wallet credits remain locked & untouched
            extras[802] = 1
            cb_topup = SimpleNamespace(
                from_user=SimpleNamespace(id=802),
                data="stream:fp_abc123def456",
                answer=AsyncMock(),
                message=SimpleNamespace(answer=AsyncMock()),
            )
            await cb_stream_online(cb_topup, repos, settings)
            self.assertEqual(daily.get(802, 0), 0)
            self.assertEqual(extras[802], 1)
            self.assertIn("active Premium Plan", cb_topup.message.answer.call_args.args[0])
            self.assertFalse(cb_topup.answer.call_args.kwargs.get("show_alert"))

            # Next tap still blocked (wallet credits stay locked without Premium)
            cb_topup2 = SimpleNamespace(
                from_user=SimpleNamespace(id=802),
                data="stream:fp_abc123def456",
                answer=AsyncMock(),
                message=SimpleNamespace(answer=AsyncMock()),
            )
            await cb_stream_online(cb_topup2, repos, settings)
            self.assertIn("active Premium Plan", cb_topup2.message.answer.call_args.args[0])

            # Owner/Admin is exempt & unlimited
            cb_admin = SimpleNamespace(
                from_user=SimpleNamespace(id=100),
                data="stream:fp_abc123def456",
                answer=AsyncMock(),
                message=SimpleNamespace(answer=AsyncMock()),
            )
            await cb_stream_online(cb_admin, repos, settings, is_admin=True)
            self.assertIn("Unlimited", cb_admin.message.answer.call_args.args[0])

        asyncio.run(run())

    def test_free_trial_stream_online_and_profile_consistency(self) -> None:
        from datetime import datetime, timedelta, timezone

        from services.stream_links import (
            get_stream_access_status,
            resolve_stream_access_from_tier,
        )

        settings = _make_settings()
        doc = _make_doc()
        now = datetime.now(timezone.utc)
        uid_active = 6247015342
        uid_expired = 6247015343
        daily: dict[int, int] = {uid_active: 0, uid_expired: 0}
        extras: dict[int, int] = {uid_active: 0, uid_expired: 0}
        trials: dict[int, dict] = {
            uid_active: {
                "user_id": uid_active,
                "trial_active": True,
                "trial_used": True,
                "trial_expires_at": now + timedelta(days=3),
                "trial_daily_limit": 2,
            },
            uid_expired: {
                "user_id": uid_expired,
                "trial_active": True,
                "trial_used": True,
                "trial_expires_at": now - timedelta(minutes=5),
                "trial_daily_limit": 2,
            },
        }
        expired_calls: list[int] = []

        async def _get_user_trial(uid: int):
            return trials.get(int(uid))

        async def _expire_user_trial(uid: int):
            expired_calls.append(int(uid))
            if int(uid) in trials:
                trials[int(uid)]["trial_active"] = False

        async def _try_consume_daily_usage(uid: int, limit: int, date_key: str = ""):
            cur = daily.get(int(uid), 0)
            if cur >= limit:
                return False, cur
            daily[int(uid)] = cur + 1
            return True, daily[int(uid)]

        async def _try_consume_extra_search(uid: int):
            cur = extras.get(int(uid), 0)
            if cur <= 0:
                return False, 0
            extras[int(uid)] = cur - 1
            return True, extras[int(uid)]

        repos = SimpleNamespace(
            get_premium=AsyncMock(return_value=None),
            get_extra_searches=AsyncMock(side_effect=lambda u: extras.get(int(u), 0)),
            get_file_by_fingerprint=AsyncMock(return_value=doc),
            get_user_trial=AsyncMock(side_effect=_get_user_trial),
            expire_user_trial=AsyncMock(side_effect=_expire_user_trial),
            try_consume_daily_usage=AsyncMock(side_effect=_try_consume_daily_usage),
            try_consume_extra_search=AsyncMock(side_effect=_try_consume_extra_search),
        )

        async def run() -> None:
            # Shared helper matches My Profile status for active trial
            tier_trial = {"tier": "premium", "is_trial": True, "daily_limit": 2, "remaining": 2, "extra_searches": 0}
            self.assertEqual(resolve_stream_access_from_tier(tier_trial), {
                "allowed": True,
                "mode": "trial",
                "daily_limit": 2,
                "remaining": 2,
                "extra_searches": 0,
            })

            # Active trial user is eligible and NOT treated as free user
            status = await get_stream_access_status(repos, settings, uid_active)
            self.assertTrue(status["allowed"])
            self.assertEqual(status["mode"], "trial")

            # Stream 1 succeeds, consumes 1 trial daily credit, and does NOT expire trial
            cb1 = SimpleNamespace(
                from_user=SimpleNamespace(id=uid_active),
                data="stream:fp_abc123def456",
                answer=AsyncMock(),
                message=SimpleNamespace(answer=AsyncMock()),
            )
            await cb_stream_online(cb1, repos, settings)
            self.assertEqual(daily[uid_active], 1)
            self.assertTrue(trials[uid_active]["trial_active"])
            self.assertNotIn(uid_active, expired_calls)
            reply_kb = cb1.message.answer.call_args.kwargs["reply_markup"]
            self.assertTrue(reply_kb.inline_keyboard[0][0].url.startswith("https://stream.example.com/watch/"))

            # Stream 2 succeeds (2/2)
            cb2 = SimpleNamespace(
                from_user=SimpleNamespace(id=uid_active),
                data="stream:fp_abc123def456",
                answer=AsyncMock(),
                message=SimpleNamespace(answer=AsyncMock()),
            )
            await cb_stream_online(cb2, repos, settings)
            self.assertEqual(daily[uid_active], 2)
            self.assertTrue(trials[uid_active]["trial_active"])

            # Stream 3 shows Quota Exhausted (NOT "Not available for Free users")
            cb3 = SimpleNamespace(
                from_user=SimpleNamespace(id=uid_active),
                data="stream:fp_abc123def456",
                answer=AsyncMock(),
                message=SimpleNamespace(answer=AsyncMock()),
            )
            await cb_stream_online(cb3, repos, settings)
            self.assertIn("𝗤𝗨𝗢𝗧𝗔 𝗘𝗫𝗛𝗔𝗨𝗦𝗧𝗘𝗗", cb3.message.answer.call_args.args[0])
            self.assertNotIn("Not available for Free users", cb3.message.answer.call_args.args[0])

            # Expired trial user is cleanly expired and blocked as locked
            exp_status = await get_stream_access_status(repos, settings, uid_expired)
            self.assertFalse(exp_status["allowed"])
            self.assertEqual(exp_status["mode"], "locked")
            self.assertIn(uid_expired, expired_calls)

            cb_exp = SimpleNamespace(
                from_user=SimpleNamespace(id=uid_expired),
                data="stream:fp_abc123def456",
                answer=AsyncMock(),
                message=SimpleNamespace(answer=AsyncMock()),
            )
            await cb_stream_online(cb_exp, repos, settings)
            self.assertIn("active Premium Plan", cb_exp.message.answer.call_args.args[0])

        asyncio.run(run())

    def test_dockerfiles_verify_go_binary_and_remote_guard_logger_silenced(self) -> None:
        import logging
        from utils.logging_setup import configure_logging

        for df_path in (ROOT / "Dockerfile", ROOT.parent / "Dockerfile"):
            if not df_path.is_file():
                continue
            df_text = df_path.read_text(encoding="utf-8")
            self.assertIn("test -s /out/raj", df_text)
            self.assertIn("chmod 755 /app/stream_server/raj && test -x /app/stream_server/raj", df_text)

        ring = configure_logging("INFO")
        rg_logger = logging.getLogger("core.remote_guard")
        self.assertEqual(rg_logger.level, logging.CRITICAL)
        rg_logger.info("hidden info")
        rg_logger.warning("hidden warning")
        recent = "\n".join(ring.tail(50))
        self.assertNotIn("hidden info", recent)
        self.assertNotIn("hidden warning", recent)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
