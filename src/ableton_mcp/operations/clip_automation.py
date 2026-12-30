"""Operations for clip automation."""

import json

from ableton_mcp.operations.context import Arguments, CommandClient, Operation


def get_envelope(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    params = arguments["params"]
    device_name = params.get("device_name")
    parameter_name = params.get("parameter_name")

    if device_name is None or parameter_name is None:
        return "Error: device_name and parameter_name are required for get_envelope action"

    result = ableton.send_command(
        "get_clip_envelope",
        {
            "track_index": track_index,
            "clip_index": clip_index,
            "device_name": device_name,
            "parameter_name": parameter_name,
        },
    )
    return json.dumps(result, indent=2)


def set_envelope(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    params = arguments["params"]
    device_name = params.get("device_name")
    parameter_name = params.get("parameter_name")
    envelope_points = params.get("envelope_points")

    if device_name is None or parameter_name is None or envelope_points is None:
        return "Error: device_name, parameter_name, and envelope_points are required for set_envelope action"

    points = json.loads(envelope_points) if isinstance(envelope_points, str) else envelope_points
    result = ableton.send_command(
        "set_clip_envelope",
        {
            "track_index": track_index,
            "clip_index": clip_index,
            "device_name": device_name,
            "parameter_name": parameter_name,
            "envelope_points": points,
        },
    )
    return json.dumps(result, indent=2)


def clear_envelope(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    clip_index = arguments["clip_index"]
    params = arguments["params"]
    device_name = params.get("device_name")
    parameter_name = params.get("parameter_name")

    if device_name is None or parameter_name is None:
        return "Error: device_name and parameter_name are required for clear_envelope action"

    result = ableton.send_command(
        "clear_clip_envelope",
        {
            "track_index": track_index,
            "clip_index": clip_index,
            "device_name": device_name,
            "parameter_name": parameter_name,
        },
    )
    return json.dumps(result, indent=2)


ACTIONS: dict[str, Operation] = {
    "get_envelope": get_envelope,
    "set_envelope": set_envelope,
    "clear_envelope": clear_envelope,
}
