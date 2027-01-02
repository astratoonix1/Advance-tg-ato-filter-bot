# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Unit tests for Clone & Index (duplicate skip), low-credit box alerts, and Lucky Bonus Offers."""

from __future__ import annotations

import asyncio
import sys
import types
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_features_v5  # noqa: F401, E402

from config import load_settings  # noqa: E402
from database.repositories import DatabaseRepositories  # noqa: E402
from indexing.worker import IndexingWorker, format_indexing_progress  # noqa: E402
from keyboards.admin_kb import admin_dashboard_keyboard, forward_index_confirm_keyboard  # noqa: E402
from payments.plans import get_topup_pack  # noqa: E402
from payments.workflow import PaymentWorkflow  # noqa: E402
from services.lucky_offer import (  # noqa: E402
    LOW_CREDIT_1_TEXT,
    LOW_CREDIT_2_TEXT,
    apply_lucky_offer_to_pack,
    format_lucky_offer_card,
    maybe_send_low_credit_reminder,
)
from utils.time_utils import utc_now  # noqa: E402


class _FakeUsersCol:
    def __init__(self) -> None:
        self.docs: dict[int, dict] = {}

    async def find_one(self, query: dict, projection=None):
        uid = int(query["user_id"])
        return dict(self.docs[uid]) if uid in self.docs else None

    async def update_one(self, query: dict, update: dict, upsert: bool = False):
        uid = int(query["user_id"])
        doc = self.docs.get(uid)
        if doc is None:
            if not upsert:
                return
            doc = dict(update.get("$setOnInsert", {}))
            doc["user_id"] = uid
            self.docs[uid] = doc
        for k, v in update.get("$set", {}).items():
            if "." in k:
                root_k, sub_k = k.split(".", 1)
                doc.setdefault(root_k, {})[sub_k] = v
            else:
                doc[k] = v


class TestCloneAndIndex(unittest.TestCase):
    def test_duplicate_skipped_without_copy_and_new_file_cloned(self) -> None:
        async def _run() -> None:
            repos = MagicMock()
            repos.get_movie_by_tmdb_id = AsyncMock(return_value=None)
            repos.upsert_movie = AsyncMock(return_value="mv_1")
            repos.insert_file = AsyncMock(return_value=(True, "inserted"))
            repos.update_channel_cursor = AsyncMock()
            tmdb = MagicMock(is_configured=False)
            worker = IndexingWorker(repos, tmdb)

            msg = types.SimpleNamespace(
                chat=types.SimpleNamespace(id=-100111),
                message_id=42,
                caption="Avatar 2009 1080p",
                document=types.SimpleNamespace(
                    file_id="fid_1",
                    file_unique_id="uniq_dup",
                    file_name="Avatar.2009.1080p.mkv",
                    file_size=1024,
                    mime_type="video/x-matroska",
                ),
                video=None,
            )
            bot = MagicMock(copy_message=AsyncMock(return_value=types.SimpleNamespace(message_id=900)))

            # 1. Duplicate -> skip without copy_message or insert_file
            repos.file_exists_by_identity = AsyncMock(return_value=True)
            ok_dup, reason_dup = await worker.clone_and_index_message(bot, msg, dest_channel_id=-100999)
            self.assertFalse(ok_dup)
            self.assertEqual(reason_dup, "duplicate")
            bot.copy_message.assert_not_awaited()
            repos.insert_file.assert_not_awaited()

            # 2. New -> copy_message to DB channel & index cloned message ID
            repos.file_exists_by_identity = AsyncMock(return_value=False)
            ok_new, reason_new = await worker.clone_and_index_message(bot, msg, dest_channel_id=-100999)
            self.assertTrue(ok_new)
            self.assertEqual(reason_new, "cloned")
            bot.copy_message.assert_awaited_once_with(
                chat_id=-100999,
                from_chat_id=-100111,
                message_id=42,
                disable_notification=True,
            )
            inserted_doc = repos.insert_file.call_args.args[0]
            self.assertEqual(inserted_doc["channel_id"], -100999)
            self.assertEqual(inserted_doc["message_id"], 900)

        asyncio.run(_run())

    def test_clone_progress_summary_and_admin_buttons(self) -> None:
        summary = format_indexing_progress(
            job_id="JOB-1",
            channel_id=-100111,
            status="completed",
            current_msg_id=10,
            end_msg_id=10,
            processed=10,
            total_messages=10,
            saved=6,
            duplicates=3,
            non_media=0,
            failed=1,
            elapsed_seconds=5.0,
            clone_mode=True,
        )
        self.assertIn("Clone &amp; Index Completed", summary)
        self.assertIn("Cloned &amp; Saved", summary)
        self.assertIn("Skipped (Duplicates)", summary)
        self.assertIn("Failed", summary)

        dash_cbs = [b.callback_data for row in admin_dashboard_keyboard().inline_keyboard for b in row]
        self.assertIn("index:clone:help", dash_cbs)
        fwd_kb = forward_index_confirm_keyboard(channel_id=-100111, last_msg_id=50, already_db_channel=False)
        fwd_cbs = [b.callback_data for row in fwd_kb.inline_keyboard for b in row]
        self.assertIn("index:clone:-100111:1:50", fwd_cbs)


class TestLowCreditAndLuckyOffer(unittest.TestCase):
    def test_low_credit_2_and_1_reminders(self) -> None:
        async def _run() -> None:
            bot = MagicMock(
                send_message=AsyncMock(return_value=types.SimpleNamespace(chat=types.SimpleNamespace(id=55), message_id=101))
            )
            offer = {
                "lucky_bonus": 9,
                "discount_percent": 15,
                "expiry_minutes": 60,
                "expires_at": utc_now() + timedelta(minutes=60),
                "claimed": False,
            }
            repos = MagicMock(get_or_create_lucky_offer=AsyncMock(return_value=offer))
            settings = types.SimpleNamespace(
                lucky_offer_bonus_min=1,
                lucky_offer_bonus_max=10,
                lucky_offer_discounts=(10, 15, 20),
                lucky_offer_expiry_minutes=60,
            )

            with patch("services.lucky_offer.schedule_object_delete") as mock_del:
                # 5 credits -> silent
                await maybe_send_low_credit_reminder(
                    bot,
                    chat_id=55,
                    user_id=55,
                    tier_info={"tier": "free", "remaining": 5, "extra_searches": 0},
                    repos=repos,
                    settings=settings,
                )
                bot.send_message.assert_not_awaited()

                # 2 credits (Free) -> Low Credit Alert + Premium upsell (no Lucky Offer rolled)
                await maybe_send_low_credit_reminder(
                    bot,
                    chat_id=55,
                    user_id=55,
                    tier_info={"tier": "free", "remaining": 2, "extra_searches": 0},
                    repos=repos,
                    settings=settings,
                )
                self.assertIn(LOW_CREDIT_2_TEXT, bot.send_message.call_args.kwargs["text"])
                self.assertIn("Premium", bot.send_message.call_args.kwargs["text"])
                self.assertEqual(
                    bot.send_message.call_args.kwargs["reply_markup"].inline_keyboard[0][0].text,
                    "💎 Upgrade to Premium",
                )
                repos.get_or_create_lucky_offer.assert_not_awaited()

                # 1 credit (Active Premium) -> Final Credit Alert + Top-Up Upsell + Lucky Offer Card
                await maybe_send_low_credit_reminder(
                    bot,
                    chat_id=55,
                    user_id=55,
                    tier_info={"tier": "premium", "is_premium_active": True, "remaining": 0, "extra_searches": 1},
                    repos=repos,
                    settings=settings,
                )
                sent_1 = bot.send_message.call_args.kwargs
                self.assertIn(LOW_CREDIT_1_TEXT, sent_1["text"])
                self.assertIn("Top-Up Credits", sent_1["text"])
                self.assertIn("𝗟𝗨𝗖𝗞𝗬 𝗢𝗙𝗙𝗘𝗥 𝗨𝗡𝗟𝗢𝗖𝗞𝗘𝗗", sent_1["text"])
                self.assertIn("+9 FREE Searches", sent_1["text"])
                self.assertIn("15% OFF", sent_1["text"])
                self.assertIn("Buy 10 → Get 20 Total!", sent_1["text"])
                self.assertEqual(sent_1["reply_markup"].inline_keyboard[0][0].text, "🎲 Buy with Lucky Offer")
                self.assertEqual(mock_del.call_count, 2)

        asyncio.run(_run())

    def test_lucky_offer_persistence_anti_refresh_and_checkout(self) -> None:
        async def _run() -> None:
            users_col = _FakeUsersCol()
            repos = DatabaseRepositories.__new__(DatabaseRepositories)
            repos.db = {"users": users_col}

            first = await repos.get_or_create_lucky_offer(777, bonus_min=1, bonus_max=10, discount_choices=(10, 15, 20), expiry_minutes=60)
            self.assertGreaterEqual(first["lucky_bonus"], 1)
            self.assertLessEqual(first["lucky_bonus"], 10)
            self.assertIn(first["discount_percent"], (10, 15, 20))

            # Anti-refresh: second call returns identical offer
            second = await repos.get_or_create_lucky_offer(777, bonus_min=1, bonus_max=10, discount_choices=(10, 15, 20), expiry_minutes=60)
            self.assertEqual(first["lucky_bonus"], second["lucky_bonus"])
            self.assertEqual(first["discount_percent"], second["discount_percent"])
            self.assertEqual(first["expires_at"], second["expires_at"])

            # Card & pack math
            from payments.plans import format_topup_showcase_line

            card = format_lucky_offer_card(first)
            self.assertIn(f"Buy 10 → Get {11 + first['lucky_bonus']} Total!", card)
            sample_card = format_lucky_offer_card({"lucky_bonus": 3, "discount_percent": 10, "expiry_minutes": 60})
            self.assertIn("Buy 10 → Get 14 Total!", sample_card)

            # 5 Searches (lowest tier): strictly NO Lucky Offer, display <s>₹6</s> <b>₹5</b>, locked ₹5 & 5 searches
            pack5 = get_topup_pack("topup_5")
            assert pack5 is not None
            priced5 = apply_lucky_offer_to_pack(pack5, first)
            self.assertFalse(priced5["applied"])
            self.assertEqual(priced5["original_price"], 6)
            self.assertEqual(priced5["final_price"], 5)
            self.assertEqual(priced5["lucky_bonus"], 0)
            self.assertEqual(priced5["total_searches"], 5)
            self.assertIn("<s>₹6</s> <b>₹5</b>", format_topup_showcase_line(pack5))

            # 10 Searches: display <s>₹12</s> <b>₹10</b>, never drops below ₹10 even with Lucky discount
            pack10 = get_topup_pack("topup_10")
            assert pack10 is not None
            priced10 = apply_lucky_offer_to_pack(pack10, first)
            self.assertTrue(priced10["applied"])
            self.assertEqual(priced10["original_price"], 12)
            self.assertEqual(priced10["final_price"], 10)
            self.assertEqual(priced10["total_searches"], 11 + first["lucky_bonus"])
            self.assertIn("<s>₹12</s> <b>₹10</b>", format_topup_showcase_line(pack10))

            # 20 Searches: keeps normal discount + Lucky Free
            pack20 = get_topup_pack("topup_20")
            assert pack20 is not None
            priced = apply_lucky_offer_to_pack(pack20, first)
            self.assertTrue(priced["applied"])
            self.assertEqual(priced["total_searches"], 22 + first["lucky_bonus"])
            self.assertLess(priced["final_price"], 20)

            # PaymentWorkflow keeps topup_5 at ₹5 / 5 total without claiming offer
            wf_repos = MagicMock()
            wf_repos.get_active_lucky_offer = AsyncMock(return_value=first)
            created_docs: dict[str, dict] = {}

            async def _create_pay(**kw):
                pid = f"PAY-LUCKY{len(created_docs) + 1}"
                doc = {"payment_id": pid, "status": "pending", **kw}
                created_docs[pid] = doc
                return doc

            wf_repos.create_payment_request = AsyncMock(side_effect=_create_pay)
            wf_repos.log_activity = AsyncMock()
            wf_repos.is_admin = AsyncMock(return_value=True)
            wf_repos.get_payment = AsyncMock(side_effect=lambda pid: created_docs.get(pid))
            wf_repos.update_payment_status = AsyncMock(side_effect=lambda payment_id, new_status, **kw: {**created_docs[payment_id], "status": new_status})
            wf_repos.add_extra_searches = AsyncMock(side_effect=lambda _u, amt: amt)
            wf_repos.mark_lucky_offer_claimed = AsyncMock()

            wf = PaymentWorkflow(wf_repos)
            submitted5 = await wf.submit_request(
                user_id=777,
                plan_id="topup_5",
                proof_file_id="photo_5",
                payment_type="topup",
            )
            self.assertEqual(submitted5["amount"], 5)
            self.assertEqual(submitted5["topup_searches"], 5)
            _, res5 = await wf.approve_payment(payment_id=submitted5["payment_id"], admin_id=1001)
            self.assertEqual(res5["added_searches"], 5)
            wf_repos.mark_lucky_offer_claimed.assert_not_awaited()

            # PaymentWorkflow applies lucky offer on topup_20 submit & credits full bonus total on approve
            submitted = await wf.submit_request(
                user_id=777,
                plan_id="topup_20",
                proof_file_id="photo_123",
                payment_type="topup",
            )
            self.assertEqual(submitted["amount"], priced["final_price"])
            self.assertEqual(submitted["topup_searches"], 22 + first["lucky_bonus"])
            self.assertEqual(submitted["lucky_bonus"], first["lucky_bonus"])

            _, res = await wf.approve_payment(payment_id=submitted["payment_id"], admin_id=1001)
            self.assertEqual(res["added_searches"], 22 + first["lucky_bonus"])
            wf_repos.add_extra_searches.assert_awaited_with(777, 22 + first["lucky_bonus"])
            wf_repos.mark_lucky_offer_claimed.assert_awaited_once_with(777)

            # Claimed offer expires from get_active_lucky_offer
            await repos.mark_lucky_offer_claimed(777)
            self.assertIsNone(await repos.get_active_lucky_offer(777))

        asyncio.run(_run())

    def test_config_lucky_offer_env_defaults(self) -> None:
        with patch.dict("os.environ", {"BOT_TOKEN": "123:abc", "OWNER_ID": "1"}, clear=False):
            cfg = load_settings(validate=False)
        self.assertEqual(cfg.lucky_offer_expiry_minutes, 60)
        self.assertEqual(cfg.lucky_offer_bonus_min, 1)
        self.assertEqual(cfg.lucky_offer_bonus_max, 10)
        self.assertEqual(cfg.lucky_offer_discounts, (10, 15, 20))


if __name__ == "__main__":
    unittest.main()

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
