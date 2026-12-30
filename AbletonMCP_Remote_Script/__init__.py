"""Ableton Live MIDI Remote Script entry point."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .control_surface import AbletonMCP


def create_instance(c_instance: object) -> "AbletonMCP":
    """Import Live only when the host creates a control surface."""
    from .control_surface import AbletonMCP

    return AbletonMCP(c_instance)
