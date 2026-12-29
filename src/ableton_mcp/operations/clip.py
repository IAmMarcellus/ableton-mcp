"""Operations for clip management."""

import json
from typing import Any

from ableton_mcp.domain.musical_time import bars_to_beats
from ableton_mcp.operations.context import Arguments, CommandClient, Operation, session_meter


def _program_change_payload(params: dict[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for key in ["bank", "sub_bank", "program", "name"]:
        if key in params:
            payload[key] = params[key]
    return payload


def get_info(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    result = ableton.send_command("get_track_info", {"track_index": track_index})

    # Extract specific clip information
    clip_slots = result.get("clip_slots", [])
    if clip_index < len(clip_slots):
        clip_info = {
            "track_index": track_index,
            "clip_index": clip_index,
            "track_name": result.get("name", ""),
            "clip_slot": clip_slots[clip_index],
        }
        return json.dumps(clip_info, indent=2)
    else:
        return f"Error: Clip index {clip_index} is out of range for track {track_index}"


def create(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    params = arguments["params"]
    length_bars = params.get("length", 4.0)  # Default to 4 bars
    length_beats = bars_to_beats(length_bars, session_meter(ableton), duration=True)

    ableton.send_command(
        "create_clip",
        {"track_index": track_index, "clip_index": clip_index, "length": length_beats},
    )
    return f"Created clip at track {track_index}, slot {clip_index} with length {length_bars} bars"


def fire(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    ableton.send_command("fire_clip", {"track_index": track_index, "clip_index": clip_index})
    return f"Fired clip at track {track_index}, slot {clip_index}"


def stop(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    ableton.send_command("stop_clip", {"track_index": track_index, "clip_index": clip_index})
    return f"Stopped clip at track {track_index}, slot {clip_index}"


def set_name(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    params = arguments["params"]
    name = params.get("name")
    if name is None:
        return "Error: name parameter is required for set_name action"
    ableton.send_command(
        "set_clip_name", {"track_index": track_index, "clip_index": clip_index, "name": name}
    )
    return f"Set clip name to '{name}'"


def set_length(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    params = arguments["params"]
    length_bars = params.get("length")
    if length_bars is None:
        return "Error: length parameter is required for set_length action"
    # Convert bars -> beats using session time signature
    length_beats = bars_to_beats(length_bars, session_meter(ableton), duration=True)

    ableton.send_command(
        "set_clip_length",
        {"track_index": track_index, "clip_index": clip_index, "length": length_beats},
    )
    return f"Set clip length to {length_bars} bars"


def set_loop(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    params = arguments["params"]
    loop = params.get("loop")
    if loop is None:
        return "Error: loop parameter is required for set_loop action"
    ableton.send_command(
        "set_clip_loop", {"track_index": track_index, "clip_index": clip_index, "loop": loop}
    )
    return f"Set clip loop to {loop}"


def get_program_change(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    result = ableton.send_command(
        "get_clip_program_change",
        {
            "track_index": track_index,
            "clip_index": clip_index,
        },
    )
    return json.dumps(result, indent=2)


def set_program_change(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    params = arguments["params"]
    payload = _program_change_payload(params)
    if not any(key in payload for key in ["bank", "sub_bank", "program"]):
        return "Error: at least one of bank, sub_bank, or program is required for set_program_change action"
    payload.update(
        {
            "track_index": track_index,
            "clip_index": clip_index,
        }
    )
    result = ableton.send_command("set_clip_program_change", payload)
    return json.dumps(result, indent=2)


def send_program_change(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    params = arguments["params"]
    payload = _program_change_payload(params)
    if "program" not in payload or payload.get("program") is None:
        return "Error: program parameter is required for send_program_change action"
    length_bars = params.get("length", 1.0)
    payload.update(
        {
            "track_index": track_index,
            "clip_index": clip_index,
            "length": bars_to_beats(length_bars, session_meter(ableton), duration=True),
        }
    )
    result = ableton.send_command("send_clip_program_change", payload)
    return json.dumps(result, indent=2)


ACTIONS: dict[str, Operation] = {
    "get_info": get_info,
    "create": create,
    "fire": fire,
    "stop": stop,
    "set_name": set_name,
    "set_length": set_length,
    "set_loop": set_loop,
    "get_program_change": get_program_change,
    "set_program_change": set_program_change,
    "send_program_change": send_program_change,
}
