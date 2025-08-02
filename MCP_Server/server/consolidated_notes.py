# Consolidated notes operations functionality for AbletonMCP

import logging
from typing import Dict, Any, Optional, List, Union
from mcp.server.fastmcp import Context

from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def notes_operations(ctx: Context, action: str, track_index: int, clip_index: int, params: Optional[Dict[str, Any]] = None) -> Union[str, Dict[str, Any], List]:
    """
    Handle MIDI notes operations for clips.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot
    - params: Optional parameters for the action
    
    Actions:
    - add_notes: Add MIDI notes to clip (params: {"notes": List[(pitch, start_time, duration, velocity)]})
    - get_notes: Get MIDI notes from clip
    - remove_notes: Remove MIDI notes from a clip within a specified range (params: {"from_time": float, "time_span": float, "from_pitch": int, "pitch_span": int})
    """
    try:
        ableton = get_ableton_connection()
        params = params or {}
        
        if action == "add_notes":
            notes = params.get("notes")
            if notes is None:
                return {"error": "Notes are required for add_notes action"}
            
            # Convert list format notes to dictionary format expected by the Remote Script
            formatted_notes = []
            for i, note in enumerate(notes):
                try:
                    if isinstance(note, (list, tuple)):
                        if len(note) < 3:
                            logger.warning(f"Skipping note at index {i}: insufficient values in tuple/list")
                            continue
                        
                        # Use 'time' instead of 'start_time' to match Remote Script expectations
                        note_dict = {
                            "pitch": int(note[0]),
                            "time": float(note[1]),  # Remote Script expects 'time', not 'start_time'
                            "duration": float(note[2]),
                            "velocity": int(note[3]) if len(note) > 3 else 100,
                            "mute": bool(note[4]) if len(note) > 4 else False
                        }
                        formatted_notes.append(note_dict)
                    elif isinstance(note, dict):
                        # If it's already a dict, ensure it has the correct keys
                        note_dict = {
                            "pitch": int(note.get("pitch", 60)),
                            "time": float(note.get("time", note.get("start_time", 0.0))),
                            "duration": float(note.get("duration", 0.25)),
                            "velocity": int(note.get("velocity", 100)),
                            "mute": bool(note.get("mute", False))
                        }
                        formatted_notes.append(note_dict)
                    else:
                        logger.warning(f"Skipping note at index {i}: invalid type {type(note)}")
                except Exception as e:
                    logger.error(f"Error processing note at index {i}: {str(e)}")
            
            if not formatted_notes:
                return {"error": "No valid notes to add after processing"}
            
            logger.info(f"Sending {len(formatted_notes)} formatted notes to Ableton")
            
            try:
                result = ableton.send_command("add_notes_to_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "notes": formatted_notes
                })
                return f"Added {len(formatted_notes)} notes to clip at track {track_index}, slot {clip_index}"
            except Exception as e:
                logger.error(f"Error sending notes to Ableton: {str(e)}")
                return {"error": f"Failed to add notes: {str(e)}"}

        elif action == "get_notes":
            result = ableton.send_command("get_notes", {
                "track_index": track_index,
                "clip_index": clip_index
            })
            return result.get("result", [])

        elif action == "remove_notes":
            from_time = params.get("from_time", 0.0)
            time_span = params.get("time_span", 1e9)  # A large number to cover all notes by default
            from_pitch = params.get("from_pitch", 0)
            pitch_span = params.get("pitch_span", 128)
            result = ableton.send_command("remove_notes_extended", {
                "track_index": track_index,
                "clip_index": clip_index,
                "from_time": from_time,
                "time_span": time_span,
                "from_pitch": from_pitch,
                "pitch_span": pitch_span
            })
            return f"Removed notes from clip at track {track_index}, slot {clip_index}"
            
        else:
            return {"error": f"Unknown action '{action}'. Available actions: add_notes, get_notes, remove_notes"}
            
    except Exception as e:
        logger.error(f"Error in notes_operations: {str(e)}")
        return f"Error in notes_operations: {str(e)}"
