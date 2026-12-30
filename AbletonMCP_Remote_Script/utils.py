# Utility functions for AbletonMCP Remote Script
import math
import os
import platform
from ipaddress import IPv4Address, IPv4Network
from typing import TYPE_CHECKING, Tuple

if TYPE_CHECKING:
    from live_host import Song, Track

_PRIVATE_NETWORKS = tuple(
    IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)


def get_ableton_connection_details(port: int = 9877) -> Tuple[str, int]:
    """Use loopback unless both sides of a WSL setup specify a private interface."""
    configured_port = os.environ.get("ABLETON_MCP_PORT")
    if (
        configured_port
        and configured_port.isascii()
        and configured_port.isdigit()
        and len(configured_port) <= 5
    ):
        candidate = int(configured_port)
        if 1 <= candidate <= 65535:
            port = candidate
    wsl = platform.system() == "Windows"
    configured = os.environ.get("ABLETON_MCP_HOST")
    if configured is None and wsl:
        configured = os.environ.get("ABLETON_MCP_WSL_HOST")
    try:
        host = IPv4Address(configured or "")
    except ValueError:
        return "localhost", port
    if host.is_loopback or (wsl and any(host in network for network in _PRIVATE_NETWORKS)):
        return str(host), port
    return "localhost", port


def linear_to_db(value: float) -> float:
    """Convert a linear volume value (0.0 to 1.0) to dB

    Args:
        value: Linear volume value (0.0 to 1.0)

    Returns:
        Volume in dB
    """
    # Add a small epsilon to prevent extreme negative values
    # when value is very close to zero but not exactly zero
    epsilon = 1e-7

    if value <= epsilon:
        return float("-inf")  # -infinity dB for zero or near-zero volume

    # Ableton's volume mapping is approximately:
    # 0.85 -> 0dB
    # 0.0 -> -inf dB
    # 1.0 -> +6dB

    if value < 0.85:
        # Below 0dB
        return 20 * math.log10(value / 0.85)
    else:
        # Above 0dB (0.85 to 1.0 maps to 0dB to +6dB)
        return 6 * (value - 0.85) / 0.15


def validate_index(value: int, field: str, *, allow_append: bool = False) -> None:
    """Reject invalid host indices before Python can treat them as list offsets."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{field} must be an integer")
    if value < (-1 if allow_append else 0):
        raise IndexError(f"{field} out of range")


def get_track_by_index(song: "Song", track_index: int) -> "Track":
    """Get a track by its index, handling both regular and return tracks

    Args:
        song: The Live song object
        track_index: Index of the track

    Returns:
        Track object
    """
    validate_index(track_index, "Track index")
    # Regular tracks come first, then return tracks
    if track_index < len(song.tracks):
        return song.tracks[track_index]
    else:
        # Return track index
        return_index = track_index - len(song.tracks)
        if return_index < len(song.return_tracks):
            return song.return_tracks[return_index]
        else:
            raise IndexError("Track index out of range")
