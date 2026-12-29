"""MCP adapters for midi program change."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def midi_program_change(
    ctx: ToolContext,
    action: str,
    track_index: int | None = None,
    params: dict[str, Any] | None = None,
) -> str:
    return invoke(
        "midi_program_change",
        action,
        {"track_index": track_index, "params": params},
        get_ableton_connection,
    )
