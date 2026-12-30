"""Operations for midi program change."""

import json
import time
from typing import Any

from ableton_mcp.operations.context import Arguments, CommandClient, Operation


def _program_change_payload(track_index: int | None, params: dict[str, Any]) -> dict[str, Any]:
    payload = dict(params or {})
    if track_index is not None:
        payload["track_index"] = track_index
    return payload


def _is_program_change_bridge_initializing(result: dict[str, Any]) -> bool:
    if not isinstance(result, dict):
        return False
    if result.get("status") != "setup_required":
        return False
    if result.get("bridge_device_index") is None:
        return False
    message = str(result.get("message", "")).lower()
    return result.get("helper_ready") is False or "initializing" in message


def _retry_after_program_change_bridge_load(
    ableton: CommandClient,
    command_type: str,
    payload: dict[str, Any],
    result: dict[str, Any],
) -> dict[str, Any]:
    if not _is_program_change_bridge_initializing(result):
        return result

    attempts = max(1, int(payload.get("post_load_attempts", 8)))
    retry_delay = max(0.0, float(payload.get("post_load_retry_delay", 0.75)))
    retry_payload = dict(payload)
    retry_payload["load_if_missing"] = False
    retry_payload.pop("post_load_attempts", None)
    retry_payload.pop("post_load_retry_delay", None)

    if result.get("target_device_index") is not None:
        retry_payload["target_device_index"] = result["target_device_index"]

    last_result = result
    for _attempt in range(attempts):
        time.sleep(retry_delay)
        last_result = ableton.send_command(command_type, retry_payload, max_total_seconds=15.0)
        if not _is_program_change_bridge_initializing(last_result):
            return last_result

    return last_result


def status(ableton: CommandClient, arguments: Arguments) -> str:
    payload = _program_change_payload(arguments.get("track_index"), arguments["params"])
    result = ableton.send_command("midi_program_change_status", payload, max_total_seconds=10.0)
    return json.dumps(result, indent=2)


def ensure_bridge(ableton: CommandClient, arguments: Arguments) -> str:
    payload = _program_change_payload(arguments.get("track_index"), arguments["params"])
    if "track_index" not in payload:
        return "Error: track_index is required for ensure_bridge"
    if "target_device_index" not in payload:
        return "Error: params.target_device_index is required for ensure_bridge"
    result = ableton.send_command(
        "ensure_midi_program_change_bridge", payload, max_total_seconds=15.0
    )
    result = _retry_after_program_change_bridge_load(
        ableton,
        "ensure_midi_program_change_bridge",
        payload,
        result,
    )
    return json.dumps(result, indent=2)


def send(ableton: CommandClient, arguments: Arguments) -> str:
    payload = _program_change_payload(arguments.get("track_index"), arguments["params"])
    if "track_index" not in payload:
        return "Error: track_index is required for send"
    if "target_device_index" not in payload:
        return "Error: params.target_device_index is required for send"
    if payload.get("program") is None:
        return "Error: params.program is required for send"
    result = ableton.send_command("send_midi_program_change", payload, max_total_seconds=15.0)
    result = _retry_after_program_change_bridge_load(
        ableton,
        "send_midi_program_change",
        payload,
        result,
    )
    return json.dumps(result, indent=2)


ACTIONS: dict[str, Operation] = {
    "status": status,
    "ensure_bridge": ensure_bridge,
    "send": send,
}
