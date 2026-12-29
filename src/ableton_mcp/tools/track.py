"""MCP adapters for track."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def track_management(
    ctx: ToolContext,
    action: str,
    track_index: int | None = None,
    params: dict[str, Any] | None = None,
) -> str:
    return invoke(
        "track_management",
        action,
        {"track_index": track_index, "params": params},
        get_ableton_connection,
    )


def track_creation(ctx: ToolContext, track_type: str, name: str | None = None) -> str:
    return invoke("track_creation", track_type, {"name": name}, get_ableton_connection)
