"""Operations for midi program change."""

import json
import time
from typing import Any

from ableton_mcp.operations.context import Arguments, CommandClient, Operation


def _max_wait(params: Arguments, name: str, default: float, low: float, high: float) -> float:
    value = params.get(name, default)
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"{name} must be a number between {low} and {high}")
    return float(value)


def _retries(params: Arguments) -> tuple[int, float]:
    attempts = params.get("post_load_attempts", 8)
    if type(attempts) is not int or not 1 <= attempts <= 8:
        raise ValueError("post_load_attempts must be an integer between 1 and 8")
    return attempts, _max_wait(params, "post_load_retry_delay", 0.75, 0, 1)


def _program_change_payload(track_index: int | None, params: dict[str, Any]) -> dict[str, Any]:
    payload = dict(params or {})
    # Validate before even the first request, including for legacy scripts.
    _retries(payload)
    timeout = _max_wait(payload, "helper_timeout", 1, 0.05, 2)
    delay = _max_wait(payload, "helper_retry_delay", 0.25, 0, 1)
    attempts = payload.get("helper_status_attempts", 1)
    if type(attempts) is not int or not 1 <= attempts <= 5:
        raise ValueError("helper_status_attempts must be an integer between 1 and 5")
    if attempts * timeout + (attempts - 1) * delay > 5:
        raise ValueError("Helper status attempts must fit within five seconds")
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

    attempts, retry_delay = _retries(payload)
    deadline = time.monotonic() + 20.0
    retry_payload = dict(payload)
    retry_payload["load_if_missing"] = False
    retry_payload.pop("post_load_attempts", None)
    retry_payload.pop("post_load_retry_delay", None)
    retry_payload.pop("force_reload", None)
    retry_payload.pop("reload_helper", None)

    if result.get("target_device_index") is not None:
        retry_payload["target_device_index"] = result["target_device_index"]

    last_result = result
    for _attempt in range(attempts):
        if time.monotonic() + retry_delay >= deadline:
            break
        time.sleep(retry_delay)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        last_result = ableton.send_command(
            command_type, retry_payload, max_total_seconds=min(remaining, 15.0)
        )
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
