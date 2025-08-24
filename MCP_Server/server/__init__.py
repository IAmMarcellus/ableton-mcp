# AbletonMCP Server Package
from fastmcp import FastMCP
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, Dict, Any
import os

# Import our modules
from ..connection import AbletonConnection, get_ableton_connection as _get_pooled_connection # noqa: F401

# Configure logging
logger = logging.getLogger("AbletonMCPServer")

def get_ableton_connection():
    """Get a connection context manager from the pool for use in tools"""
    return _get_pooled_connection()

@asynccontextmanager
async def server_lifespan(server: FastMCP) -> AsyncIterator[Dict[str, Any]]:
    """
    Manage server startup and shutdown lifecycle.

    Note: This function is currently UNUSED by FastMCP v2 (not passed to FastMCP()).
    We keep it for reference and potential future use. Avoid doing any blocking work here.
    Connection pool is lazily initialized on first MCP tool call.
    """
    try:
        logger.info("AbletonMCP server starting up")
        
        # Don't initialize connection pool during startup to avoid blocking
        # The pool will be initialized lazily when first needed
        logger.info("Connection pool will be initialized when first MCP tool is called")
        logger.info("Make sure Ableton Live and the Remote Script are running before using MCP tools")
        
        yield {}
    finally:
        # Import here to access the global pool variable and reset function
        from ..connection import _connection_pool, reset_connection_pool
        if _connection_pool:
            logger.info("Closing connection pool on shutdown")
            # Use the proper reset function instead of direct module manipulation
            reset_connection_pool()
        logger.info("AbletonMCP server shut down")

# Create the MCP server (FastMCP v2)
mcp = FastMCP("AbletonMCP")

# Import all consolidated handler modules to register their endpoints
# These imports are necessary for MCP tool registration (side effects)
# Import AFTER mcp is defined to avoid circular imports
from . import consolidated_session  # noqa: F401, E402
from . import consolidated_track  # noqa: F401, E402
from . import consolidated_clip  # noqa: F401, E402
from . import consolidated_notes  # noqa: F401, E402
from . import consolidated_routing  # noqa: F401, E402
from . import consolidated_recording  # noqa: F401, E402
from . import consolidated_device  # noqa: F401, E402
from . import consolidated_effects  # noqa: F401, E402
from . import consolidated_eq  # noqa: F401, E402
from . import consolidated_browser  # noqa: F401, E402
from . import consolidated_automation  # noqa: F401, E402
from . import consolidated_resources  # noqa: F401, E402  # Registers MCP resources

# Note: Resources are now exposed via consolidated_resources.py using @mcp.resource



def main():
    """Run the MCP server"""
    # FastMCP v2: allow selecting transport via env (default: stdio)
    transport = os.getenv("MCP_TRANSPORT", "stdio").lower()
    host = os.getenv("MCP_HOST", "127.0.0.1")
    port = int(os.getenv("MCP_PORT", "8000"))
    if transport in ("http", "sse"):
        # Use streamable HTTP/SSE transports for web deployments
        mcp.run(transport=transport, host=host, port=port, path="/mcp")
    else:
        # Default to STDIO for local use
        mcp.run(transport="stdio")

if __name__ == "__main__":
    main()
