# Consolidated MIDI Program Change bridge functionality for AbletonMCP
import json
import logging
import time
from typing import Dict, Any, Optional

from mcp.server.fastmcp import Context

from . import mcp, get_ableton_connection


logger = logging.getLogger("AbletonMCPServer")


def _program_change_payload(track_index: Optional[int], params: Dict[str, Any]) -> Dict[str, Any]:
    payload = dict(params or {})
    if track_index is not None:
        payload["track_index"] = track_index
    return payload


def _is_program_change_bridge_initializing(result: Dict[str, Any]) -> bool:
    if not isinstance(result, dict):
        return False
    if result.get("status") != "setup_required":
        return False
    if result.get("bridge_device_index") is None:
        return False
    message = str(result.get("message", "")).lower()
    return result.get("helper_ready") is False or "initializing" in message


def _retry_after_program_change_bridge_load(
    ableton,
    command_type: str,
    payload: Dict[str, Any],
    result: Dict[str, Any],
) -> Dict[str, Any]:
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


@mcp.tool()
def midi_program_change(ctx: Context, action: str, track_index: Optional[int] = None, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Send MIDI Bank/Sub-bank/Program Change through the AbletonMCP Max for Live bridge.

    Parameters:
    - action: The action to perform
    - track_index: The track containing the target instrument
    - params: Optional parameters for the action

    Actions:
    - status: Check Program Change bridge helper status
    - ensure_bridge: Ensure the M4L bridge is loaded before the target device (params: {"target_device_index": int})
    - send: Send Bank/Sub-bank/Program Change to the target device (params: {"target_device_index": int, "program": 1-128, "bank": 1-128|null, "sub_bank": 1-128|null, "channel": 1-16})
    """
    try:
        params = params or {}
        payload = _program_change_payload(track_index, params)

        with get_ableton_connection() as ableton:
            if action == "status":
                result = ableton.send_command("midi_program_change_status", payload, max_total_seconds=10.0)
                return json.dumps(result, indent=2)

            if action == "ensure_bridge":
                if "track_index" not in payload:
                    return "Error: track_index is required for ensure_bridge"
                if "target_device_index" not in payload:
                    return "Error: params.target_device_index is required for ensure_bridge"
                result = ableton.send_command("ensure_midi_program_change_bridge", payload, max_total_seconds=15.0)
                result = _retry_after_program_change_bridge_load(
                    ableton,
                    "ensure_midi_program_change_bridge",
                    payload,
                    result,
                )
                return json.dumps(result, indent=2)

            if action == "send":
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

            return "Error: Unknown action '{0}'. Available actions: status, ensure_bridge, send".format(action)
    except Exception as e:
        logger.error(f"Error in midi_program_change: {str(e)}")
        return f"Error: {str(e)}"
