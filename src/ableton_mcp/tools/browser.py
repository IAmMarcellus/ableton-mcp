"""MCP adapters for browser."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def browser_navigation(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("browser_navigation", action, {"params": params}, get_ableton_connection)


def browser_loading(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("browser_loading", action, {"params": params}, get_ableton_connection)
