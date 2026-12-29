"""Track creation dispatches on track_type instead of action."""

from functools import partial

from ableton_mcp.operations.context import Arguments, CommandClient, Operation


def create(command: str, label: str, ableton: CommandClient, arguments: Arguments) -> str:
    name = arguments.get("name")
    result = ableton.send_command(command, {"name": name} if name else {})
    if "index" in result and "name" in result:
        return f"Created new {label} track: {result['name']} (index: {result['index']})"
    error = result.get("error", "Unknown error") if result else "No response from Ableton"
    return f"Error creating {label} track: {error}"


ACTIONS: dict[str, Operation] = {
    "midi": partial(create, "create_midi_track", "MIDI"),
    "audio": partial(create, "create_audio_track", "audio"),
    "return": partial(create, "create_return_track", "return"),
}
