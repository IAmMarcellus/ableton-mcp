"""MCP adapters for audio capture."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def audio_capture(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("audio_capture", action, {"params": params}, get_ableton_connection)
