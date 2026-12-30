"""Operations for arrangement automation."""

import json

from ableton_mcp.operations.context import Arguments, CommandClient, Operation


def get(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    params = arguments["params"]
    device_name = params.get("device_name")
    parameter_name = params.get("parameter_name")

    if device_name is None or parameter_name is None:
        return "Error: device_name and parameter_name are required for get action"

    result = ableton.send_command(
        "get_arrangement_automation",
        {"track_index": track_index, "device_name": device_name, "parameter_name": parameter_name},
    )
    return json.dumps(result, indent=2)


def set_automation(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    params = arguments["params"]
    device_name = params.get("device_name")
    parameter_name = params.get("parameter_name")
    envelope_points = params.get("envelope_points")

    if device_name is None or parameter_name is None or envelope_points is None:
        return "Error: device_name, parameter_name, and envelope_points are required for set action"

    points = json.loads(envelope_points) if isinstance(envelope_points, str) else envelope_points
    result = ableton.send_command(
        "set_arrangement_automation",
        {
            "track_index": track_index,
            "device_name": device_name,
            "parameter_name": parameter_name,
            "envelope_points": points,
        },
    )
    return json.dumps(result, indent=2)


def clear(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    params = arguments["params"]
    device_name = params.get("device_name")
    parameter_name = params.get("parameter_name")

    if device_name is None or parameter_name is None:
        return "Error: device_name and parameter_name are required for clear action"

    result = ableton.send_command(
        "clear_arrangement_automation",
        {"track_index": track_index, "device_name": device_name, "parameter_name": parameter_name},
    )
    return json.dumps(result, indent=2)


def draw_curve(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    params = arguments["params"]
    device_name = params.get("device_name")
    parameter_name = params.get("parameter_name")
    start_time = params.get("start_time")
    end_time = params.get("end_time")
    start_value = params.get("start_value")
    end_value = params.get("end_value")
    curve_type = params.get("curve_type", "linear")
    num_points = params.get("num_points", 10)

    required_params = [
        "device_name",
        "parameter_name",
        "start_time",
        "end_time",
        "start_value",
        "end_value",
    ]
    missing_params = [p for p in required_params if params.get(p) is None]
    if missing_params:
        return f"Error: {', '.join(missing_params)} are required for draw_curve action"

    result = ableton.send_command(
        "draw_automation_curve",
        {
            "track_index": track_index,
            "device_name": device_name,
            "parameter_name": parameter_name,
            "start_time": start_time,
            "end_time": end_time,
            "start_value": start_value,
            "end_value": end_value,
            "curve_type": curve_type,
            "num_points": num_points,
        },
    )
    return json.dumps(result, indent=2)


def add_points(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    params = arguments["params"]
    device_name = params.get("device_name")
    parameter_name = params.get("parameter_name")
    points = params.get("points")

    if device_name is None or parameter_name is None or points is None:
        return "Error: device_name, parameter_name, and points are required for add_points action"

    point_list = json.loads(points) if isinstance(points, str) else points
    result = ableton.send_command(
        "add_automation_points",
        {
            "track_index": track_index,
            "device_name": device_name,
            "parameter_name": parameter_name,
            "points": point_list,
            "target": "arrangement",
        },
    )
    return json.dumps(result, indent=2)


ACTIONS: dict[str, Operation] = {
    "get": get,
    "set": set_automation,
    "clear": clear,
    "draw_curve": draw_curve,
    "add_points": add_points,
}
