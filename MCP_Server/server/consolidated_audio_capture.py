# Audio capture functionality for AbletonMCP
import json
import logging
import os
import tempfile
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from mcp.server.fastmcp import Context

from . import get_ableton_connection, mcp

logger = logging.getLogger("AbletonMCPServer")

DEFAULT_CAPTURE_DIR = os.path.join(tempfile.gettempdir(), "ableton-mcp-captures")
SUPPORTED_CAPTURE_ACTIONS = "status, capture_master, capture_session_clip"


def _safe_float(value: Any, default: Optional[float] = None) -> Optional[float]:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _float_param(params: Dict[str, Any], name: str, default: float, minimum: Optional[float] = None) -> float:
    value = _safe_float(params.get(name), default)
    if value is None:
        value = default
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    return value


def _build_output_path(scope: str, params: Dict[str, Any]) -> str:
    explicit_path = params.get("output_path")
    if explicit_path:
        output_path = os.path.abspath(os.path.expanduser(str(explicit_path)))
        if os.path.splitext(output_path)[1].lower() != ".wav":
            raise ValueError("output_path must end with .wav")
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        return output_path

    output_dir = params.get("output_dir") or os.environ.get("ABLETON_MCP_CAPTURE_DIR") or DEFAULT_CAPTURE_DIR
    output_dir = os.path.abspath(os.path.expanduser(str(output_dir)))
    os.makedirs(output_dir, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filename = f"ableton_capture_{scope}_{timestamp}_{uuid.uuid4().hex[:8]}.wav"
    return os.path.join(output_dir, filename)


def _wait_for_stable_file(path: str, timeout_seconds: float, poll_interval: float = 0.25) -> Dict[str, Any]:
    deadline = time.time() + max(timeout_seconds, 0.0)
    last_size = -1
    stable_seen = 0

    while time.time() < deadline:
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


def _wait_for_helper_ready(helper_port: int, timeout_seconds: float, poll_interval: float = 0.5) -> Dict[str, Any]:
    deadline = time.time() + max(timeout_seconds, 0.0)
    last_status: Dict[str, Any] = {}

    while True:
        with get_ableton_connection() as ableton:
            last_status = ableton.send_command(
                "audio_capture_status",
                {"helper_port": helper_port},
                max_total_seconds=10.0,
            )

        if last_status.get("status") == "ok":
            return last_status

        if time.time() >= deadline:
            break
        time.sleep(poll_interval)

    helper_error = last_status.get("helper_error") or "helper did not report ready"
    raise RuntimeError(f"Audio capture helper did not become ready: {helper_error}")


def _capture(action: str, params: Dict[str, Any]) -> str:
    scope = "master" if action == "capture_master" else "session_clip"
    output_path = _build_output_path(scope, params)
    capture_id = uuid.uuid4().hex
    duration_beats = _safe_float(params.get("duration_beats"))
    max_duration_seconds = _float_param(params, "max_duration_seconds", 120.0, minimum=0.1)
    tail_seconds = _float_param(params, "tail_seconds", 0.25, minimum=0.0)
    record_scope = params.get("record_scope", "master")
    if record_scope not in ["master", "track"]:
        raise ValueError("record_scope must be master or track")
    if scope == "master" and record_scope != "master":
        raise ValueError("capture_master only supports record_scope master")

    start_params = {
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
            return json.dumps({
                "status": "error",
                "message": "track_index and clip_index are required for capture_session_clip",
            }, indent=2)
        start_params["track_index"] = int(params["track_index"])
        start_params["clip_index"] = int(params["clip_index"])

    finish_result: Dict[str, Any] = {}
    prepare_result: Dict[str, Any] = {}
    helper_status: Dict[str, Any] = {}
    warnings = []

    with get_ableton_connection() as ableton:
        prepare_result = ableton.send_command("prepare_audio_capture", start_params, max_total_seconds=10.0)

    helper_ready_timeout = _float_param(params, "helper_ready_timeout_seconds", 20.0, minimum=0.0)
    helper_status = _wait_for_helper_ready(start_params["helper_port"], helper_ready_timeout)

    with get_ableton_connection() as ableton:
        start_result = ableton.send_command("start_audio_capture", start_params, max_total_seconds=20.0)

    duration_seconds = float(start_result.get("duration_seconds", 0.0))
    if duration_seconds <= 0:
        raise ValueError("Ableton returned an invalid capture duration")

    post_roll_seconds = _float_param(params, "post_roll_seconds", 0.1, minimum=0.0)
    wait_before_finish = duration_seconds + tail_seconds + post_roll_seconds
    time.sleep(wait_before_finish)

    try:
        with get_ableton_connection() as ableton:
            finish_result = ableton.send_command(
                "finish_audio_capture",
                {"capture_id": capture_id, "helper_port": start_params["helper_port"]},
                max_total_seconds=10.0,
            )
    except Exception as exc:
        warnings.append(f"finish_audio_capture failed: {exc}")

    file_timeout = _float_param(params, "file_timeout_seconds", 5.0, minimum=0.0)
    file_state = _wait_for_stable_file(output_path, file_timeout)

    response = {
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
            warnings +
            prepare_result.get("warnings", []) +
            start_result.get("warnings", []) +
            finish_result.get("warnings", [])
        ),
        "prepare": prepare_result,
        "helper_status": helper_status,
        "helper": start_result.get("helper", {}),
        "restore": finish_result.get("restore", {}),
    }

    if response["status"] == "error":
        response["message"] = "Capture did not produce a non-empty WAV file"
    elif not file_state["stable"]:
        response["warnings"].append("Captured file exists but size was not observed as stable before timeout")

    return json.dumps(response, indent=2)


@mcp.tool()
def audio_capture(ctx: Context, action: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Capture rendered Ableton audio to a local WAV file.

    Actions:
    - status: Check helper/device availability.
    - capture_master: Capture the main/master output.
    - capture_session_clip: Fire and capture a Session View clip.

    The tool returns file metadata only. Callers should base64-encode the WAV
    themselves before sending it to an audio-capable model.
    """
    try:
        params = params or {}

        if action == "status":
            with get_ableton_connection() as ableton:
                result = ableton.send_command("audio_capture_status", params, max_total_seconds=10.0)
            return json.dumps(result, indent=2)

        if action in ["capture_master", "capture_session_clip"]:
            return _capture(action, params)

        return f"Error: Unknown action '{action}'. Available actions: {SUPPORTED_CAPTURE_ACTIONS}"
    except Exception as e:
        logger.error(f"Error in audio_capture: {str(e)}")
        return json.dumps({"status": "error", "message": str(e)}, indent=2)
