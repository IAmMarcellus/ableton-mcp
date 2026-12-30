"""Validate the public selector before borrowing a connection for the whole operation."""

import json
import time
from collections.abc import Callable
from contextlib import AbstractContextManager

from ableton_mcp import offline
from ableton_mcp.domain.indices import lookup_index
from ableton_mcp.offline import history
from ableton_mcp.operations.context import Arguments, CommandClient
from ableton_mcp.tools import runtime
from ableton_mcp.tools.bindings import BINDINGS, OFFLINE


def selectors(tool_name: str) -> list[str]:
    return list(BINDINGS[tool_name])


def _validate_indices(fields: Arguments) -> None:
    for key in (
        "track_index",
        "sidechain_track_index",
        "device_index",
        "clip_index",
        "rack_device_index",
        "target_device_index",
        "send_index",
        "parameter_index",
        "preset_index",
        "band_index",
        "scene_index",
        "chain_index",
        "cue_index",
        "destination_index",
    ):
        if fields.get(key) is not None:
            lookup_index(fields[key], key)
    indices = fields.get("track_indices")
    if isinstance(indices, list):
        for index in indices:
            lookup_index(index, "track_indices")


def _arguments(tool: str, selector: str, arguments: Arguments) -> Arguments:
    supplied = arguments.get("params")
    if supplied is not None and not isinstance(supplied, dict):
        raise ValueError("params must be an object")
    params: Arguments = supplied if supplied is not None else {}
    _validate_indices(arguments)
    _validate_indices(params)
    if tool != "mixer_control" and params.get("input_channel") is not None:
        lookup_index(params["input_channel"], "input_channel")
    runtime.check_params(tool, selector, params)
    if tool == "session_control" and selector == "jump_to_cue_point" and "index" in params:
        lookup_index(params["index"], "index")
    spec = BINDINGS[tool][selector].spec
    if spec:
        for key in spec["required_top_level"]:
            if arguments.get(key) is None:
                # Older program-change clients sent track_index inside params.
                if tool in {"midi_program_change", "native_program_change"} and key in params:
                    continue
                raise ValueError(f"{key} parameter is required for '{selector}'")
    return {**arguments, "params": params}


def _execute(
    tool_name: str,
    selector: str,
    arguments: Arguments,
    connection_factory: Callable[[], AbstractContextManager[CommandClient]],
) -> str:
    choices = selectors(tool_name)
    if selector not in choices:
        if tool_name == "track_creation":
            return f"Error: Unknown track type '{selector}'. Available types: {', '.join(choices)}"
        return f"Error: Unknown action '{selector}'. Available actions: {', '.join(choices)}"
    operation = BINDINGS[tool_name][selector].operation
    if operation is None:
        return "Error: Recording queries are unsupported by the Remote Script"
    try:
        validated = _arguments(tool_name, selector, arguments)
        if tool_name in OFFLINE:
            return json.dumps(
                offline.execute(tool_name, selector, validated["params"]), allow_nan=False
            )
        if tool_name == "runtime_info" and selector == "offline":
            return runtime.status(None)
        with connection_factory() as client:
            if tool_name == "runtime_info":
                return runtime.status(client)
            runtime.preflight(client, tool_name, selector, validated["params"])
            history.poll(lambda: client.send_command("drain_passive_events", {}))

            def snapshot() -> Arguments:
                return client.send_command("drain_passive_events", {"snapshot": True})

            history.snapshot("before", snapshot)
            result = operation(client, validated)
            history.snapshot("after", snapshot)
            return result
    except Exception as exc:  # noqa: BLE001 - MCP v1 returns failures as text at this boundary.
        if tool_name == "audio_capture":
            return json.dumps({"status": "error", "message": str(exc)}, indent=2)
        return f"Error: {exc}"


def invoke(
    tool_name: str,
    selector: str,
    arguments: Arguments,
    connection_factory: Callable[[], AbstractContextManager[CommandClient]],
) -> str:
    started = time.monotonic()
    result = _execute(tool_name, selector, arguments, connection_factory)
    if tool_name != "session_feedback":
        try:
            offline.record_call(
                tool_name, selector, arguments, result, (time.monotonic() - started) * 1000
            )
        except Exception:  # noqa: BLE001 - local history must never mask a completed Live edit
            pass
    return result
