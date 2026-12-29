# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Optional friendly message variation via Gemini Flash REST API with silent fallback."""

from __future__ import annotations

import logging
import re
import time
from collections import deque
from typing import Any

logger = logging.getLogger(__name__)

_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
_CODE_FENCE_RE = re.compile(r"```[\s\S]*?```|`([^`]*)`")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_FORBIDDEN_WORDS_RE = re.compile(
    r"\b(gemini|openai|chatgpt|llm|api|http|https|exception|traceback|error\s+code|429|500|403|401)\b",
    re.IGNORECASE,
)


def sanitize_ai_text(
    raw_text: str,
    *,
    required_substring: str = "",
    max_length: int = 320,
) -> str:
    """Clean model output safely for Telegram HTML; return '' if unusable."""
    if not raw_text or not isinstance(raw_text, str):
        return ""
    cleaned = _CODE_FENCE_RE.sub(lambda m: m.group(1) or "", raw_text)
    cleaned = _HTML_TAG_RE.sub("", cleaned)
    cleaned = cleaned.replace("**", "").replace("__", "").strip().strip('"').strip("'")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned or len(cleaned) < 12:
        return ""
    if "#" in cleaned:
        return ""
    if _FORBIDDEN_WORDS_RE.search(cleaned):
        return ""
    if required_substring:
        req = required_substring.strip().lower()
        if req and req not in cleaned.lower():
            return ""
    if len(cleaned) > max_length:
        cleaned = cleaned[: max_length - 3].rstrip() + "..."
    return cleaned


# --- [ATTRIBUTION NOTICE] Original Creator & Author : Raj Dev (@raj_dev_01) ---

class GeminiMessageService:
    """Lightweight REST client that polishes friendly user messages with silent fallback."""

    def __init__(
        self,
        *,
        api_key: str = "",
        model: str = "gemini-2.5-flash",
        timeout_seconds: float = 4.0,
        max_per_minute: int = 20,
        http_client: Any = None,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._model = (model or "gemini-2.5-flash").strip()
        self._timeout = max(1.0, min(float(timeout_seconds or 4.0), 4.5))
        self._max_per_minute = max(1, int(max_per_minute or 20))
        self._timestamps: deque[float] = deque()
        self._client = http_client

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    def _allow_request(self) -> bool:
        now = time.monotonic()
        while self._timestamps and (now - self._timestamps[0]) > 60.0:
            self._timestamps.popleft()
        if len(self._timestamps) >= self._max_per_minute:
            return False
        self._timestamps.append(now)
        return True

    async def get_friendly_message(
        self,
        key: str,
        default_text: str,
        **context: Any,
    ) -> str:
        """Return a natural rephrasing of default_text, or default_text silently on any error."""
        if not self.is_configured:
            return default_text
        if not self._allow_request():
            logger.debug("Friendly message rate limit reached for key=%s; using default.", key)
            return default_text

        query_val = str(context.get("query") or "").strip()
        prompt = (
            "Rewrite this short Telegram movie bot message naturally in 1-2 polite, friendly "
            "English sentences while preserving the exact meaning"
            + (f" and keeping the exact movie title '{query_val}'" if query_val else "")
            + ". Do NOT use hashtags, code blocks, HTML tags, markdown, or mention AI/models/APIs.\n\n"
            f"Original: {default_text}"
        )

        url = f"{_GEMINI_BASE_URL}/{self._model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": 120},
        }

        owns_client = False
        client = self._client
        try:
            if client is None:
                import httpx

                client = httpx.AsyncClient(timeout=httpx.Timeout(self._timeout))
                owns_client = True

            response = await client.post(url, headers=headers, json=payload)
            status_code = int(getattr(response, "status_code", 0) or 0)
            if status_code != 200:
                logger.warning(
                    "Friendly message service returned HTTP %s for key=%s; falling back silently.",
                    status_code,
                    key,
                )
                return default_text

            data = response.json()
            candidates = data.get("candidates") if isinstance(data, dict) else None
            if not isinstance(candidates, list) or not candidates:
                return default_text
            parts = candidates[0].get("content", {}).get("parts", [])
            raw_reply = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
            cleaned = sanitize_ai_text(raw_reply, required_substring=query_val)
            return cleaned or default_text
        except Exception as exc:
            logger.warning(
                "Friendly message variation skipped (%s) for key=%s; using default text.",
                type(exc).__name__,
                key,
            )
            return default_text
        finally:
            if owns_client and client is not None:
                try:
                    await client.aclose()
                except Exception:
                    pass


_DEFAULT_SERVICE: GeminiMessageService | None = None


def configure_ai_message_service(service: GeminiMessageService | None) -> None:
    global _DEFAULT_SERVICE
    _DEFAULT_SERVICE = service


async def get_friendly_message(key: str, default_text: str, **context: Any) -> str:
    """Module-level convenience wrapper using the configured service or default_text."""
    if _DEFAULT_SERVICE is None:
        return default_text
    return await _DEFAULT_SERVICE.get_friendly_message(key, default_text, **context)

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
