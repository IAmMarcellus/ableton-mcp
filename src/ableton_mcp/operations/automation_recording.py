"""Operations for automation recording."""

import json

from ableton_mcp.operations.context import Arguments, CommandClient, Operation


def start(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    track_index = params.get("track_index")
    result = ableton.send_command("start_automation_recording", {"track_index": track_index})
    return json.dumps(result, indent=2)


def stop(ableton: CommandClient, arguments: Arguments) -> str:
    result = ableton.send_command("stop_automation_recording", {})
    return json.dumps(result, indent=2)


def get_status(ableton: CommandClient, arguments: Arguments) -> str:
    result = ableton.send_command("get_automation_recording_status", {})
    return json.dumps(result, indent=2)


ACTIONS: dict[str, Operation] = {
    "start": start,
    "stop": stop,
    "get_status": get_status,
}
