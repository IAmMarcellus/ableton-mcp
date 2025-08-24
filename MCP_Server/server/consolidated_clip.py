# Consolidated clip management functionality for AbletonMCP
import logging
from typing import Dict, Any, Optional, Literal
from fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def clip_management(
    ctx: Context,
    action: Literal["get_info", "create", "fire", "stop", "set_name", "set_length", "set_loop"],
    track_index: int,
    clip_index: int,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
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

    Timing units:
    - All timing values provided to this tool are in BARS.
    - Align values to the musical grid. Example: a 1/16 note = 0.125 bars.
    - The server converts bars to beats internally using the current time signature.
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
                        "clip_slot": clip_slots[clip_index],
                    }
                    return {"status": "ok", "data": clip_info}
                else:
                    return {"status": "error", "message": f"Clip index {clip_index} is out of range for track {track_index}"}
                
            elif action == "create":
                # Treat incoming length as BARS; convert to BEATS for Live
                length_bars = params.get("length", 4.0)  # Default to 4 bars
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
                length_beats = float(length_bars) * beats_per_bar

                result = ableton.send_command("create_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "length": length_beats
                })
                return {"status": "ok", "message": "Clip created", "data": {"track_index": track_index, "clip_index": clip_index, "length_bars": length_bars, "result": result}}
                
            elif action == "fire":
                result = ableton.send_command("fire_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index
                })
                return {"status": "ok", "message": "Clip fired", "data": {"track_index": track_index, "clip_index": clip_index, "result": result}}
                
            elif action == "stop":
                result = ableton.send_command("stop_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index
                })
                return {"status": "ok", "message": "Clip stopped", "data": {"track_index": track_index, "clip_index": clip_index, "result": result}}
                
            elif action == "set_name":
                name = params.get("name")
                if name is None:
                    return {"status": "error", "message": "name parameter is required for set_name action"}
                result = ableton.send_command("set_clip_name", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "name": name
                })
                return {"status": "ok", "message": "Clip name set", "data": {"name": name, "result": result}}
                
            elif action == "set_length":
                length_bars = params.get("length")
                if length_bars is None:
                    return {"status": "error", "message": "length parameter is required for set_length action"}
                # Convert bars -> beats using session time signature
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
                length_beats = float(length_bars) * beats_per_bar

                result = ableton.send_command("set_clip_length", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "length": length_beats
                })
                return {"status": "ok", "message": "Clip length set", "data": {"length_bars": length_bars, "result": result}}
                
            elif action == "set_loop":
                loop = params.get("loop")
                if loop is None:
                    return {"status": "error", "message": "loop parameter is required for set_loop action"}
                result = ableton.send_command("set_clip_loop", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "loop": loop
                })
                return {"status": "ok", "message": "Clip loop set", "data": {"loop": loop, "result": result}}
                
            else:
                return {"status": "error", "message": "Unknown action", "action": str(action)}
                
    except Exception as e:
        logger.error(f"Error in clip_management: {str(e)}")
        return {"status": "error", "message": str(e)}
