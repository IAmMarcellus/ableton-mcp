# Consolidated clip management functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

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
                length = params.get("length", 4.0)  # Default to 4 bars
                result = ableton.send_command("create_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "length": length
                })
                return f"Created clip at track {track_index}, slot {clip_index} with length {length}"
                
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
                length = params.get("length")
                if length is None:
                    return "Error: length parameter is required for set_length action"
                result = ableton.send_command("set_clip_length", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "length": length
                })
                return f"Set clip length to {length}"
                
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
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: get_info, create, fire, stop, set_name, set_length, set_loop"
                
    except Exception as e:
        logger.error(f"Error in clip_management: {str(e)}")
        return f"Error: {str(e)}"

@mcp.tool()
def clip_notes(ctx: Context, action: str, track_index: int, clip_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Manage notes in MIDI clips.
    
    Parameters:
    - action: The action to perform ("get_notes", "add_notes", "clear_notes")
    - track_index: The index of the track (0-based)
    - clip_index: The index of the clip slot (0-based)
    - params: Parameters for the action
    
    For add_notes action, params should contain:
    - notes: List of notes, each with {pitch, start, length, velocity}
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get_notes":
                result = ableton.send_command("get_notes", {
                    "track_index": track_index,
                    "clip_index": clip_index
                })
                return json.dumps(result, indent=2)
                
            elif action == "add_notes":
                notes = params.get("notes", [])
                if not notes:
                    return "Error: notes parameter is required for add_notes action"
                    
                result = ableton.send_command("add_notes_to_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "notes": notes
                })
                return f"Added {len(notes)} notes to clip at track {track_index}, slot {clip_index}"
                
            elif action == "clear_notes":
                # Clear all notes by removing from time 0 to a very large time span
                result = ableton.send_command("remove_notes_extended", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "from_time": 0.0,
                    "time_span": 1e9,  # Very large time span to cover entire clip
                    "from_pitch": 0,
                    "pitch_span": 128  # All MIDI pitches
                })
                return f"Cleared all notes from clip at track {track_index}, slot {clip_index}"
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: get_notes, add_notes, clear_notes"
                
    except Exception as e:
        logger.error(f"Error in clip_notes: {str(e)}")
        return f"Error: {str(e)}"