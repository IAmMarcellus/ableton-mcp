"""Operations for track management."""

import json

from ableton_mcp.operations.context import Arguments, CommandClient, Operation


def group(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    track_indices = params.get("track_indices")
    if not track_indices:
        return "Error: track_indices parameter is required for group action"
    if not isinstance(track_indices, list) or len(track_indices) < 2:
        return "Error: track_indices must be a list of at least 2 track indices"
    result = ableton.send_command("group_tracks", {"track_indices": track_indices})
    return json.dumps(result, indent=2)


def get_info(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    result = ableton.send_command("get_track_info", {"track_index": track_index})
    return json.dumps(result, indent=2)


def set_name(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    params = arguments["params"]
    name = params.get("name")
    if name is None:
        return "Error: name parameter is required for set_name action"
    ableton.send_command("set_track_name", {"track_index": track_index, "name": name})
    return f"Set track {track_index} name to '{name}'"


def set_volume(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    params = arguments["params"]
    volume = params.get("volume")
    if volume is None:
        volume = params.get("value")  # Backward compatibility
    if volume is None:
        return "Error: volume parameter (or value for backward compatibility) is required for set_volume action"
    if not 0.0 <= volume <= 1.0:
        return "Error: volume must be between 0.0 and 1.0"
    ableton.send_command("set_track_volume", {"track_index": track_index, "value": volume})
    return f"Set track {track_index} volume to {volume}"


def set_pan(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    params = arguments["params"]
    pan = params.get("pan")
    if pan is None:
        return "Error: pan parameter is required for set_pan action"
    if isinstance(pan, bool) or not isinstance(pan, (int, float)) or not -1.0 <= pan <= 1.0:
        return "Error: pan must be between -1.0 and 1.0"
    ableton.send_command("set_track_pan", {"track_index": track_index, "pan": pan})
    return f"Set track {track_index} pan to {pan}"


def arm(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    ableton.send_command("arm_track", {"track_index": track_index})
    return f"Armed track {track_index} for recording"


def disarm(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    ableton.send_command("disarm_track", {"track_index": track_index})
    return f"Disarmed track {track_index}"


def mute(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    ableton.send_command("mute_track", {"track_index": track_index})
    return f"Muted track {track_index}"


def unmute(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    ableton.send_command("unmute_track", {"track_index": track_index})
    return f"Unmuted track {track_index}"


def solo(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    ableton.send_command("solo_track", {"track_index": track_index})
    return f"Soloed track {track_index}"


def unsolo(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    ableton.send_command("unsolo_track", {"track_index": track_index})
    return f"Unsoloed track {track_index}"


def ungroup(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    result = ableton.send_command("ungroup_tracks", {"group_track_index": track_index})
    return json.dumps(result, indent=2)


def get_group_info(ableton: CommandClient, arguments: Arguments) -> str:
    track_index = arguments["track_index"]
    result = ableton.send_command("get_group_info", {"track_index": track_index})
    return json.dumps(result, indent=2)


ACTIONS: dict[str, Operation] = {
    "group": group,
    "get_info": get_info,
    "set_name": set_name,
    "set_volume": set_volume,
    "set_pan": set_pan,
    "arm": arm,
    "disarm": disarm,
    "mute": mute,
    "unmute": unmute,
    "solo": solo,
    "unsolo": unsolo,
    "ungroup": ungroup,
    "get_group_info": get_group_info,
}
