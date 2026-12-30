"""Lazy connection pool and the public interface to the Live transport."""

import os
import threading
from contextlib import AbstractContextManager

from ableton_mcp.transport.connection import AbletonConnection, is_wsl
from ableton_mcp.transport.environment import get_ableton_connection_details
from ableton_mcp.transport.pool import AbletonConnectionPool, PoolTimeout
from ableton_mcp.transport.protocol import (
    MAX_REQUEST_BYTES,
    CommandTooLarge,
    ConnectionLost,
    InvalidResponse,
    RemoteError,
    ResponseTimeout,
    TransportError,
    encode_command,
)

__all__ = [
    "MAX_REQUEST_BYTES",
    "AbletonConnection",
    "AbletonConnectionPool",
    "CommandTooLarge",
    "ConnectionLost",
    "InvalidResponse",
    "PoolTimeout",
    "RemoteError",
    "ResponseTimeout",
    "TransportError",
    "encode_command",
    "get_ableton_connection",
    "get_ableton_connection_details",
    "get_ableton_connection_pool",
    "is_wsl",
    "reset_connection_pool",
]

_connection_pool: AbletonConnectionPool | None = None
_connection_pool_lock = threading.Lock()


def get_ableton_connection_pool() -> AbletonConnectionPool:
    global _connection_pool
    with _connection_pool_lock:
        if _connection_pool is None:
            try:
                size = int(os.getenv("ABLETON_MCP_POOL_SIZE", "4"))
            except ValueError:
                size = 4
            _connection_pool = AbletonConnectionPool(pool_size=size)
        return _connection_pool


def reset_connection_pool() -> None:
    global _connection_pool
    with _connection_pool_lock:
        previous, _connection_pool = _connection_pool, None
        if previous is not None:
            previous.close_all()


def get_ableton_connection(
    request_id: str | None = None,
) -> AbstractContextManager[AbletonConnection]:
    try:
        timeout = float(os.getenv("ABLETON_MCP_POOL_TIMEOUT", "5.0"))
    except ValueError:
        timeout = 5.0
    return get_ableton_connection_pool().get_connection(timeout=timeout, request_id=request_id)
