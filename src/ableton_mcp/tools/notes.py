"""MCP adapters for notes."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def notes_management(
    ctx: ToolContext,
    action: str,
    track_index: int,
    clip_index: int,
    params: dict[str, Any] | None = None,
) -> str:
    return invoke(
        "notes_management",
        action,
        {"track_index": track_index, "clip_index": clip_index, "params": params},
        get_ableton_connection,
    )
