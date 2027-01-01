# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for screenshot-first payment flow, boxed optional UTR follow-up, and 10-block gateway progress tracker."""

from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter

from config import Settings
from handlers.admin.payments import cb_review_payment
from handlers.user.payments import (
    OPTIONAL_UTR_FOLLOWUP_TEXT,
    PaymentForm,
    _extract_optional_utr,
    _is_optional_utr_message,
    handle_optional_utr,
    handle_payment_reference,
)
from payments.workflow import PaymentWorkflow
from services.payment_progress import (
    HEADER_APPROVED,
    HEADER_FINAL_HOLD,
    HEADER_PROCESSING,
    HEADER_REJECTED,
    PROGRESS_SCHEDULE,
    cancel_payment_progress,
    finalize_payment_progress_message,
    format_block_progress_bar,
    format_payment_progress_text,
    has_active_progress,
    start_payment_progress_animation,
)


def _make_settings() -> Settings:
    return Settings(
        bot_token="123456:FAKE",
        owner_id=1001,
        owner_name="Owner",
        owner_username="owner_handle",
        admin_ids=(1002,),
        mongo_uri="mongodb://localhost:27017",
        mongo_db_name="test_db",
    )


class _FakeRepos:
    def __init__(self) -> None:
        self.admins = {1001, 1002}
        self.plans = {
            "plan_30d": {
                "plan_id": "plan_30d",
                "name": "Monthly — 30 Days",
                "duration_days": 30,
                "price": 119,
                "currency": "INR",
                "daily_search_limit": 20,
                "active": True,
            }
        }
        self.payments: dict[str, dict] = {}
        self.premium: dict[int, dict] = {}
        self.extra_searches: dict[int, int] = {}
        self.logs: list[dict] = []

    async def is_admin(self, user_id: int) -> bool:
        return int(user_id) in self.admins

    async def get_plan(self, plan_id: str):
        return self.plans.get(plan_id)

    async def create_payment_request(self, **kwargs):
        pid = f"PAY-V18{len(self.payments) + 1:04d}"
        clean_ref = str(kwargs.get("reference_id") or "").strip()
        doc = {
            "payment_id": pid,
            "status": "pending",
            "utr": clean_ref,
            "status_chat_id": int(kwargs.get("status_chat_id") or 0),
            "status_message_id": int(kwargs.get("status_message_id") or 0),
            **kwargs,
        }
        self.payments[pid] = doc
        return doc

    async def get_payment(self, payment_id: str):
        return self.payments.get(payment_id)

    async def update_payment_tracker(self, *, payment_id: str, status_chat_id: int, status_message_id: int) -> None:
        doc = self.payments.get(payment_id)
        if doc:
            doc["status_chat_id"] = int(status_chat_id)
            doc["status_message_id"] = int(status_message_id)

    async def update_payment_utr(self, *, payment_id: str, user_id: int, reference_id: str):
        doc = self.payments.get(payment_id)
        if not doc or doc["status"] != "pending" or int(doc["user_id"]) != int(user_id):
            return None
        doc["reference_id"] = reference_id
        doc["utr"] = reference_id
        return doc

    async def get_latest_pending_payment_without_utr(self, user_id: int):
        matches = [
            p for p in self.payments.values()
            if int(p["user_id"]) == int(user_id) and p["status"] == "pending" and not p.get("reference_id")
        ]
        return matches[-1] if matches else None

    async def update_payment_status(self, *, payment_id: str, new_status: str, reviewed_by: int, review_note: str = ""):
        doc = self.payments.get(payment_id)
        if not doc or doc["status"] != "pending":
            return None
        doc["status"] = new_status
        doc["reviewed_by"] = reviewed_by
        doc["review_note"] = review_note
        return doc

    async def grant_premium(self, **kwargs):
        self.premium[int(kwargs["user_id"])] = kwargs
        return kwargs

    async def add_extra_searches(self, user_id: int, amount: int) -> int:
        uid = int(user_id)
        self.extra_searches[uid] = self.extra_searches.get(uid, 0) + int(amount)
        return self.extra_searches[uid]

    async def log_activity(self, event_type: str, message: str, **kwargs):
        self.logs.append({"event_type": event_type, "message": message, **kwargs})


class _FakeFSMContext:
    def __init__(self, initial_data: dict | None = None) -> None:
        self.state = None
        self.data: dict = dict(initial_data or {})

    async def set_state(self, state) -> None:
        self.state = state

    async def update_data(self, **kwargs) -> None:
        self.data.update(kwargs)

    async def get_data(self) -> dict:
        return dict(self.data)

    async def clear(self) -> None:
        self.state = None
        self.data.clear()


class _FakeLogChannel:
    enabled = False

    async def log_event(self, *args, **kwargs) -> None:
        pass


class _FakeMessage:
    def __init__(
        self,
        *,
        text: str = "",
        caption: str = "",
        photo: list | None = None,
        user_id: int = 5001,
        chat_id: int = 5001,
        chat_type: str = "private",
    ) -> None:
        self.text = text
        self.caption = caption
        self.photo = photo
        self.from_user = SimpleNamespace(id=user_id, first_name="Raj")
        self.chat = SimpleNamespace(id=chat_id, type=chat_type)
        self.replies: list[str] = []
        self._next_msg_id = 700

    async def answer(self, text: str, **kwargs):
        self.replies.append(text)
        mid = self._next_msg_id
        self._next_msg_id += 1
        return SimpleNamespace(message_id=mid, chat=self.chat)


class TestProgressBarAndFormatting(unittest.TestCase):
    def test_exact_10_block_bars_and_schedule(self) -> None:
        expected_bars = {
            0: "░░░░░░░░░░",
            10: "▓░░░░░░░░░",
            20: "▓▓░░░░░░░░",
            30: "▓▓▓░░░░░░░",
            40: "▓▓▓▓░░░░░░",
            50: "▓▓▓▓▓░░░░░",
            60: "▓▓▓▓▓▓░░░░",
            70: "▓▓▓▓▓▓▓░░░",
            80: "▓▓▓▓▓▓▓▓░░",
            90: "▓▓▓▓▓▓▓▓▓░",
            99: "▓▓▓▓▓▓▓▓▓░",
            100: "▓▓▓▓▓▓▓▓▓▓",
        }
        for pct, expected in expected_bars.items():
            bar = format_block_progress_bar(pct)
            self.assertEqual(len(bar), 10)
            self.assertEqual(bar, expected, f"Mismatch at {pct}%")

        # Verify exact requested schedule timings and labels
        self.assertEqual(
            PROGRESS_SCHEDULE,
            (
                (10.0, 10, "Screenshot received"),
                (30.0, 20, "Scanning payment proof"),
                (60.0, 30, "Checking receiver details"),
                (180.0, 40, "Matching transaction"),
                (300.0, 50, "Cross-checking reference"),
                (300.0, 60, "Syncing payment ledger"),
                (600.0, 70, "Security audit check"),
                (600.0, 80, "Queueing admin desk"),
                (600.0, 90, "Almost ready for approval"),
                (600.0, 99, "Admin final verification pending..."),
            ),
        )

    def test_gateway_headers_and_stage_text(self) -> None:
        t_0 = format_payment_progress_text(payment_id="PAY-1234", percent=0, status="pending")
        self.assertIn(HEADER_PROCESSING, t_0)
        self.assertIn("░░░░░░░░░░  0%", t_0)
        self.assertIn("Initializing request...", t_0)
        self.assertIn("PAY-1234", t_0)
        self.assertIn("▸", t_0)
        self.assertIn("╔══", t_0)

        t_50 = format_payment_progress_text(payment_id="PAY-1234", percent=50, status="pending")
        self.assertIn(HEADER_PROCESSING, t_50)
        self.assertIn("▓▓▓▓▓░░░░░  50%", t_50)
        self.assertIn("Cross-checking reference", t_50)

        t_99 = format_payment_progress_text(payment_id="PAY-1234", percent=99, status="pending")
        self.assertIn(HEADER_FINAL_HOLD, t_99)
        self.assertIn("▓▓▓▓▓▓▓▓▓░  99%", t_99)
        self.assertIn("Admin final verification pending...", t_99)

        t_ok = format_payment_progress_text(payment_id="PAY-1234", percent=100, status="approved")
        self.assertIn(HEADER_APPROVED, t_ok)
        self.assertIn("▓▓▓▓▓▓▓▓▓▓  100%", t_ok)

        t_no = format_payment_progress_text(payment_id="PAY-1234", percent=0, status="rejected")
        self.assertIn(HEADER_REJECTED, t_no)


class TestOptionalUTRFilter(unittest.TestCase):
    def test_extract_and_filter_utr_without_blocking_movies(self) -> None:
        self.assertEqual(_extract_optional_utr("412345678901"), "412345678901")
        self.assertEqual(_extract_optional_utr("UTR: 412345678901"), "412345678901")
        self.assertEqual(_extract_optional_utr("UPI123456789"), "UPI123456789")
        # Movie names and commands must NOT match
        self.assertEqual(_extract_optional_utr("Pushpa 2"), "")
        self.assertEqual(_extract_optional_utr("Avatar"), "")
        self.assertEqual(_extract_optional_utr("1917"), "")
        self.assertEqual(_extract_optional_utr("/start"), "")

        self.assertTrue(_is_optional_utr_message(_FakeMessage(text="412345678901")))  # type: ignore[arg-type]
        self.assertFalse(_is_optional_utr_message(_FakeMessage(text="Pushpa 2")))  # type: ignore[arg-type]
        self.assertFalse(_is_optional_utr_message(_FakeMessage(text="412345678901", chat_type="supergroup")))  # type: ignore[arg-type]


class TestScreenshotFirstAndAdminReview(unittest.TestCase):
    def test_text_without_photo_prompts_for_screenshot(self) -> None:
        async def _run() -> None:
            repos = _FakeRepos()
            wf = PaymentWorkflow(repos)  # type: ignore[arg-type]
            state = _FakeFSMContext({"plan_id": "plan_30d", "payment_type": "premium"})
            bot = SimpleNamespace(send_photo=AsyncMock(), send_message=AsyncMock(), edit_message_text=AsyncMock())
            msg = _FakeMessage(text="412345678901")  # no photo

            await handle_payment_reference(
                msg,  # type: ignore[arg-type]
                state,  # type: ignore[arg-type]
                bot,  # type: ignore[arg-type]
                _make_settings(),
                repos,  # type: ignore[arg-type]
                wf,
                _FakeLogChannel(),  # type: ignore[arg-type]
                lambda k, **kw: k,
            )
            self.assertEqual(len(repos.payments), 0)
            self.assertIn("screenshot", msg.replies[-1].lower())
            self.assertEqual(bot.send_photo.await_count, 0)

        asyncio.run(_run())

    def test_screenshot_submits_without_utr_and_optional_utr_updates_record(self) -> None:
        async def _run() -> None:
            repos = _FakeRepos()
            wf = PaymentWorkflow(repos)  # type: ignore[arg-type]
            settings = _make_settings()
            state = _FakeFSMContext({"plan_id": "plan_30d", "payment_type": "premium"})
            bot = SimpleNamespace(
                send_photo=AsyncMock(),
                send_message=AsyncMock(),
                edit_message_text=AsyncMock(),
            )
            photo = [SimpleNamespace(file_id="PHOTO_PROOF_123")]
            msg = _FakeMessage(photo=photo, user_id=5001, chat_id=5001)

            await handle_payment_reference(
                msg,  # type: ignore[arg-type]
                state,  # type: ignore[arg-type]
                bot,  # type: ignore[arg-type]
                settings,
                repos,  # type: ignore[arg-type]
                wf,
                _FakeLogChannel(),  # type: ignore[arg-type]
                lambda k, **kw: k,
            )

            # Payment created immediately with empty UTR and tracker coords saved
            self.assertEqual(len(repos.payments), 1)
            pay = next(iter(repos.payments.values()))
            pid = pay["payment_id"]
            self.assertEqual(pay["status"], "pending")
            self.assertEqual(pay["reference_id"], "")
            self.assertEqual(pay["utr"], "")
            self.assertEqual(pay["proof_file_id"], "PHOTO_PROOF_123")
            self.assertEqual(pay["status_chat_id"], 5001)
            self.assertEqual(pay["status_message_id"], 700)

            # Initial 0% gateway tracker sent first, then exact boxed English optional UTR prompt
            self.assertGreaterEqual(len(msg.replies), 2)
            self.assertIn(HEADER_PROCESSING, msg.replies[0])
            self.assertIn("░░░░░░░░░░  0%", msg.replies[0])
            self.assertIn("Initializing request...", msg.replies[0])
            self.assertEqual(msg.replies[1], OPTIONAL_UTR_FOLLOWUP_TEXT)
            self.assertIn("┌─ Optional Step ─────────┐", msg.replies[1])
            self.assertIn("speed up verification", msg.replies[1])

            # Admins received screenshot + notification immediately
            self.assertEqual(bot.send_photo.await_count, len(settings.all_admin_ids))

            # Progress animation task is active and cancellable
            self.assertTrue(has_active_progress(pid))
            self.assertEqual(state.state, PaymentForm.waiting_optional_utr)

            # User sends optional UTR later -> updates pending payment & notifies admins
            utr_msg = _FakeMessage(text="412345678901", user_id=5001, chat_id=5001)
            await handle_optional_utr(
                utr_msg,  # type: ignore[arg-type]
                state,  # type: ignore[arg-type]
                bot,  # type: ignore[arg-type]
                settings,
                repos,  # type: ignore[arg-type]
                _FakeLogChannel(),  # type: ignore[arg-type]
            )
            self.assertEqual(pay["reference_id"], "412345678901")
            self.assertEqual(pay["utr"], "412345678901")
            self.assertIsNone(state.state)
            self.assertEqual(bot.send_message.await_count, len(settings.all_admin_ids))
            self.assertIn("412345678901", bot.send_message.call_args_list[0].args[1])

            cancel_payment_progress(pid)

        asyncio.run(_run())

    def test_exact_schedule_animation_and_admin_approve_reject_finalize(self) -> None:
        async def _run() -> None:
            repos = _FakeRepos()
            wf = PaymentWorkflow(repos)  # type: ignore[arg-type]
            edited_texts: list[str] = []

            async def _fake_edit(**kwargs):
                edited_texts.append(kwargs["text"])

            bot = SimpleNamespace(
                edit_message_text=AsyncMock(side_effect=_fake_edit),
                send_message=AsyncMock(),
            )

            pay = await wf.submit_request(
                user_id=6001,
                plan_id="plan_30d",
                reference_id="",
                proof_file_id="PROOF_6001",
            )
            pid = pay["payment_id"]
            await repos.update_payment_tracker(payment_id=pid, status_chat_id=6001, status_message_id=901)

            task = start_payment_progress_animation(
                bot,  # type: ignore[arg-type]
                payment_id=pid,
                chat_id=6001,
                message_id=901,
                delay_scale=0.0,
                repos=repos,
            )
            assert task is not None
            await task

            # All 10 scheduled milestones executed cleanly ending at 99% hold header
            self.assertEqual(len(edited_texts), len(PROGRESS_SCHEDULE))
            for idx, (_, pct, label) in enumerate(PROGRESS_SCHEDULE):
                self.assertIn(f"{pct}%", edited_texts[idx])
                self.assertIn(label, edited_texts[idx])
            self.assertIn(HEADER_FINAL_HOLD, edited_texts[-1])
            self.assertIn("▓▓▓▓▓▓▓▓▓░  99%", edited_texts[-1])

            # Start another task and approve via admin callback -> cancels task & edits to 100%
            start_payment_progress_animation(
                bot,  # type: ignore[arg-type]
                payment_id=pid,
                chat_id=6001,
                message_id=901,
                delay_scale=1.0,
            )
            self.assertTrue(has_active_progress(pid))

            cb_ok = SimpleNamespace(
                data=f"payadm:ok:{pid}",
                from_user=SimpleNamespace(id=1001),
                message=SimpleNamespace(caption="review", text="", edit_caption=AsyncMock(), edit_text=AsyncMock()),
                answer=AsyncMock(),
            )
            with patch("handlers.admin.payments.safe_edit_caption_or_text", new=AsyncMock()):
                await cb_review_payment(cb_ok, bot, wf)  # type: ignore[arg-type]

            self.assertFalse(has_active_progress(pid))
            self.assertIn(HEADER_APPROVED, edited_texts[-1])
            self.assertIn("▓▓▓▓▓▓▓▓▓▓  100%", edited_texts[-1])
            self.assertEqual(bot.send_message.await_count, 0)

            # Second payment -> admin reject cancels task & edits to Rejected
            pay2 = await wf.submit_request(
                user_id=6002,
                plan_id="plan_30d",
                reference_id="",
                proof_file_id="PROOF_6002",
            )
            pid2 = pay2["payment_id"]
            await repos.update_payment_tracker(payment_id=pid2, status_chat_id=6002, status_message_id=902)
            start_payment_progress_animation(
                bot,  # type: ignore[arg-type]
                payment_id=pid2,
                chat_id=6002,
                message_id=902,
                delay_scale=1.0,
            )
            self.assertTrue(has_active_progress(pid2))

            cb_no = SimpleNamespace(
                data=f"payadm:no:{pid2}",
                from_user=SimpleNamespace(id=1001),
                message=SimpleNamespace(caption="review", text="", edit_caption=AsyncMock(), edit_text=AsyncMock()),
                answer=AsyncMock(),
            )
            with patch("handlers.admin.payments.safe_edit_caption_or_text", new=AsyncMock()):
                await cb_review_payment(cb_no, bot, wf)  # type: ignore[arg-type]

            self.assertFalse(has_active_progress(pid2))
            self.assertIn(HEADER_REJECTED, edited_texts[-1])
            self.assertEqual(bot.send_message.await_count, 0)

        asyncio.run(_run())

    def test_edit_errors_handled_safely(self) -> None:
        def _make_bad_req(msg: str) -> TelegramBadRequest:
            try:
                return TelegramBadRequest(method=SimpleNamespace(), message=msg)  # type: ignore[call-arg]
            except TypeError:
                return TelegramBadRequest(msg)  # type: ignore[call-arg]

        def _make_retry(retry_after: int = 1) -> TelegramRetryAfter:
            try:
                return TelegramRetryAfter(method=SimpleNamespace(), message="Flood control", retry_after=retry_after)  # type: ignore[call-arg]
            except TypeError:
                exc = TelegramRetryAfter("Flood control")  # type: ignore[call-arg]
                setattr(exc, "retry_after", retry_after)
                return exc

        async def _run() -> None:
            bot_deleted = SimpleNamespace(
                edit_message_text=AsyncMock(side_effect=_make_bad_req("Bad Request: message to edit not found"))
            )
            ok = await finalize_payment_progress_message(
                bot_deleted,  # type: ignore[arg-type]
                payment_id="PAY-GONE",
                chat_id=123,
                message_id=456,
                approved=True,
            )
            self.assertFalse(ok)

            bot_same = SimpleNamespace(
                edit_message_text=AsyncMock(side_effect=_make_bad_req("Bad Request: message is not modified"))
            )
            ok_same = await finalize_payment_progress_message(
                bot_same,  # type: ignore[arg-type]
                payment_id="PAY-SAME",
                chat_id=123,
                message_id=456,
                approved=True,
            )
            self.assertTrue(ok_same)

            from services.payment_progress import _safe_edit_progress_message

            call_count = 0

            async def _retry_once(**kwargs):
                nonlocal call_count
                call_count += 1
                if call_count == 1:
                    raise _make_retry(1)

            bot_flood = SimpleNamespace(edit_message_text=AsyncMock(side_effect=_retry_once))
            with patch("services.payment_progress.asyncio.sleep", new=AsyncMock()):
                res = await _safe_edit_progress_message(bot_flood, 123, 456, "hello")  # type: ignore[arg-type]
            self.assertTrue(res)
            self.assertEqual(call_count, 2)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
