"""Bind the public action names to operations without importing FastMCP."""

from collections.abc import Mapping
from dataclasses import dataclass

from ableton_mcp.contracts.catalog import TOOL_CONTRACTS
from ableton_mcp.contracts.models import ActionSpec, ToolSpec
from ableton_mcp.operations import (
    arrangement,
    arrangement_automation,
    audio_capture,
    automation_recording,
    browser_loading,
    browser_navigation,
    clip,
    clip_automation,
    device,
    drum_rack,
    effects,
    eq,
    midi_program_change,
    native_program_change,
    notes,
    recording,
    routing,
    session,
    track_creation,
    tracks,
)
from ableton_mcp.operations.context import Operation

OPERATIONS: dict[str, Mapping[str, Operation | None]] = {
    "arrangement_clip_management": arrangement.ACTIONS,
    "audio_capture": audio_capture.ACTIONS,
    "clip_automation": clip_automation.ACTIONS,
    "arrangement_automation": arrangement_automation.ACTIONS,
    "automation_recording": automation_recording.ACTIONS,
    "browser_navigation": browser_navigation.ACTIONS,
    "browser_loading": browser_loading.ACTIONS,
    "clip_management": clip.ACTIONS,
    "device_parameters": device.ACTIONS,
    "drum_rack_management": drum_rack.ACTIONS,
    "device_effects": effects.ACTIONS,
    "eq_control": eq.ACTIONS,
    "midi_program_change": midi_program_change.ACTIONS,
    "native_program_change": native_program_change.ACTIONS,
    "notes_management": notes.ACTIONS,
    "recording_control": recording.ACTIONS,
    "routing_management": routing.ACTIONS,
    "session_control": session.ACTIONS,
    "track_management": tracks.ACTIONS,
    "track_creation": track_creation.ACTIONS,
}


@dataclass(frozen=True, slots=True)
class Binding:
    spec: ActionSpec | None
    operation: Operation | None


def _bind(tool: ToolSpec) -> dict[str, Binding]:
    name = tool["name"]
    implementations = OPERATIONS[name]
    specs: dict[str, ActionSpec | None] = {action["name"]: action for action in tool["actions"]}
    if name == "track_creation":
        specs = dict.fromkeys(tool["top_level_enums"]["track_type"])
    if specs.keys() != implementations.keys():
        raise ValueError(
            f"Unmatched operations for {name}: {sorted(specs.keys() ^ implementations.keys())}"
        )
    return {key: Binding(spec, implementations[key]) for key, spec in specs.items()}


BINDINGS = {tool["name"]: _bind(tool) for tool in TOOL_CONTRACTS}
