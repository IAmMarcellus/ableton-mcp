# Consolidated native MIDI clip Program Change functionality for AbletonMCP
import json
import logging
from typing import Any, Dict, Optional

from mcp.server.fastmcp import Context

from . import mcp, get_ableton_connection


logger = logging.getLogger("AbletonMCPServer")


def _beats_per_bar(ableton) -> float:
    session = ableton.send_command("get_session_info", {})
    if not isinstance(session, dict) or not session:
        logger.warning("get_session_info returned empty or invalid data; defaulting to 4/4")
        num, den = 4, 4
    else:
        num = session.get("signature_numerator", 4)
        den = session.get("signature_denominator", 4)
    beats_per_bar = float(num) * (4.0 / float(den)) if den else float(num)
    if beats_per_bar <= 0:
        logger.warning(f"Invalid time signature reported ({num}/{den}); defaulting beats_per_bar to 4.0")
        beats_per_bar = 4.0
    return beats_per_bar


def _payload(track_index: Optional[int], params: Dict[str, Any]) -> Dict[str, Any]:
    payload = dict(params or {})
    if track_index is not None:
        payload["track_index"] = track_index
    return payload


@mcp.tool()
def native_program_change(ctx: Context, action: str, track_index: Optional[int] = None, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Send MIDI Bank/Sub-bank/Program Change using Ableton Live's native MIDI clip fields.

    Parameters:
    - action: The action to perform
    - track_index: The MIDI track that should receive the Program Change
    - params: Optional parameters for the action

    Actions:
    - status: Inspect reserved Program Change clip availability for the track
    - send: Create/reuse a reserved MIDI clip, set Bank/Sub-bank/Program Change, and fire it
      (params: {"program": 1-128, "bank": 1-128|null, "sub_bank": 1-128|null, "clip_index": int, "slot_policy": "reserved_empty"|"requested"})
    """
    try:
        params = params or {}
        payload = _payload(track_index, params)

        with get_ableton_connection() as ableton:
            if action == "status":
                if "track_index" not in payload:
                    return "Error: track_index is required for status"
                result = ableton.send_command("native_program_change_status", payload, max_total_seconds=10.0)
                return json.dumps(result, indent=2)

            if action == "send":
                if "track_index" not in payload:
                    return "Error: track_index is required for send"
                if payload.get("program") is None:
                    return "Error: params.program is required for send"

                if "length" in payload and payload.get("length") is not None:
                    length_bars = float(payload.get("length"))
                else:
                    length_bars = 1.0
                payload["length"] = length_bars * _beats_per_bar(ableton)

                result = ableton.send_command("send_native_program_change", payload, max_total_seconds=15.0)
                return json.dumps(result, indent=2)

            return "Error: Unknown action '{0}'. Available actions: status, send".format(action)
    except Exception as e:
        logger.error(f"Error in native_program_change: {str(e)}")
        return f"Error: {str(e)}"
