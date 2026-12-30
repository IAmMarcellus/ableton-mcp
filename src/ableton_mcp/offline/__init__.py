"""Pure previews and local I/O actions that never borrow a Live connection."""

from importlib.util import find_spec
from pathlib import Path

from ableton_mcp.offline import history, loopback, midi
from ableton_mcp.offline.history import record_call as record_call
from ableton_mcp.offline.loopback import cleanup as cleanup
from ableton_mcp.offline.validation import Params


def capabilities() -> dict[str, bool]:
    return {
        "analysis": all(find_spec(name) is not None for name in ("numpy", "scipy", "soundfile")),
        "loopback": loopback.available(),
    }


def execute(tool: str, action: str, params: Params) -> Params:
    if (tool, action) == ("midi_transform", "preview"):
        return midi.preview(params)
    if tool == "session_feedback":
        return history.execute(action, params)
    if tool == "audio_analysis":
        if action in ("list_inputs", "record_loopback", "release_recording"):
            return loopback.execute(action, params)
        if not capabilities()["analysis"]:
            raise RuntimeError(
                "Install the optional ableton-mcp[analysis] extra for audio analysis"
            )
        from ableton_mcp.offline import analysis

        result = analysis.execute(action, params)
        if action == "analyze_capture":
            cleanup(Path(params["path"]))
        return result
    raise ValueError("Unknown offline action")
