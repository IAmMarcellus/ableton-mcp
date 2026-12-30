"""MCP adapters for arrangement."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def arrangement_clip_management(
    ctx: ToolContext, action: str, track_index: int, params: dict[str, Any] | None = None
) -> str:
    return invoke(
        "arrangement_clip_management",
        action,
        {"track_index": track_index, "params": params},
        get_ableton_connection,
    )
