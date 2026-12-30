#!/usr/bin/env python3
"""
Volume Control Test Script for Ableton MCP

This script demonstrates the volume control functionality of the Ableton MCP system.
It creates a track, sets its volume to different values, and displays the volume in dB.

Requires ABLETON_MCP_LIVE=1. Run only with a disposable Live set.
"""

import socket
import time

if __package__ or __name__ != "__main__":
    from scripts.live import _diagnostics as live
else:
    import _diagnostics as live


def check_volume(sock):
    # Get session info
    response = live.exchange(__name__, sock, "get_session_info")
    if response["status"] != "success":
        print(f"Error getting session info: {response.get('message', 'Unknown error')}")
        return

    print("Session info:")
    print(f"  Tempo: {response['result']['tempo']} BPM")
    print(
        f"  Time signature: {response['result']['signature_numerator']}/{response['result']['signature_denominator']}"
    )
    print(f"  Track count: {response['result']['track_count']}")

    # Create a new MIDI track
    response = live.exchange(__name__, sock, "create_midi_track")
    if response["status"] != "success":
        print(f"Error creating MIDI track: {response.get('message', 'Unknown error')}")
        return

    track_index = response["result"]["index"]
    track_name = response["result"]["name"]
    print(f"Created new MIDI track: {track_name} (index: {track_index})")

    # Set the track name
    new_name = "Volume Test Track"
    response = live.exchange(
        __name__, sock, "set_track_name", {"track_index": track_index, "name": new_name}
    )
    if response["status"] != "success":
        print(f"Error setting track name: {response.get('message', 'Unknown error')}")
        return

    print(f"Renamed track to: {new_name}")

    # Get the current track info to see the default volume
    response = live.exchange(__name__, sock, "get_track_info", {"track_index": track_index})
    if response["status"] != "success":
        print(f"Error getting track info: {response.get('message', 'Unknown error')}")
        return

    current_volume = response["result"]["volume"]
    print(f"Current volume: {current_volume}")

    # Test different volume levels
    print("\nTesting volume control:")

    # Test volume levels
    volume_levels = [
        {"value": 0.0, "description": "Muted (0%)"},
        {"value": 0.425, "description": "Half volume (-6dB)"},
        {"value": 0.85, "description": "Unity gain (0dB)"},
        {"value": 1.0, "description": "Maximum (+6dB)"},
    ]

    for level in volume_levels:
        # Set the volume
        response = live.exchange(
            __name__,
            sock,
            "set_track_volume",
            {"track_index": track_index, "value": level["value"]},
        )
        if response["status"] != "success":
            print(f"Error setting volume: {response.get('message', 'Unknown error')}")
            continue

        # Get the actual volume value and dB representation
        volume = response["result"]["volume"]
        volume_db = response["result"]["volume_db"]

        # Format the dB value for display
        if volume_db == float("-inf"):
            volume_db_str = "-∞ dB"
        else:
            volume_db_str = f"{volume_db:.1f} dB"

        print(f"  Set volume to {level['description']}: {volume:.3f} ({volume_db_str})")

        # Small delay to see the change in Ableton
        time.sleep(1)

    print("\nVolume control test completed successfully!")


def main():
    """Run the entire volume sweep on a single socket."""
    host, port = live.address(__name__)
    from ableton_mcp.transport.protocol import TransportError

    try:
        with socket.create_connection((host, port), timeout=10.0) as sock:
            print(f"Connected to Ableton Remote Script at {host}:{port}")
            check_volume(sock)
    except ConnectionRefusedError:
        print(f"Error: Could not connect to Ableton Remote Script at {host}:{port}")
        print("Make sure Ableton Live is running with the AbletonMCP Remote Script loaded.")
    except (OSError, KeyError, TypeError, ValueError, TransportError) as exc:
        print(f"Error: {exc}")


if __name__ == "__main__":
    live.require_opt_in(__name__)
    raise SystemExit(main())
