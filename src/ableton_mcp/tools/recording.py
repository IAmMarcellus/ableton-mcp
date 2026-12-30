"""MCP adapters for recording."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def recording_control(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("recording_control", action, {"params": params}, get_ableton_connection)
