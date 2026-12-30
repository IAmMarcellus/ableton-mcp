"""Operations for recording control."""

from ableton_mcp.operations.context import Arguments, CommandClient, Operation


def start(ableton: CommandClient, arguments: Arguments) -> str:
    ableton.send_command("start_recording", {})
    return "Started recording"


def stop(ableton: CommandClient, arguments: Arguments) -> str:
    ableton.send_command("stop_recording", {})
    return "Stopped recording"


ACTIONS: dict[str, Operation | None] = {
    "start": start,
    "stop": stop,
    # Retain the v1 catalog entries without attempting unknown wire commands.
    "get_status": None,
    "get_recording_length": None,
}
