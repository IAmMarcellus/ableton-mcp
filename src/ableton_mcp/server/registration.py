"""Registration order is observable in tools/list."""

from collections.abc import Callable

from mcp.server.fastmcp import FastMCP

from ableton_mcp.contracts.catalog import description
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
)


def register_tools(app: FastMCP) -> None:
    for adapter in TOOLS:
        app.add_tool(adapter, description=description(adapter.__name__))
    app.add_tool(tool_contracts)
