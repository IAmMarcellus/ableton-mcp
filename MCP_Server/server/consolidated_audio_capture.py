"""Compatibility exports for ableton_mcp.tools.audio_capture."""

from ableton_mcp.operations.audio_capture import ACTIONS, DEFAULT_CAPTURE_DIR
from ableton_mcp.tools.audio_capture import audio_capture

SUPPORTED_CAPTURE_ACTIONS = ", ".join(ACTIONS)

__all__ = ["DEFAULT_CAPTURE_DIR", "SUPPORTED_CAPTURE_ACTIONS", "audio_capture"]
