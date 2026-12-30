"""MCP adapters for automation."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def clip_automation(
    ctx: ToolContext,
    action: str,
    track_index: int,
    clip_index: int,
    params: dict[str, Any] | None = None,
) -> str:
    return invoke(
        "clip_automation",
        action,
        {"track_index": track_index, "clip_index": clip_index, "params": params},
        get_ableton_connection,
    )


def arrangement_automation(
    ctx: ToolContext, action: str, track_index: int, params: dict[str, Any] | None = None
) -> str:
    return invoke(
        "arrangement_automation",
        action,
        {"track_index": track_index, "params": params},
        get_ableton_connection,
    )


def automation_recording(
    ctx: ToolContext, action: str, params: dict[str, Any] | None = None
) -> str:
    return invoke("automation_recording", action, {"params": params}, get_ableton_connection)
