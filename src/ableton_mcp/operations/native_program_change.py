"""Operations for native program change."""

import json
from typing import Any

from ableton_mcp.domain.musical_time import bars_to_beats
from ableton_mcp.operations.context import Arguments, CommandClient, Operation, session_meter


def _payload(track_index: int | None, params: dict[str, Any]) -> dict[str, Any]:
    payload = dict(params or {})
    if track_index is not None:
        payload["track_index"] = track_index
    return payload


def status(ableton: CommandClient, arguments: Arguments) -> str:
    payload = _payload(arguments.get("track_index"), arguments["params"])
    if "track_index" not in payload:
        return "Error: track_index is required for status"
    result = ableton.send_command("native_program_change_status", payload, max_total_seconds=10.0)
    return json.dumps(result, indent=2)


def send(ableton: CommandClient, arguments: Arguments) -> str:
    payload = _payload(arguments.get("track_index"), arguments["params"])
    if "track_index" not in payload:
        return "Error: track_index is required for send"
    if payload.get("program") is None:
        return "Error: params.program is required for send"

    if "length" in payload and payload.get("length") is not None:
        length_bars = payload["length"]
    else:
        length_bars = 1.0
    payload["length"] = bars_to_beats(length_bars, session_meter(ableton), duration=True)

    result = ableton.send_command("send_native_program_change", payload, max_total_seconds=15.0)
    return json.dumps(result, indent=2)


ACTIONS: dict[str, Operation] = {
    "status": status,
    "send": send,
}
