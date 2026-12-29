"""Operations for session control."""

import json

from ableton_mcp.domain.musical_time import bars_to_beats
from ableton_mcp.operations.context import Arguments, CommandClient, Operation, session_meter


def get_info(ableton: CommandClient, arguments: Arguments) -> str:
    result = ableton.send_command("get_session_info", {})
    return json.dumps(result, indent=2)


def set_tempo(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    tempo = params.get("tempo")
    if tempo is None:
        return "Error: tempo parameter is required for set_tempo action"
    ableton.send_command("set_tempo", {"tempo": tempo})
    return f"Set tempo to {tempo} BPM"


def start_playback(ableton: CommandClient, arguments: Arguments) -> str:
    ableton.send_command("start_playback")
    return "Started playback"


def stop_playback(ableton: CommandClient, arguments: Arguments) -> str:
    ableton.send_command("stop_playback")
    return "Stopped playback"


def continue_playing(ableton: CommandClient, arguments: Arguments) -> str:
    result = ableton.send_command("continue_playing", {})
    return json.dumps(result, indent=2)


def set_playhead(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    time_bars = params.get("time")
    if time_bars is None:
        return "Error: time parameter (in bars) is required for set_playhead action"
    # Convert bars to beats
    beats_per_bar = session_meter(ableton)
    time_beats = bars_to_beats(time_bars, beats_per_bar)

    ableton.send_command("set_song_time", {"time": time_beats})
    return f"Set playhead to bar {time_bars}"


def jump_by(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    bars = params.get("bars")
    if bars is None:
        return "Error: bars parameter is required for jump_by action"
    beats_per_bar = session_meter(ableton)
    beats = bars_to_beats(bars, beats_per_bar)

    result = ableton.send_command("jump_by", {"beats": beats})
    return json.dumps(result, indent=2)


def get_cue_points(ableton: CommandClient, arguments: Arguments) -> str:
    result = ableton.send_command("get_cue_points", {})
    # Convert cue point times to bars for readability
    beats_per_bar = session_meter(ableton)
    for cue in result.get("cue_points", []):
        cue["time_bars"] = cue["time"] / beats_per_bar
    return json.dumps(result, indent=2)


def jump_to_cue_point(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    index = params.get("index")
    if index is None:
        return "Error: index parameter is required for jump_to_cue_point action"
    result = ableton.send_command("jump_to_cue_point", {"index": index})
    return json.dumps(result, indent=2)


def set_loop_range(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    start_bars = params.get("start")
    length_bars = params.get("length")
    if start_bars is None or length_bars is None:
        return "Error: start and length parameters (in bars) are required for set_loop_range action"
    beats_per_bar = session_meter(ableton)

    ableton.send_command(
        "set_loop_range",
        {
            "start": bars_to_beats(start_bars, beats_per_bar),
            "length": bars_to_beats(length_bars, beats_per_bar, duration=True),
        },
    )
    return f"Set loop range: start bar {start_bars}, length {length_bars} bars"


def set_loop_enabled(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    enabled = params.get("enabled")
    if enabled is None:
        return "Error: enabled parameter is required for set_loop_enabled action"
    result = ableton.send_command("set_loop_enabled", {"enabled": enabled})
    return json.dumps(result, indent=2)


ACTIONS: dict[str, Operation] = {
    "get_info": get_info,
    "set_tempo": set_tempo,
    "start_playback": start_playback,
    "stop_playback": stop_playback,
    "continue_playing": continue_playing,
    "set_playhead": set_playhead,
    "jump_by": jump_by,
    "get_cue_points": get_cue_points,
    "jump_to_cue_point": jump_to_cue_point,
    "set_loop_range": set_loop_range,
    "set_loop_enabled": set_loop_enabled,
}
