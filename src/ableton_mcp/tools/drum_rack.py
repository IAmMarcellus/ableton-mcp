"""MCP adapters for drum rack."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def drum_rack_management(
    ctx: ToolContext,
    action: str,
    track_index: int,
    rack_device_index: int | None = None,
    params: dict[str, Any] | None = None,
) -> str:
    return invoke(
        "drum_rack_management",
        action,
        {"track_index": track_index, "rack_device_index": rack_device_index, "params": params},
        get_ableton_connection,
    )
