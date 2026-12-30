"""Adapters for capability-aware domains."""

from typing import Any

from ableton_mcp.tools.context import ToolContext
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.client import get_ableton_connection


def runtime_info(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("runtime_info", action, {"params": params}, get_ableton_connection)


def project_state(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("project_state", action, {"params": params}, get_ableton_connection)


def structure_management(
    ctx: ToolContext, action: str, params: dict[str, Any] | None = None
) -> str:
    return invoke("structure_management", action, {"params": params}, get_ableton_connection)


def mixer_control(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("mixer_control", action, {"params": params}, get_ableton_connection)


def rack_control(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("rack_control", action, {"params": params}, get_ableton_connection)


def midi_transform(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("midi_transform", action, {"params": params}, get_ableton_connection)


def audio_analysis(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("audio_analysis", action, {"params": params}, get_ableton_connection)


def session_feedback(ctx: ToolContext, action: str, params: dict[str, Any] | None = None) -> str:
    return invoke("session_feedback", action, {"params": params}, get_ableton_connection)
