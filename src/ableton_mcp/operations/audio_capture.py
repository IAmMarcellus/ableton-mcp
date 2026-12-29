"""Coordinate the existing audio helper and restore playback after a started capture."""

import json
import math
import os
import tempfile
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from ableton_mcp.operations.context import Arguments, CommandClient, Operation
from ableton_mcp.transport.protocol import TransportError

DEFAULT_CAPTURE_DIR = os.path.join(tempfile.gettempdir(), "ableton-mcp-captures")


def _float_param(params: Arguments, name: str, default: float, minimum: float = 0.0) -> float:
    raw = params.get(name)
    try:
        value = default if raw is None else float(raw)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a number") from exc
    if not math.isfinite(value) or value < minimum:
        raise ValueError(f"{name} must be finite and at least {minimum}")
    return value


def _build_output_path(scope: str, params: dict[str, Any]) -> str:
    explicit_path = params.get("output_path")
    if explicit_path:
        output_path = os.path.abspath(os.path.expanduser(str(explicit_path)))
        if os.path.splitext(output_path)[1].lower() != ".wav":
            raise ValueError("output_path must end with .wav")
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        return output_path

    output_dir = (
        params.get("output_dir") or os.environ.get("ABLETON_MCP_CAPTURE_DIR") or DEFAULT_CAPTURE_DIR
    )
    output_dir = os.path.abspath(os.path.expanduser(str(output_dir)))
    os.makedirs(output_dir, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filename = f"ableton_capture_{scope}_{timestamp}_{uuid.uuid4().hex[:8]}.wav"
    return os.path.join(output_dir, filename)


def _wait_for_stable_file(
    path: str, timeout_seconds: float, poll_interval: float = 0.25
) -> dict[str, Any]:
    deadline = time.monotonic() + max(timeout_seconds, 0.0)
    last_size = -1
    stable_seen = 0

    while time.monotonic() < deadline:
        if os.path.exists(path):
            size = os.path.getsize(path)
            if size > 44 and size == last_size:
                stable_seen += 1
                if stable_seen >= 2:
                    return {"exists": True, "size_bytes": size, "stable": True}
            else:
                stable_seen = 0
                last_size = size
        time.sleep(poll_interval)

    if os.path.exists(path):
        return {
            "exists": True,
            "size_bytes": os.path.getsize(path),
            "stable": False,
        }
    return {"exists": False, "size_bytes": 0, "stable": False}


def _wait_for_helper_ready(
    ableton: CommandClient, helper_port: int, timeout_seconds: float, poll_interval: float = 0.5
) -> dict[str, Any]:
    deadline = time.monotonic() + max(timeout_seconds, 0.0)
    last_status: dict[str, Any] = {}

    while True:
        last_status = ableton.send_command(
            "audio_capture_status",
            {"helper_port": helper_port},
            max_total_seconds=10.0,
        )

        if last_status.get("status") == "ok":
            return last_status

        if time.monotonic() >= deadline:
            break
        time.sleep(poll_interval)

    helper_error = last_status.get("helper_error") or "helper did not report ready"
    raise RuntimeError(f"Audio capture helper did not become ready: {helper_error}")


def _start_params(scope: str, params: Arguments, capture_id: str, output_path: str) -> Arguments:
    duration_beats = None
    if params.get("duration_beats") is not None:
        duration_beats = _float_param(params, "duration_beats", 0.0)
        if duration_beats <= 0:
            raise ValueError("duration_beats must be positive")
    max_duration_seconds = _float_param(params, "max_duration_seconds", 120.0, minimum=0.1)
    tail_seconds = _float_param(params, "tail_seconds", 0.25, minimum=0.0)
    record_scope = params.get("record_scope", "master")
    if record_scope not in ["master", "track"]:
        raise ValueError("record_scope must be master or track")
    if scope == "master" and record_scope != "master":
        raise ValueError("capture_master only supports record_scope master")

    start_params: Arguments = {
        "capture_id": capture_id,
        "scope": scope,
        "record_scope": record_scope,
        "file_path": output_path,
        "duration_beats": duration_beats,
        "max_duration_seconds": max_duration_seconds,
        "tail_seconds": tail_seconds,
        "helper_port": int(params.get("helper_port", 9878)),
    }

    if scope == "session_clip":
        if "track_index" not in params or "clip_index" not in params:
            raise ValueError("track_index and clip_index are required for capture_session_clip")
        start_params["track_index"] = int(params["track_index"])
        start_params["clip_index"] = int(params["clip_index"])

    return start_params


def _capture(ableton: CommandClient, action: str, params: Arguments) -> str:
    scope = "master" if action == "capture_master" else "session_clip"
    helper_ready_timeout = _float_param(params, "helper_ready_timeout_seconds", 20.0)
    post_roll_seconds = _float_param(params, "post_roll_seconds", 0.1)
    file_timeout = _float_param(params, "file_timeout_seconds", 5.0)
    output_path = _build_output_path(scope, params)
    capture_id = uuid.uuid4().hex
    start_params = _start_params(scope, params, capture_id, output_path)
    record_scope = start_params["record_scope"]
    tail_seconds = start_params["tail_seconds"]
    finish_result: dict[str, Any] = {}
    warnings: list[str] = []

    prepare_result = ableton.send_command(
        "prepare_audio_capture", start_params, max_total_seconds=10.0
    )

    helper_status = _wait_for_helper_ready(
        ableton, start_params["helper_port"], helper_ready_timeout
    )

    start_result = ableton.send_command("start_audio_capture", start_params, max_total_seconds=20.0)

    try:
        duration_seconds = float(start_result.get("duration_seconds", 0.0))
        if not math.isfinite(duration_seconds) or duration_seconds <= 0:
            raise ValueError("Ableton returned an invalid capture duration")
        time.sleep(duration_seconds + tail_seconds + post_roll_seconds)
    finally:
        # The helper has acknowledged the start. Restore playback once even if
        # its reply was malformed or our wait was interrupted.
        try:
            finish_result = ableton.send_command(
                "finish_audio_capture",
                {"capture_id": capture_id, "helper_port": start_params["helper_port"]},
                max_total_seconds=10.0,
            )
        except (TransportError, OSError, ValueError) as exc:
            warnings.append(f"finish_audio_capture failed: {exc}")

    file_state = _wait_for_stable_file(output_path, file_timeout)

    response: Arguments = {
        "status": "ok" if file_state["exists"] and file_state["size_bytes"] > 44 else "error",
        "path": output_path,
        "format": "wav",
        "scope": scope,
        "record_scope": start_result.get("record_scope", record_scope),
        "track_index": start_params.get("track_index"),
        "clip_index": start_params.get("clip_index"),
        "capture_id": capture_id,
        "duration_seconds": duration_seconds,
        "duration_beats": start_result.get("duration_beats"),
        "sample_rate": None,
        "size_bytes": file_state["size_bytes"],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "warnings": (
            warnings
            + prepare_result.get("warnings", [])
            + start_result.get("warnings", [])
            + finish_result.get("warnings", [])
        ),
        "prepare": prepare_result,
        "helper_status": helper_status,
        "helper": start_result.get("helper", {}),
        "restore": finish_result.get("restore", {}),
    }

    if response["status"] == "error":
        response["message"] = "Capture did not produce a non-empty WAV file"
    elif not file_state["stable"]:
        response["warnings"].append(
            "Captured file exists but size was not observed as stable before timeout"
        )

    return json.dumps(response, indent=2)


def status(ableton: CommandClient, arguments: Arguments) -> str:
    result = ableton.send_command(
        "audio_capture_status", arguments["params"], max_total_seconds=10.0
    )
    return json.dumps(result, indent=2)


def capture_master(ableton: CommandClient, arguments: Arguments) -> str:
    return _capture(ableton, "capture_master", arguments["params"])


def capture_session_clip(ableton: CommandClient, arguments: Arguments) -> str:
    return _capture(ableton, "capture_session_clip", arguments["params"])


ACTIONS: dict[str, Operation] = {
    "status": status,
    "capture_master": capture_master,
    "capture_session_clip": capture_session_clip,
}
