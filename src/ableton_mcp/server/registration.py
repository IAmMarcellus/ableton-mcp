"""Registration order is observable in tools/list."""

import asyncio
from collections.abc import Callable
from functools import wraps
from typing import Any

from mcp.server.fastmcp import FastMCP

from ableton_mcp.contracts.catalog import description
from ableton_mcp.offline import loopback
from ableton_mcp.tools import production
from ableton_mcp.tools.arrangement import arrangement_clip_management
from ableton_mcp.tools.audio_capture import audio_capture
from ableton_mcp.tools.automation import (
    arrangement_automation,
    automation_recording,
    clip_automation,
)
from ableton_mcp.tools.browser import browser_loading, browser_navigation
from ableton_mcp.tools.catalog import tool_contracts
from ableton_mcp.tools.clip import clip_management
from ableton_mcp.tools.device import device_parameters
from ableton_mcp.tools.drum_rack import drum_rack_management
from ableton_mcp.tools.effects import device_effects
from ableton_mcp.tools.eq import eq_control
from ableton_mcp.tools.midi_program_change import midi_program_change
from ableton_mcp.tools.native_program_change import native_program_change
from ableton_mcp.tools.notes import notes_management
from ableton_mcp.tools.recording import recording_control
from ableton_mcp.tools.routing import routing_management
from ableton_mcp.tools.session import session_control
from ableton_mcp.tools.track import track_creation, track_management

TOOLS: tuple[Callable[..., str], ...] = (
    session_control,
    track_management,
    track_creation,
    clip_management,
    notes_management,
    routing_management,
    recording_control,
    device_parameters,
    device_effects,
    eq_control,
    browser_navigation,
    browser_loading,
    drum_rack_management,
    clip_automation,
    arrangement_automation,
    automation_recording,
    arrangement_clip_management,
    audio_capture,
    midi_program_change,
    native_program_change,
    production.runtime_info,
    production.project_state,
    production.structure_management,
    production.mixer_control,
    production.rack_control,
    production.midi_transform,
    production.audio_analysis,
    production.session_feedback,
)


def _temporary_recording(ctx: Any) -> bool:
    try:
        meta = ctx.request_context.meta
    except (AttributeError, LookupError, ValueError):
        # Direct adapter calls and older contexts have no request metadata.
        return False
    return getattr(meta, "ableton-mcp/temporaryRecording", None) is True


def _worker(adapter: Callable[..., str]) -> Callable[..., Any]:
    @wraps(adapter)
    async def run(*args: Any, **kwargs: Any) -> str:
        if adapter is production.audio_analysis:
            ctx = kwargs.get("ctx", args[0] if args else None)
            with loopback.cancellation_scope(temporary=_temporary_recording(ctx)):
                return await asyncio.to_thread(adapter, *args, **kwargs)
        return await asyncio.to_thread(adapter, *args, **kwargs)

    return run


def register_tools(app: FastMCP) -> None:
    for adapter in TOOLS:
        if adapter.__module__ == production.__name__:
            app.add_tool(_worker(adapter), description=description(adapter.__name__))
        else:
            app.add_tool(adapter, description=description(adapter.__name__))
    app.add_tool(tool_contracts)
