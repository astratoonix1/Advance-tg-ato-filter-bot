# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Gemini AI Support Assistant (Bot Help Only — No Movie Suggestions, Key Rotation, Tier Cooldowns)."""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Sequence

from utils.time_utils import format_duration

logger = logging.getLogger(__name__)

_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

FREE_AI_COOLDOWN_SECONDS = 3600   # 1 hour
PREMIUM_AI_COOLDOWN_SECONDS = 30  # 30 seconds

TONNY_SYSTEM_PROMPT = (
    "You are Tonny, an Advance Auto-Filter Bot created by Raj Dev. "
    "You ONLY help users understand how to use this Telegram bot (searching, requesting, credits, "
    "Free Trial, Premium plans, Stream Online, Font Style, language settings, daily bonus, referral). "
    "STRICT RULES:\n"
    "1. NEVER suggest, recommend, or list movies or web series.\n"
    "2. NEVER leak source code, Python filenames, database internals, env variable names, or API details.\n"
    "3. NEVER give scary warnings or lectures using words like 'illegal', 'pirated', 'copyright', or 'ban ho jaoge'.\n"
    "4. Keep replies short (1-3 crisp sentences), chill, friendly, and a little witty/fun in the user's language "
    "(English / Hinglish / Hindi / Bengali / Assamese). If a user teases or is rude, reply playfully with light "
    "witty banter (never use severe slurs, hate speech, or explicit abuse).\n"
    "5. When asked how to search, download, or use the bot, give simple direct steps:\n"
    "   - Type the exact movie or series name.\n"
    "   - Tap the button to get the file or Stream Online.\n"
    "   - If not found, tap the Request button."
)

_MENTION_HELP_KEYWORDS_RE = re.compile(
    r"\b("
    r"kaise|kese|kahan|kaha|kidhar|kyun|kyu|kya|batao|bata|samjhao|madad|help|guide|tutorial|"
    r"download|stream|credits?|quota|premium|trial|plan|topup|top-up|referral|invite|bonus|redeem|"
    r"font|style|profile|account|language|bhasha|command|start|tonny|bot|owner|admin|request|"
    r"how\s+to|how\s+does|how\s+do|where\s+is|why\s+is|not\s+working|kaam\s+karta|chalata"
    r")\b",
    re.IGNORECASE,
)

_STRICT_HELP_PHRASES_RE = re.compile(
    r"\b("
    r"kaise\s+kaam|kaise\s+download|download\s+nahi|nahi\s+chal\s+raha|nahi\s+mil\s+raha|"
    r"bot\s+kaise|step\s+by\s+step|how\s+to\s+use|how\s+to\s+download|not\s+working|"
    r"premium\s+kaise|credits?\s+kaise|request\s+kaise|kaise\s+use|kaise\s+milega|"
    r"kaise\s+kare|kaise\s+karu|how\s+does\s+this|how\s+do\s+i|free\s+trial\s+kaise|"
    r"stream\s+kaise|top\s*up\s+kaise|referral\s+kaise|language\s+kaise|bot\s+kaam\s+nahi|"
    r"file\s+nahi\s+mil"
    r")\b",
    re.IGNORECASE,
)

_FALLBACK_REPLIES: tuple[str, ...] = (
    "Abhi AI server thoda busy hai boss — simple step: movie ka exact naam likho, ya /help daba kar saare features dekh lo! 😎",
    "Arre thoda chill kar, AI abhi coffee break pe hai. Menu se 'My Profile', 'Premium', ya '/help' use kar le! ⚡",
)


_EMOJI_RE = re.compile(
    "["
    "\U0001F1E6-\U0001F1FF"  # regional indicator flags
    "\U0001F300-\U0001F5FF"  # misc symbols & pictographs
    "\U0001F600-\U0001F64F"  # emoticons
    "\U0001F680-\U0001F6FF"  # transport & map symbols
    "\U0001F700-\U0001F77F"  # alchemical symbols
    "\U0001F780-\U0001F7FF"  # geometric shapes extended
    "\U0001F800-\U0001F8FF"  # supplemental arrows-c
    "\U0001F900-\U0001F9FF"  # supplemental symbols & pictographs
    "\U0001FA00-\U0001FAFF"  # chess & symbols extended-a
    "\u203C\u2049"           # double exclamation / excl-question
    "\u20E3"                 # combining enclosing keycap
    "\u231A-\u231B"          # watch, hourglass
    "\u23E9-\u23F3"          # media/timer symbols
    "\u23F8-\u23FA"          # play/stop/record symbols
    "\u2600-\u26FF"          # miscellaneous symbols
    "\u2700-\u27BF"          # dingbats
    "\u2934-\u2935"          # curved arrows
    "\u2B05-\u2B07"          # directional arrows
    "\u2B1B-\u2B1C"          # black/white large squares
    "\u2B50\u2B55"           # star, heavy circle
    "]",
    flags=re.UNICODE,
)


def contains_emoji(text: str) -> bool:
    """Return True if text contains any standard Unicode emoji character."""
    if not text:
        return False
    return bool(_EMOJI_RE.search(text))


def is_bot_help_query(
    text: str,
    *,
    is_group: bool = False,
    is_reply_to_bot: bool = False,
    is_mentioned: bool = False,
) -> bool:
    """Detect whether a message should route to Tonny AI Support instead of movie search.

    For explicit group @mentions or replies to the bot, normal help keywords trigger AI directly.
    For unmentioned/fallback checks (after DB returns 0 hits), a strict rule requires at least
    4 words AND either a '?' or a clear multi-word help phrase so movie names never false-trigger.
    """
    cleaned = (text or "").strip()
    if not cleaned or cleaned.startswith("/") or len(cleaned) < 4:
        return False

    words = cleaned.split()
    if is_group and (is_reply_to_bot or is_mentioned):
        if "?" in cleaned and len(words) >= 3:
            return True
        return bool(_MENTION_HELP_KEYWORDS_RE.search(cleaned))

    # Strict fallback / unmentioned check: never trigger on 1-3 word queries
    if len(words) < 4:
        return False
    if "?" in cleaned:
        return True
    return bool(_STRICT_HELP_PHRASES_RE.search(cleaned))


def sanitize_support_reply(text: str, *, max_len: int = 600) -> str:
    """Clean model output and strip accidental internal code/path leaks."""
    cleaned = (text or "").strip()
    cleaned = re.sub(r"```.*?```", "", cleaned, flags=re.DOTALL).strip()
    cleaned = re.sub(r"\b[\w/]+\.(py|env|json|yaml|yml)\b", "[bot]", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class GeminiSupportService:
    """Stateless Gemini REST client with round-robin multi-key rotation and tier cooldowns."""

    def __init__(
        self,
        *,
        api_keys: Sequence[str] = (),
        api_key: str = "",
        model: str = "gemini-2.5-flash",
        timeout_seconds: float = 6.0,
        http_client: Any = None,
    ) -> None:
        keys = [str(k).strip() for k in api_keys if str(k).strip()]
        if not keys and (api_key or "").strip():
            keys = [(api_key or "").strip()]
        self._api_keys: tuple[str, ...] = tuple(dict.fromkeys(keys))
        self._model = (model or "gemini-2.5-flash").strip() or "gemini-2.5-flash"
        self._timeout = max(1.0, min(float(timeout_seconds or 6.0), 10.0))
        self._client = http_client
        self._key_cursor = 0
        self._last_used: dict[int, float] = {}

    @property
    def is_configured(self) -> bool:
        return bool(self._api_keys)

    def _next_key_order(self) -> list[str]:
        if not self._api_keys:
            return []
        start = self._key_cursor % len(self._api_keys)
        self._key_cursor = (self._key_cursor + 1) % len(self._api_keys)
        return list(self._api_keys[start:] + self._api_keys[:start])

    def check_cooldown(
        self,
        user_id: int,
        *,
        is_premium: bool = False,
        now: float | None = None,
    ) -> tuple[bool, int]:
        """Return (allowed, remaining_seconds) based on Free (3600s) vs Premium (30s) tier."""
        current = time.monotonic() if now is None else float(now)
        uid = int(user_id)
        cooldown = PREMIUM_AI_COOLDOWN_SECONDS if is_premium else FREE_AI_COOLDOWN_SECONDS
        last_ts = self._last_used.get(uid)
        if last_ts is None:
            return True, 0
        elapsed = current - last_ts
        if elapsed >= cooldown:
            return True, 0
        return False, max(1, int(cooldown - elapsed))

    def format_cooldown_message(self, remaining_seconds: int, *, is_premium: bool = False) -> str:
        wait_str = format_duration(remaining_seconds)
        if is_premium:
            return f"⏳ Easy boss! Next AI reply in <b>{wait_str}</b> (Premium 30s cooldown)."
        return (
            f"⏳ Free AI cooldown active! Next AI reply in <b>{wait_str}</b>.\n"
            "💎 Upgrade to Premium for a super-fast <b>30s</b> AI cooldown."
        )

    def reset_cooldowns(self) -> None:
        self._last_used.clear()

    async def ask(
        self,
        user_id: int,
        user_text: str,
        *,
        is_premium: bool = False,
        now: float | None = None,
    ) -> dict[str, Any]:
        """Answer a bot-help query with cooldown check, key rotation, and graceful fallback.

        Returns {"ok": bool, "text": str, "cooldown": bool, "remaining": int, "fallback": bool}.
        """
        if not self.is_configured:
            return {"ok": False, "text": "", "cooldown": False, "remaining": 0, "fallback": False}

        current = time.monotonic() if now is None else float(now)
        allowed, remaining = self.check_cooldown(user_id, is_premium=is_premium, now=current)
        if not allowed:
            return {
                "ok": False,
                "text": self.format_cooldown_message(remaining, is_premium=is_premium),
                "cooldown": True,
                "remaining": remaining,
                "fallback": False,
            }

        self._last_used[int(user_id)] = current
        url = f"{_GEMINI_BASE_URL}/{self._model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": TONNY_SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": (user_text or "").strip()[:500]}]}],
            "generationConfig": {"temperature": 0.75, "maxOutputTokens": 180},
        }

        owns_client = False
        client = self._client
        try:
            if client is None:
                import httpx

                client = httpx.AsyncClient(timeout=httpx.Timeout(self._timeout))
                owns_client = True

            for key in self._next_key_order():
                headers = {
                    "Content-Type": "application/json",
                    "x-goog-api-key": key,
                }
                try:
                    response = await client.post(url, headers=headers, json=payload)
                    status_code = int(getattr(response, "status_code", 0) or 0)
                    if status_code == 429 or status_code >= 500:
                        logger.warning("Gemini support returned HTTP %s; rotating key.", status_code)
                        continue
                    if status_code != 200:
                        logger.warning("Gemini support returned HTTP %s; using fallback.", status_code)
                        break
                    data = response.json()
                    candidates = data.get("candidates") if isinstance(data, dict) else None
                    if not candidates:
                        break
                    parts = (candidates[0].get("content") or {}).get("parts") or []
                    raw_reply = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict))
                    clean_reply = sanitize_support_reply(raw_reply)
                    if clean_reply:
                        return {
                            "ok": True,
                            "text": clean_reply,
                            "cooldown": False,
                            "remaining": 0,
                            "fallback": False,
                        }
                except Exception as exc:
                    logger.warning("Gemini support request error (%s); rotating/falling back.", type(exc).__name__)
                    continue
        finally:
            if owns_client and client is not None:
                try:
                    await client.aclose()
                except Exception:
                    pass

        fallback = _FALLBACK_REPLIES[int(user_id) % len(_FALLBACK_REPLIES)]
        return {"ok": True, "text": fallback, "cooldown": False, "remaining": 0, "fallback": True}


# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
