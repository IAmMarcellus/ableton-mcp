"""MCP adapters for session."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def session_control(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("session_control", action, {"params": params}, get_ableton_connection)
