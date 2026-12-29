# Utility functions for AbletonMCP Remote Script
import math
import platform
import socket
from typing import Tuple

from .host import LiveObject


def get_ableton_connection_details(port: int = 9877) -> Tuple[str, int]:
    """Get the appropriate host and port for Ableton connection based on environment

    Args:
        port: The port to use (default: 9877)

    Returns:
        Tuple of (host, port) - host will be localhost for standard environments,
        or the WSL host IP for Windows environments connecting to WSL
    """
    # Check if we're running on Windows (where Ableton Live runs)
    if platform.system() == "Windows":
        # When Ableton runs on Windows, it needs to connect to the MCP server in WSL
        # Try common WSL IP addresses
        potential_hosts = [
            "172.25.64.1",  # Your specific WSL gateway
            "172.20.240.1",  # Common WSL2 gateway
            "172.16.0.1",  # Another common WSL2 gateway
            "localhost",  # Fallback
        ]

        # Test connectivity to find the working host
        for host in potential_hosts:
            try:
                # Quick connection test
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                    sock.settimeout(1)
                    result = sock.connect_ex((host, port))
                if result == 0:  # Connection successful
                    return host, port
            except OSError:
                continue

        # If no connection works, return the most likely candidate
        return "172.25.64.1", port
    else:
        # Running on Linux/WSL - use localhost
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


def get_track_by_index(song: LiveObject, track_index: int) -> LiveObject:
    """Get a track by its index, handling both regular and return tracks

    Args:
        song: The Live song object
        track_index: Index of the track

    Returns:
        Track object
    """
    if isinstance(track_index, bool) or not isinstance(track_index, int):
        raise TypeError("Track index must be an integer")
    if track_index < 0:
        raise IndexError("Track index out of range")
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
