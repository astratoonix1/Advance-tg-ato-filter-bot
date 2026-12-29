# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin broadcast and authorized announcement forwarding command."""

from __future__ import annotations

from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import Message

from services.broadcaster import BroadcasterService

router = Router(name="admin_broadcast")


@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message, bot: Bot, broadcaster: BroadcasterService) -> None:
    """Reply to any message with /broadcast [forward] to send it to all active users."""
    if not message.reply_to_message:
        await message.answer(
            "Reply to the announcement message with:\n"
            "<code>/broadcast</code> (copy message)\n"
            "<code>/broadcast forward</code> (forward announcement)"
        )
        return
    parts = (message.text or "").split()
    forward = len(parts) >= 2 and parts[1].lower() in ("forward", "fwd")
    status_msg = await message.answer("📣 Broadcast started...")
    report = await broadcaster.broadcast_message(
        bot=bot,
        source_message=message.reply_to_message,
        admin_id=message.from_user.id,
        forward=forward,
    )
    await status_msg.edit_text(
        f"✅ <b>Broadcast Complete</b> (<code>{report['broadcast_id']}</code>)\n\n"
        f"• Targets: <b>{report['total']}</b>\n"
        f"• Delivered: <b>{report['sent']}</b>\n"
        f"• Blocked: <b>{report['blocked']}</b>\n"
        f"• Failed: <b>{report['failed']}</b>"
    )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
