# Consolidated notes functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional, List
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def notes_management(ctx: Context, action: str, track_index: int, clip_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Manage MIDI notes in clips.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track (0-based)
    - clip_index: The index of the clip slot (0-based)
    - params: Optional parameters for the action
    
    Actions:
    - get_notes: Get all notes in a clip
    - add_notes: Add notes to a clip (requires params: {"notes": List[Dict]})
    - clear_notes: Clear all notes from a clip
    - replace_notes: Replace all notes in a clip (requires params: {"notes": List[Dict]})
    
    Note format for add_notes and replace_notes:
    Each note should be a dict with: {"pitch": int, "start": float, "length": float, "velocity": int}
    - pitch: MIDI note number (0-127)
    - start: Start time in beats
    - length: Note length in beats
    - velocity: Note velocity (0-127)
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get_notes":
                result = ableton.send_command("get_clip_notes", {
                    "track_index": track_index,
                    "clip_index": clip_index
                })
                return json.dumps(result, indent=2)
                
            elif action == "add_notes":
                notes = params.get("notes", [])
                if not notes:
                    return "Error: notes parameter is required for add_notes action"
                
                # Validate note format
                for i, note in enumerate(notes):
                    if not all(key in note for key in ["pitch", "start", "length", "velocity"]):
                        return f"Error: Note {i} is missing required fields (pitch, start, length, velocity)"
                    if not (0 <= note["pitch"] <= 127):
                        return f"Error: Note {i} pitch must be between 0 and 127"
                    if not (0 <= note["velocity"] <= 127):
                        return f"Error: Note {i} velocity must be between 0 and 127"
                    if note["length"] <= 0:
                        return f"Error: Note {i} length must be positive"
                
                result = ableton.send_command("add_notes_to_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "notes": notes
                })
                return f"Added {len(notes)} notes to clip at track {track_index}, slot {clip_index}"
                
            elif action == "clear_notes":
                result = ableton.send_command("clear_clip_notes", {
                    "track_index": track_index,
                    "clip_index": clip_index
                })
                return f"Cleared all notes from clip at track {track_index}, slot {clip_index}"
                
            elif action == "replace_notes":
                notes = params.get("notes", [])
                
                # Validate note format
                for i, note in enumerate(notes):
                    if not all(key in note for key in ["pitch", "start", "length", "velocity"]):
                        return f"Error: Note {i} is missing required fields (pitch, start, length, velocity)"
                    if not (0 <= note["pitch"] <= 127):
                        return f"Error: Note {i} pitch must be between 0 and 127"
                    if not (0 <= note["velocity"] <= 127):
                        return f"Error: Note {i} velocity must be between 0 and 127"
                    if note["length"] <= 0:
                        return f"Error: Note {i} length must be positive"
                
                # First clear existing notes, then add new ones
                ableton.send_command("clear_clip_notes", {
                    "track_index": track_index,
                    "clip_index": clip_index
                })
                
                if notes:  # Only add notes if there are any
                    ableton.send_command("add_notes_to_clip", {
                        "track_index": track_index,
                        "clip_index": clip_index,
                        "notes": notes
                    })
                
                return f"Replaced notes in clip at track {track_index}, slot {clip_index} with {len(notes)} new notes"
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: get_notes, add_notes, clear_notes, replace_notes"
                
    except Exception as e:
        logger.error(f"Error in notes_management: {str(e)}")
        return f"Error: {str(e)}"
