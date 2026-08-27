# AbletonMCP Server Package
from mcp.server.fastmcp import FastMCP
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, Dict, Any
import asyncio

# Import our modules
from ..connection import AbletonConnection, get_ableton_connection as _get_pooled_connection # noqa: F401

# Configure logging
logger = logging.getLogger("AbletonMCPServer")

def get_ableton_connection():
    """Get a connection context manager from the pool for use in tools"""
    return _get_pooled_connection()

@asynccontextmanager
async def server_lifespan(server: FastMCP) -> AsyncIterator[Dict[str, Any]]:
    """Manage server startup and shutdown lifecycle"""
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

# Create the MCP server with lifespan support
mcp = FastMCP(
    "AbletonMCP",
    instructions="Ableton Live integration through the Model Context Protocol",
    lifespan=server_lifespan
)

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
from . import consolidated_drum_rack  # noqa: F401, E402
from . import consolidated_automation  # noqa: F401, E402
from . import consolidated_arrangement  # noqa: F401, E402
from . import consolidated_audio_capture  # noqa: F401, E402
from . import consolidated_midi_program_change  # noqa: F401, E402
from . import consolidated_native_program_change  # noqa: F401, E402
from . import tool_contracts  # noqa: F401, E402

# Note: MCP Resources support will be added in a future update
# The FastMCP framework's resource API needs further investigation



def main():
    """Run the MCP server"""
    # Use asyncio.run with the correct FastMCP method
    asyncio.run(mcp.run_stdio_async())

if __name__ == "__main__":
    main()
