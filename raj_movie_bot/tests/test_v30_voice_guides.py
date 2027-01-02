# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for replaced audio voice guides, inline buttons, file_id caching, and safe fallback."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from handlers.user.growth import (
    _free_credits_info_keyboard,
    _redeem_back_keyboard,
    _redeem_prompt_keyboard,
    _streak_keyboard,
)
from handlers.user.payments import (
    _BOT_ROOT,
    _FREE_CREDITS_VOICE_PATH,
    _PREMIUM_VOICE_PATH,
    _TOPUP_VOICE_PATH,
    _VOICE_DB_SETTINGS_KEY,
    _VOICE_FILE_ID_CACHE,
    _VOICE_FILE_ID_SIGS,
    _VOICE_SIG_MEMO,
    _VOICE_UNAVAILABLE_ALERT,
    _send_promo_audio,
    cb_voice_guide,
)
from keyboards.user_kb import free_credits_keyboard, plans_keyboard, topup_keyboard
from services.lucky_offer import lucky_offer_keyboard


def _dummy_t(key: str, default: str | None = None, **kwargs) -> str:
    return default.format(**kwargs) if default is not None else key


class _FakeRepos:
    def __init__(self) -> None:
        self.settings: dict[str, object] = {}

    async def get_setting(self, key: str, default=None):
        return self.settings.get(key, default)

    async def set_setting(self, key: str, value: object) -> None:
        self.settings[key] = value


class TestVoiceGuides(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        _VOICE_FILE_ID_CACHE.clear()
        _VOICE_FILE_ID_SIGS.clear()
        _VOICE_SIG_MEMO.clear()

    def test_old_audio_files_removed_and_new_audio_files_present(self) -> None:
        assets_dir = _BOT_ROOT / "assets"
        self.assertFalse((assets_dir / "raj.mp3").exists())
        self.assertFalse((assets_dir / "dev.mp3").exists())
        self.assertFalse((assets_dir / "free_credits.mp3").exists())

        self.assertEqual(_PREMIUM_VOICE_PATH.stat().st_size, 476692)
        self.assertEqual(_TOPUP_VOICE_PATH.stat().st_size, 299059)
        self.assertEqual(_FREE_CREDITS_VOICE_PATH.stat().st_size, 679402)

    def test_voice_guide_buttons_wired_on_all_screens(self) -> None:
        def _cbs(kb) -> list[str]:
            return [b.callback_data for r in kb.inline_keyboard for b in r if b.callback_data]

        self.assertIn("voice:premium", _cbs(plans_keyboard([], _dummy_t)))
        self.assertIn("voice:topup", _cbs(topup_keyboard([], t=_dummy_t)))
        self.assertIn("voice:bonus", _cbs(free_credits_keyboard(t=_dummy_t)))
        self.assertIn("voice:bonus", _cbs(_streak_keyboard(t=_dummy_t)))
        self.assertIn("voice:bonus", _cbs(_redeem_back_keyboard(t=_dummy_t)))
        self.assertIn("voice:bonus", _cbs(_redeem_prompt_keyboard(t=_dummy_t)))
        self.assertIn("voice:bonus", _cbs(_free_credits_info_keyboard(t=_dummy_t)))
        self.assertIn("voice:bonus", _cbs(lucky_offer_keyboard(is_group=False)))

    async def test_cb_voice_guide_sends_and_caches_in_memory_and_db(self) -> None:
        repos = _FakeRepos()
        msg = SimpleNamespace(
            chat=SimpleNamespace(id=555),
            answer_audio=AsyncMock(return_value=SimpleNamespace(audio=SimpleNamespace(file_id="FID_NEW_PREM"))),
        )
        cb = SimpleNamespace(
            data="voice:premium",
            from_user=SimpleNamespace(id=555),
            message=msg,
            answer=AsyncMock(),
        )

        await cb_voice_guide(cb, repos, t=_dummy_t)  # type: ignore[arg-type]
        self.assertEqual(msg.answer_audio.await_count, 1)
        first_src = msg.answer_audio.call_args_list[0].kwargs["audio"]
        self.assertTrue(hasattr(first_src, "path") and str(first_src.path).endswith("premium_guide.mp3"))
        self.assertIn("premium_guide.mp3", repos.settings[_VOICE_DB_SETTINGS_KEY])  # type: ignore[operator]

        # Clear in-memory cache to prove DB cache serves instant file_id after restart
        _VOICE_FILE_ID_CACHE.clear()
        _VOICE_FILE_ID_SIGS.clear()
        await cb_voice_guide(cb, repos, t=_dummy_t)  # type: ignore[arg-type]
        self.assertEqual(msg.answer_audio.await_count, 2)
        self.assertEqual(msg.answer_audio.call_args_list[1].kwargs["audio"], "FID_NEW_PREM")

    async def test_replaced_file_signature_invalidates_stale_file_id(self) -> None:
        repos = _FakeRepos()
        with tempfile.TemporaryDirectory() as tmp:
            audio_file = Path(tmp) / "guide.mp3"
            audio_file.write_bytes(b"version-1-audio-data")
            msg = SimpleNamespace(
                chat=SimpleNamespace(id=9),
                answer_audio=AsyncMock(
                    side_effect=[
                        SimpleNamespace(audio=SimpleNamespace(file_id="FID_V1")),
                        SimpleNamespace(audio=SimpleNamespace(file_id="FID_V2")),
                    ]
                ),
            )
            ok1 = await _send_promo_audio(
                msg,
                path=audio_file,
                title="Guide",
                performer="Raj Dev",
                caption="cap",
                user_id=9,
                cooldown_seconds=0,
                repos=repos,  # type: ignore[arg-type]
            )
            self.assertTrue(ok1)
            self.assertEqual(msg.answer_audio.await_count, 1)

            # Replace file contents -> stale FID_V1 must be invalidated and re-uploaded
            audio_file.write_bytes(b"version-2-brand-new-audio-payload")
            ok2 = await _send_promo_audio(
                msg,
                path=audio_file,
                title="Guide",
                performer="Raj Dev",
                caption="cap",
                user_id=9,
                cooldown_seconds=0,
                repos=repos,  # type: ignore[arg-type]
            )
            self.assertTrue(ok2)
            second_src = msg.answer_audio.call_args_list[1].kwargs["audio"]
            self.assertTrue(hasattr(second_src, "path"))
            self.assertEqual(repos.settings[_VOICE_DB_SETTINGS_KEY]["guide.mp3"]["file_id"], "FID_V2")  # type: ignore[index]

    async def test_missing_audio_file_shows_safe_alert_without_crash(self) -> None:
        repos = _FakeRepos()
        missing = _BOT_ROOT / "assets" / "audio" / "does_not_exist.mp3"
        msg = SimpleNamespace(chat=SimpleNamespace(id=12), answer_audio=AsyncMock())
        cb = SimpleNamespace(
            data="voice:topup",
            from_user=SimpleNamespace(id=12),
            message=msg,
            answer=AsyncMock(),
        )
        with patch("handlers.user.payments._TOPUP_VOICE_PATH", missing):
            await cb_voice_guide(cb, repos, t=_dummy_t)  # type: ignore[arg-type]
        msg.answer_audio.assert_not_awaited()
        cb.answer.assert_awaited_once_with(_VOICE_UNAVAILABLE_ALERT, show_alert=False)

    async def test_button_only_and_180s_auto_delete_scheduled(self) -> None:
        from services.auto_delete import AUDIO_AUTO_DELETE_SECONDS

        self.assertEqual(AUDIO_AUTO_DELETE_SECONDS, 180)
        repos = _FakeRepos()
        fake_bot = SimpleNamespace(delete_message=AsyncMock())
        sent_obj = SimpleNamespace(
            chat=SimpleNamespace(id=555),
            message_id=777,
            audio=SimpleNamespace(file_id="FID_AUTO_DEL"),
        )
        msg = SimpleNamespace(
            chat=SimpleNamespace(id=555),
            bot=fake_bot,
            answer_audio=AsyncMock(return_value=sent_obj),
        )
        cb = SimpleNamespace(
            data="voice:bonus",
            from_user=SimpleNamespace(id=555),
            bot=fake_bot,
            message=msg,
            answer=AsyncMock(),
        )
        with patch("handlers.user.payments.schedule_ephemeral_delete") as mock_del:
            await cb_voice_guide(cb, repos, t=_dummy_t)  # type: ignore[arg-type]
        mock_del.assert_called_once_with(fake_bot, 555, 777, delay_seconds=180)

        # Fallback to schedule_object_delete when bot ref is absent but sent.delete exists
        sent_no_bot = SimpleNamespace(
            chat=SimpleNamespace(id=556),
            message_id=778,
            audio=SimpleNamespace(file_id="FID_AUTO_DEL_2"),
            delete=AsyncMock(),
        )
        msg_no_bot = SimpleNamespace(
            chat=SimpleNamespace(id=556),
            answer_audio=AsyncMock(return_value=sent_no_bot),
        )
        cb_no_bot = SimpleNamespace(
            data="voice:premium",
            from_user=SimpleNamespace(id=556),
            message=msg_no_bot,
            answer=AsyncMock(),
        )
        with patch("handlers.user.payments.schedule_object_delete") as mock_obj_del:
            await cb_voice_guide(cb_no_bot, repos, t=_dummy_t)  # type: ignore[arg-type]
        mock_obj_del.assert_called_once_with(sent_no_bot, delay_seconds=180, bot=None)


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
