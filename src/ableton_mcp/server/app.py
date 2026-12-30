"""Construct a server without opening a socket or starting a stdio session."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from mcp.server.fastmcp import FastMCP

from ableton_mcp import offline
from ableton_mcp.server.registration import register_tools
from ableton_mcp.transport.client import reset_connection_pool


@asynccontextmanager
async def server_lifespan(server: FastMCP) -> AsyncGenerator[dict[str, Any], None]:
    try:
        yield {}
    finally:
        reset_connection_pool()
        offline.cleanup()


def create_server() -> FastMCP:
    app = FastMCP(
        "AbletonMCP",
        instructions="Ableton Live integration through the Model Context Protocol",
        lifespan=server_lifespan,
    )
    register_tools(app)
    return app


def main() -> None:
    asyncio.run(create_server().run_stdio_async())
