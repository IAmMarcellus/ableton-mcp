"""FastMCP 1.4 identifies injected context by class identity at runtime."""

from typing import TYPE_CHECKING, Any

from mcp.server.fastmcp import Context

if TYPE_CHECKING:
    from mcp.server.session import ServerSession

    ToolContext = Context[ServerSession, dict[str, Any]]
else:
    ToolContext = Context
