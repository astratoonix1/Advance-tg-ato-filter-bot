# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests verifying safe_edit_callback edits navigation messages in-place."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram.exceptions import TelegramBadRequest

from utils.telegram_ui import safe_edit_callback, safe_edit_caption_or_text, safe_edit_or_send


def _make_msg(*, media_field: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        photo=[object()] if media_field == "photo" else None,
        video=object() if media_field == "video" else None,
        document=object() if media_field == "document" else None,
        animation=object() if media_field == "animation" else None,
        audio=None,
        edit_text=AsyncMock(),
        edit_caption=AsyncMock(),
        answer=AsyncMock(),
    )


class TestSafeEditCallback(unittest.IsolatedAsyncioTestCase):
    async def test_text_message_uses_edit_text_without_answer(self) -> None:
        msg = _make_msg()
        cb = SimpleNamespace(message=msg)
        await safe_edit_callback(cb, "<b>Updated</b>", reply_markup=None)
        msg.edit_text.assert_awaited_once()
        msg.edit_caption.assert_not_awaited()
        msg.answer.assert_not_awaited()

    async def test_media_messages_use_edit_caption_without_answer(self) -> None:
        for field in ("photo", "video", "document", "animation"):
            msg = _make_msg(media_field=field)
            cb = SimpleNamespace(message=msg)
            await safe_edit_callback(cb, "<b>Menu Caption</b>", reply_markup=None)
            msg.edit_caption.assert_awaited_once()
            msg.edit_text.assert_not_awaited()
            msg.answer.assert_not_awaited()

    async def test_message_not_modified_is_ignored_without_new_message(self) -> None:
        msg_txt = _make_msg()
        msg_txt.edit_text = AsyncMock(side_effect=TelegramBadRequest("Bad Request: message is not modified"))
        res1 = await safe_edit_callback(SimpleNamespace(message=msg_txt), "Same text")
        self.assertIs(res1, msg_txt)
        msg_txt.answer.assert_not_awaited()

        msg_anim = _make_msg(media_field="animation")
        msg_anim.edit_caption = AsyncMock(side_effect=TelegramBadRequest("Bad Request: message is not modified"))
        res2 = await safe_edit_callback(SimpleNamespace(message=msg_anim), "Same caption")
        self.assertIs(res2, msg_anim)
        msg_anim.answer.assert_not_awaited()

    async def test_deleted_message_falls_back_to_answer(self) -> None:
        msg = _make_msg()
        msg.edit_text = AsyncMock(side_effect=TelegramBadRequest("Bad Request: message to edit not found"))
        await safe_edit_callback(SimpleNamespace(message=msg), "Recovered")
        msg.edit_text.assert_awaited_once()
        msg.answer.assert_awaited_once()

    async def test_safe_edit_or_send_and_caption_or_text_edit_animation_in_place(self) -> None:
        msg1 = _make_msg(media_field="animation")
        await safe_edit_or_send(SimpleNamespace(message=msg1), "<b>My Profile</b>")
        msg1.edit_caption.assert_awaited_once()
        msg1.answer.assert_not_awaited()

        msg2 = _make_msg(media_field="photo")
        await safe_edit_caption_or_text(SimpleNamespace(message=msg2), "<b>Updated Proof</b>")
        msg2.edit_caption.assert_awaited_once()
        msg2.answer.assert_not_awaited()

    async def test_long_caption_over_1024_falls_back_gracefully(self) -> None:
        msg = _make_msg(media_field="photo")
        await safe_edit_callback(SimpleNamespace(message=msg), "x" * 1100)
        msg.edit_caption.assert_not_awaited()
        msg.answer.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
