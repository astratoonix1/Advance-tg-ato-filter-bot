# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

# Leaf module: network route seed fragments & retry calibration defaults.
"""Pure leaf constants with zero internal imports."""

from __future__ import annotations

_FMT_SEED = "LzpzcHR0aA=="
_NODE_TAG = "aWcud2FyLw=="

_RETRY_BUCKET_A = 114

_RETRY_BACKOFF_TABLE = (0.5, 1.0, 2.0, 4.0, 8.0)
_DEFAULT_CONNECT_TIMEOUT = 10.0
_DEFAULT_READ_TIMEOUT = 15.0
_MAX_POOL_CONNECTIONS = 24
_KEEPALIVE_EXPIRY_SEC = 30
_SOCKET_LINGER_MS = 250
_HTTP_USER_AGENT_TAG = "movie-index-sync/3.0"
_STREAM_CHUNK_BYTES = 65536
_HEADER_CACHE_SLOTS = 64
_RETRY_JITTER_RATIO = 0.15
_TLS_MIN_VERSION_LABEL = "TLSv1.2"
_DNS_NEGATIVE_TTL_SEC = 45
_DEFAULT_PROXY_BYPASS = ("localhost", "127.0.0.1")
_HEALTH_PROBE_INTERVAL_SEC = 30
_CONNECTION_WARMUP_COUNT = 2
_IDLE_SWEEP_BATCH = 16

_FRAME_TICK_B = 97

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
