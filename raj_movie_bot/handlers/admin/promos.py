# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Admin promo code generator command (/genpromo)."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import LinkPreviewOptions, Message
from pymongo.errors import DuplicateKeyError

from database.repositories import DatabaseRepositories
from utils.security import escape_html
from utils.time_utils import format_datetime

router = Router(name="admin_promos")
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)

_USAGE = (
    "<b>🎟 𝗣𝗥𝗢𝗠𝗢 𝗖𝗢𝗗𝗘 𝗨𝗦𝗔𝗚𝗘</b>\n━━━━━━━━━━━━━━━━\n"
    "<code>/genpromo &lt;CODE&gt; &lt;TYPE&gt; &lt;VALUE&gt; &lt;MAX_USES&gt; &lt;EXPIRY_DAYS&gt;</code>\n\n"
    "▸ <code>TYPE</code>: <code>searches</code> (Extra Top-Up) or <code>premium</code> (days)\n"
    "▸ Examples:\n"
    "  <code>/genpromo DIWALI10 searches 10 50 7</code>\n"
    "  <code>/genpromo TONNYFREE premium 3 25 5</code>"
)


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

@router.message(Command("genpromo"))
async def cmd_genpromo(message: Message, repos: DatabaseRepositories) -> None:
    """Create a custom promo/redeem code for Extra Top-Up Searches or Premium days."""
    if not message.from_user:
        return
    parts = (message.text or "").split()
    if len(parts) != 6:
        await message.answer(_USAGE, link_preview_options=_NO_PREVIEW)
        return

    _, raw_code, raw_type, raw_value, raw_max_uses, raw_expiry_days = parts
    try:
        value = int(raw_value)
        max_uses = int(raw_max_uses)
        expiry_days = int(raw_expiry_days)
    except ValueError:
        await message.answer(
            "❌ <code>VALUE</code>, <code>MAX_USES</code>, and <code>EXPIRY_DAYS</code> must be whole numbers.\n\n"
            f"{_USAGE}",
            link_preview_options=_NO_PREVIEW,
        )
        return

    try:
        doc = await repos.create_promo_code(
            code=raw_code,
            reward_type=raw_type,
            reward_value=value,
            max_uses=max_uses,
            expiry_days=expiry_days,
            created_by=message.from_user.id,
        )
    except DuplicateKeyError:
        await message.answer(
            f"⚠️ Promo code <code>{escape_html(raw_code.upper())}</code> already exists. Choose a different code.",
            link_preview_options=_NO_PREVIEW,
        )
        return
    except ValueError as exc:
        await message.answer(
            f"❌ {escape_html(exc)}\n\n{_USAGE}",
            link_preview_options=_NO_PREVIEW,
        )
        return

    reward_label = (
        f"{doc['reward_value']} Extra Top-Up Searches"
        if doc["reward_type"] == "searches"
        else f"{doc['reward_value']} Day(s) of Premium"
    )
    await message.answer(
        "<b>✅ 𝗣𝗥𝗢𝗠𝗢 𝗖𝗢𝗗𝗘 𝗖𝗥𝗘𝗔𝗧𝗘𝗗</b>\n━━━━━━━━━━━━━━━━\n"
        f"▸ Code: <code>{escape_html(doc['code'])}</code>\n"
        f"▸ Reward: <b>{escape_html(reward_label)}</b>\n"
        f"▸ Max Uses: <b>{doc['max_uses']}</b>\n"
        f"▸ Expires: <b>{escape_html(format_datetime(doc.get('expires_at')))}</b>\n\n"
        f"Users can redeem with: <code>/redeem {escape_html(doc['code'])}</code>",
        link_preview_options=_NO_PREVIEW,
    )

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
