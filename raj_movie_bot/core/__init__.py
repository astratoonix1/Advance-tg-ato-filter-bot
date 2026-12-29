# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Core runtime identity and integrity guard package."""

from __future__ import annotations

from core.remote_guard import (
    RemoteCreatorConfig,
    assemble_creator_handle,
    build_telegram_url,
    get_cached_creator_config,
    load_verified_remote_config,
    reconstruct_remote_url,
    resolve_operator_identity,
    revalidate_remote_config,
    verify_attribution_markers,
    verify_payload_signature,
    verify_url_digest,
)

__all__ = [
    "RemoteCreatorConfig",
    "assemble_creator_handle",
    "build_telegram_url",
    "get_cached_creator_config",
    "load_verified_remote_config",
    "reconstruct_remote_url",
    "resolve_operator_identity",
    "revalidate_remote_config",
    "verify_attribution_markers",
    "verify_payload_signature",
    "verify_url_digest",
]

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
