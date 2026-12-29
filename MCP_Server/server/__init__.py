"""Legacy stdio entry point. Construct the optional server only on first access."""

from functools import lru_cache

from mcp.server.fastmcp import FastMCP

from ableton_mcp.server.app import create_server, main, server_lifespan
from ableton_mcp.transport.client import AbletonConnection, get_ableton_connection

__all__ = ["main", "mcp", "server_lifespan", "AbletonConnection", "get_ableton_connection"]


@lru_cache(maxsize=1)
def __getattr__(name: str) -> FastMCP:
    if name == "mcp":
        return create_server()
    raise AttributeError(name)
