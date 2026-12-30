"""Compatibility exports for ableton_mcp.transport.client."""

from ableton_mcp.transport.client import (
    MAX_REQUEST_BYTES,
    AbletonConnection,
    AbletonConnectionPool,
    CommandTooLarge,
    ConnectionLost,
    InvalidResponse,
    PoolTimeout,
    RemoteError,
    ResponseTimeout,
    TransportError,
    encode_command,
    get_ableton_connection,
    get_ableton_connection_details,
    get_ableton_connection_pool,
    is_wsl,
    reset_connection_pool,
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
