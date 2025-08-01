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
    """
    try:
        ableton = get_ableton_connection()
        params = params or {}
        
        if action == "add_notes":
            notes = params.get("notes")
            if notes is None:
                return {"error": "Notes are required for add_notes action"}
            result = ableton.send_command("add_notes_to_clip", {
                "track_index": track_index,
                "clip_index": clip_index,
                "notes": notes
            })
            return f"Added {len(notes)} notes to clip at track {track_index}, slot {clip_index}"

        elif action == "get_notes":
            result = ableton.send_command("get_notes_from_clip", {
                "track_index": track_index,
                "clip_index": clip_index
            })
            return result.get("notes", [])
            
        else:
            return {"error": f"Unknown action '{action}'. Available actions: add_notes, get_notes"}
            
    except Exception as e:
        logger.error(f"Error in notes_operations: {str(e)}")
        return f"Error in notes_operations: {str(e)}"
