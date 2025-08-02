# AbletonMCP Server Package
from mcp.server.fastmcp import FastMCP, Context
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, Dict, Any
import asyncio

# Import our modules
from ..connection import AbletonConnection, get_ableton_connection_pool, get_ableton_connection as _get_pooled_connection

# Configure logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("AbletonMCPServer")

def get_ableton_connection():
    """Get a connection context manager from the pool for use in tools"""
    return _get_pooled_connection()

@asynccontextmanager
async def server_lifespan(server: FastMCP) -> AsyncIterator[Dict[str, Any]]:
    """Manage server startup and shutdown lifecycle"""
    try:
        logger.info("AbletonMCP server starting up")
        
        try:
            # Initialize connection pool instead of single connection
            pool = get_ableton_connection_pool()
            logger.info(f"Successfully initialized connection pool with {len(pool.all_connections)} connections")
        except Exception as e:
            logger.warning(f"Could not initialize connection pool on startup: {str(e)}")
            logger.warning("Make sure the Ableton Remote Script is running")
        
        yield {}
    finally:
        # Import here to access the global pool variable
        from ..connection import _connection_pool
        if _connection_pool:
            logger.info("Closing connection pool on shutdown")
            _connection_pool.close_all()
            # Reset the global pool
            import sys
            if hasattr(sys.modules['MCP_Server.connection'], '_connection_pool'):
                sys.modules['MCP_Server.connection']._connection_pool = None
        logger.info("AbletonMCP server shut down")

# Create the MCP server with lifespan support
mcp = FastMCP(
    "AbletonMCP",
    description="Ableton Live integration through the Model Context Protocol",
    lifespan=server_lifespan
)

# Note: MCP Resources support will be added in a future update
# The FastMCP framework's resource API needs further investigation

# Import all consolidated handler modules to register their endpoints
from . import consolidated_session
from . import consolidated_track
from . import consolidated_clip
from . import consolidated_notes
from . import consolidated_routing
from . import consolidated_recording
from . import consolidated_device
from . import consolidated_effects
from . import consolidated_eq
from . import consolidated_browser
# from . import consolidated_automation  # Temporarily disabled due to syntax errors

def main():
    """Run the MCP server"""
    # Use asyncio.run with the correct FastMCP method
    asyncio.run(mcp.run_stdio_async())

if __name__ == "__main__":
    main()
