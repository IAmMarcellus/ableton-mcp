# Consolidated clip management functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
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

def _program_change_payload(params: Dict[str, Any]) -> Dict[str, Any]:
    payload = {}
    for key in ["bank", "sub_bank", "program", "name"]:
        if key in params:
            payload[key] = params[key]
    return payload

@mcp.tool()
def clip_management(ctx: Context, action: str, track_index: int, clip_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Manage clips in Ableton Live.
    
    Parameters:
    - action: The action to perform on the clip
    - track_index: The index of the track (0-based)
    - clip_index: The index of the clip slot (0-based)
    - params: Optional parameters for the action
    
    Actions:
    - get_info: Get information about a clip
    - create: Create a new clip (requires params: {"length": float})
    - fire: Fire/play a clip
    - stop: Stop a clip
    - set_name: Set clip name (requires params: {"name": str})
    - set_length: Set clip length (requires params: {"length": float})
    - set_loop: Set clip loop state (requires params: {"loop": bool})
    - get_program_change: Get MIDI Bank/Sub-bank/Program Change values
    - set_program_change: Set MIDI Bank/Sub-bank/Program Change values (params: {"bank": 1-128|null, "sub_bank": 1-128|null, "program": 1-128|null})
    - send_program_change: Create/reuse this MIDI clip, set Program Change values, and fire it (requires params: {"program": 1-128})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get_info":
                # Get track info which includes clip information
                result = ableton.send_command("get_track_info", {
                    "track_index": track_index
                })
                
                # Extract specific clip information
                clip_slots = result.get("clip_slots", [])
                if clip_index < len(clip_slots):
                    clip_info = {
                        "track_index": track_index,
                        "clip_index": clip_index,
                        "track_name": result.get("name", ""),
                        "clip_slot": clip_slots[clip_index]
                    }
                    return json.dumps(clip_info, indent=2)
                else:
                    return f"Error: Clip index {clip_index} is out of range for track {track_index}"
                
            elif action == "create":
                # Treat incoming length as BARS; convert to BEATS for Live
                length_bars = params.get("length", 4.0)  # Default to 4 bars
                length_beats = float(length_bars) * _beats_per_bar(ableton)

                result = ableton.send_command("create_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "length": length_beats
                })
                return f"Created clip at track {track_index}, slot {clip_index} with length {length_bars} bars"
                
            elif action == "fire":
                result = ableton.send_command("fire_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index
                })
                return f"Fired clip at track {track_index}, slot {clip_index}"
                
            elif action == "stop":
                result = ableton.send_command("stop_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index
                })
                return f"Stopped clip at track {track_index}, slot {clip_index}"
                
            elif action == "set_name":
                name = params.get("name")
                if name is None:
                    return "Error: name parameter is required for set_name action"
                result = ableton.send_command("set_clip_name", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "name": name
                })
                return f"Set clip name to '{name}'"
                
            elif action == "set_length":
                length_bars = params.get("length")
                if length_bars is None:
                    return "Error: length parameter is required for set_length action"
                # Convert bars -> beats using session time signature
                length_beats = float(length_bars) * _beats_per_bar(ableton)

                result = ableton.send_command("set_clip_length", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "length": length_beats
                })
                return f"Set clip length to {length_bars} bars"
                
            elif action == "set_loop":
                loop = params.get("loop")
                if loop is None:
                    return "Error: loop parameter is required for set_loop action"
                result = ableton.send_command("set_clip_loop", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "loop": loop
                })
                return f"Set clip loop to {loop}"

            elif action == "get_program_change":
                result = ableton.send_command("get_clip_program_change", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                })
                return json.dumps(result, indent=2)

            elif action == "set_program_change":
                payload = _program_change_payload(params)
                if not any(key in payload for key in ["bank", "sub_bank", "program"]):
                    return "Error: at least one of bank, sub_bank, or program is required for set_program_change action"
                payload.update({
                    "track_index": track_index,
                    "clip_index": clip_index,
                })
                result = ableton.send_command("set_clip_program_change", payload)
                return json.dumps(result, indent=2)

            elif action == "send_program_change":
                payload = _program_change_payload(params)
                if "program" not in payload or payload.get("program") is None:
                    return "Error: program parameter is required for send_program_change action"
                length_bars = params.get("length", 1.0)
                payload.update({
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "length": float(length_bars) * _beats_per_bar(ableton),
                })
                result = ableton.send_command("send_clip_program_change", payload)
                return json.dumps(result, indent=2)
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: get_info, create, fire, stop, set_name, set_length, set_loop, get_program_change, set_program_change, send_program_change"
                
    except Exception as e:
        logger.error(f"Error in clip_management: {str(e)}")
        return f"Error: {str(e)}"
