"""MCP adapters for effects."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def device_effects(
    ctx: ToolContext,
    action: str,
    track_index: int,
    device_index: int,
    params: dict[str, Any] | None = None,
) -> str:
    return invoke(
        "device_effects",
        action,
        {"track_index": track_index, "device_index": device_index, "params": params},
        get_ableton_connection,
    )
