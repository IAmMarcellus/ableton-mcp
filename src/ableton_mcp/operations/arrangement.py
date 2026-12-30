"""Operations for arrangement clip management."""

import json

from ableton_mcp.domain.musical_time import bars_to_beats
from ableton_mcp.operations.context import Arguments, CommandClient, Operation, session_meter
from ableton_mcp.operations.notes import ACTIONS as ARRANGEMENT_ACTIONS


def list_clips(ableton: CommandClient, arguments: Arguments) -> str:
    beats_per_bar = session_meter(ableton)
    track_index = arguments["track_index"]
    result = ableton.send_command("get_arrangement_clips", {"track_index": track_index})
    # Convert times from beats to bars for readability
    clips = result.get("arrangement_clips", [])
    for clip in clips:
        clip["start_time_bars"] = clip["start_time"] / beats_per_bar
        clip["length_bars"] = clip["length"] / beats_per_bar
        clip["end_time_bars"] = clip["end_time"] / beats_per_bar
    return json.dumps(result, indent=2)


def create_midi_clip(ableton: CommandClient, arguments: Arguments) -> str:
    beats_per_bar = session_meter(ableton)
    track_index = arguments["track_index"]
    params = arguments["params"]
    start_bars = params.get("start_time", 0.0)
    length_bars = params.get("length", 4.0)
    start_beats = bars_to_beats(start_bars, beats_per_bar)
    length_beats = bars_to_beats(length_bars, beats_per_bar, duration=True)

    ableton.send_command(
        "create_arrangement_midi_clip",
        {"track_index": track_index, "start_time": start_beats, "length": length_beats},
    )
    return f"Created arrangement MIDI clip at bar {start_bars}, length {length_bars} bars on track {track_index}"


def duplicate_to_arrangement(ableton: CommandClient, arguments: Arguments) -> str:
    beats_per_bar = session_meter(ableton)
    track_index = arguments["track_index"]
    params = arguments["params"]
    clip_index = params.get("clip_index")
    dest_bars = params.get("destination_time", 0.0)
    if clip_index is None:
        return "Error: clip_index parameter is required (session clip slot index)"
    dest_beats = bars_to_beats(dest_bars, beats_per_bar)

    result = ableton.send_command(
        "duplicate_clip_to_arrangement",
        {"track_index": track_index, "clip_index": clip_index, "destination_time": dest_beats},
    )
    return json.dumps(result, indent=2)


def delete_clip(ableton: CommandClient, arguments: Arguments) -> str:
    session_meter(ableton)
    track_index = arguments["track_index"]
    params = arguments["params"]
    clip_index = params.get("clip_index")
    if clip_index is None:
        return "Error: clip_index parameter is required"

    identity = {key: params[key] for key in ("target_id", "clip_id") if key in params}
    result = ableton.send_command(
        "delete_arrangement_clip",
        {"track_index": track_index, "clip_index": clip_index, **identity},
    )
    return json.dumps(result, indent=2)


def set_name(ableton: CommandClient, arguments: Arguments) -> str:
    session_meter(ableton)
    track_index = arguments["track_index"]
    params = arguments["params"]
    clip_index = params.get("clip_index")
    name = params.get("name")
    if clip_index is None or name is None:
        return "Error: clip_index and name parameters are required"

    ableton.send_command(
        "set_arrangement_clip_name",
        {"track_index": track_index, "clip_index": clip_index, "name": name},
    )
    return f"Set arrangement clip name to '{name}'"


ACTIONS: dict[str, Operation] = {
    **ARRANGEMENT_ACTIONS,
    "list_clips": list_clips,
    "create_midi_clip": create_midi_clip,
    "duplicate_to_arrangement": duplicate_to_arrangement,
    "delete_clip": delete_clip,
    "set_name": set_name,
}
