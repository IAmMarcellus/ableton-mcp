# AbletonMCP Server Package
from fastmcp import FastMCP
import logging
import atexit

# Import our modules
from ..connection import AbletonConnection, get_ableton_connection as _get_pooled_connection # noqa: F401

# Configure logging
logger = logging.getLogger("AbletonMCPServer")

def get_ableton_connection():
    """Get a connection context manager from the pool for use in tools"""
    return _get_pooled_connection()

def cleanup_server():
    """Clean up server resources on shutdown"""
    try:
        # Import here to access the global pool variable and reset function
        from ..connection import _connection_pool, reset_connection_pool
        if _connection_pool:
            logger.info("Closing connection pool on shutdown")
            reset_connection_pool()
        logger.info("AbletonMCP server shut down")
    except Exception as e:
        logger.error(f"Error during server cleanup: {e}")

# Register cleanup function to run on exit
atexit.register(cleanup_server)

# Create the MCP server with FastMCP v2
mcp = FastMCP(
    name="AbletonMCP",
    instructions="Ableton Live integration through the Model Context Protocol. Make sure Ableton Live and the Remote Script are running before using MCP tools."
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
from . import consolidated_automation  # noqa: F401, E402

# Note: MCP Resources support will be added in a future update
# The FastMCP framework's resource API needs further investigation



def main():
    """Run the MCP server"""
    # Use FastMCP v2's run() method
    mcp.run()

if __name__ == "__main__":
    main()
