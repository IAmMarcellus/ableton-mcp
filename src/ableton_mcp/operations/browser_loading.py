"""Operations for browser loading."""

import json

from ableton_mcp.operations.context import Arguments, CommandClient, Operation
from ableton_mcp.operations.playability import (
    BROWSER_COMMAND_TIMEOUT_SECONDS,
    ensure_playable_instrument_on_track,
)


def load_instrument_or_effect(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    track_index = params.get("track_index")
    uri = params.get("uri")

    if track_index is None or uri is None:
        return "Error: track_index and uri parameters are required for load_instrument_or_effect action"

    result = ableton.send_command(
        "load_browser_item",
        {"track_index": track_index, "item_uri": uri},
        max_total_seconds=BROWSER_COMMAND_TIMEOUT_SECONDS,
    )

    # Check if the instrument was loaded successfully
    if result.get("loaded", False):
        new_devices = result.get("new_devices", [])
        if new_devices:
            return f"Loaded instrument with URI '{uri}' on track {track_index}. New devices: {', '.join(new_devices)}"
        else:
            devices = result.get("devices_after", [])
            return f"Loaded instrument with URI '{uri}' on track {track_index}. Devices on track: {', '.join(devices)}"
    else:
        return f"Error: Failed to load instrument with URI '{uri}'"


def ensure_playable_instrument(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    track_index = params.get("track_index")
    role = params.get("role", "melodic")
    note_pitches = params.get("note_pitches", [])

    if track_index is None:
        return "Error: track_index parameter is required for ensure_playable_instrument action"
    if role not in ["drums", "melodic"]:
        return "Error: role must be either 'drums' or 'melodic'"
    if not isinstance(note_pitches, list):
        return "Error: note_pitches must be a list of MIDI pitch numbers"

    result = ensure_playable_instrument_on_track(ableton, track_index, role, note_pitches)
    return json.dumps(result, indent=2)


ACTIONS: dict[str, Operation] = {
    "load_instrument_or_effect": load_instrument_or_effect,
    "ensure_playable_instrument": ensure_playable_instrument,
}
