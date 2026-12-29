"""Canonical creator attribution for Raj Movie Bot — Ultimate Pro Max Edition.

Official Creator / Developer: Raj (@raj_dev_01)
Telegram Profile: https://t.me/raj_dev_01
"""

from __future__ import annotations

__author__ = "@raj_dev_01"
__creator_url__ = "https://t.me/raj_dev_01"

DEVELOPER_NAME = "Raj"
DEVELOPER_HANDLE = "raj_dev_01"
DEVELOPER_USERNAME = "@raj_dev_01"
DEVELOPER_URL = "https://t.me/raj_dev_01"
DEVELOPER_CREDIT = "Raj (@raj_dev_01)"
DEVELOPER_HTML_LINK = '<a href="https://t.me/raj_dev_01">@raj_dev_01</a>'
CREDIT_FOOTER = f"© Developer: Raj ({DEVELOPER_HTML_LINK})"


def ensure_developer_credit(text: str) -> str:
    """Append the official @raj_dev_01 credit line if it is not already present."""
    if DEVELOPER_HANDLE in (text or "").lower():
        return text
    return f"{text.rstrip()}\n\n{CREDIT_FOOTER}"
