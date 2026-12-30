"""Compatibility exports for ableton_mcp.tools.midi_program_change."""

from ableton_mcp.operations.midi_program_change import _retry_after_program_change_bridge_load
from ableton_mcp.tools.midi_program_change import midi_program_change

__all__ = ["midi_program_change", "_retry_after_program_change_bridge_load"]
