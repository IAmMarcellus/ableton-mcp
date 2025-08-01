# Consolidated clip operations functionality for AbletonMCP

import logging
from typing import Dict, Any, Optional, List, Union
from mcp.server.fastmcp import Context

from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def clip_operations(ctx: Context, action: str, track_index: int, clip_index: Optional[int] = None, params: Optional[Dict[str, Any]] = None) -> Union[str, Dict[str, Any]]:
    """
    Handle all clip-related operations.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track
    - clip_index: Optional clip index for clip-specific actions
    - params: Optional parameters for the action
    
    Actions:
    - create: Create a new clip (requires clip_index, params: {"length": float})
    - fire: Start playing a clip (requires clip_index)
    - stop: Stop playing a clip (requires clip_index)
    - set_name: Set clip name (requires clip_index, params: {"name": str})
    - add_notes: Add MIDI notes to clip (requires clip_index, params: {"notes": List[(pitch, start_time, duration, velocity)]})
    - get_notes: Get MIDI notes from clip (requires clip_index)
    - load_audio_sample: Load audio sample into clip (requires clip_index, params: {"sample_path": str})
    - load_simpler_with_sample: Load Simpler/Sampler with sample (params: {"sample_path": str, "device_type": str})
    """
    try:
        ableton = get_ableton_connection()
        params = params or {}
        
        if action == "create":
            if clip_index is None:
                return "Error: clip_index is required for create action"
            length = params.get("length", 4.0)
            result = ableton.send_command("create_clip", {
                "track_index": track_index,
                "clip_index": clip_index,
                "length": length
            })
            return f"Created new clip at track {track_index}, slot {clip_index} with length {length} beats"
            
        elif action == "fire":
            if clip_index is None:
                return "Error: clip_index is required for fire action"
            result = ableton.send_command("fire_clip", {
                "track_index": track_index,
                "clip_index": clip_index
            })
            return f"Started playing clip at track {track_index}, slot {clip_index}"
            
        elif action == "stop":
            if clip_index is None:
                return {"error": "Clip index is required for stop action"}
            result = ableton.send_command("stop_clip", {"track_index": track_index, "clip_index": clip_index})
            return result

        elif action == "get_notes":
            if clip_index is None:
                return {"error": "Clip index is required for get_notes action"}
            result = ableton.send_command("get_notes", {"track_index": track_index, "clip_index": clip_index})
            return result
            
        elif action == "set_name":
            if clip_index is None:
                return "Error: clip_index is required for set_name action"
            name = params.get("name")
            if name is None:
                return {"error": "Name is required for set_name action"}
            result = ableton.send_command("set_clip_name", {
                "track_index": track_index,
                "clip_index": clip_index,
                "name": name
            })
            return f"Renamed clip at track {track_index}, slot {clip_index} to '{name}'"
            
        elif action == "add_notes":
            if clip_index is None:
                return "Error: clip_index is required for add_notes action"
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
            if clip_index is None:
                return "Error: clip_index is required for get_notes action"
            result = ableton.send_command("get_notes_from_clip", {
                "track_index": track_index,
                "clip_index": clip_index
            })
            return result.get("notes", [])
            
        elif action == "load_audio_sample":
            if clip_index is None:
                return {"error": "Clip index is required for load_audio_sample action"}
            sample_path = params.get("sample_path")
            if sample_path is None:
                return "Error: sample_path parameter is required for load_audio_sample action"
            result = ableton.send_command("load_audio_sample", {
                "track_index": track_index,
                "clip_index": clip_index,
                "sample_path": sample_path
            })
            return f"Loaded audio sample '{sample_path}' into clip slot {clip_index} on track {track_index}: {result.get('name', 'unknown')}"
            
        elif action == "load_simpler_with_sample":
            sample_path = params.get("sample_path")
            device_type = params.get("device_type", "Simpler")
            if sample_path is None:
                return "Error: sample_path parameter is required for load_simpler_with_sample action"
            result = ableton.send_command("load_simpler_with_sample", {
                "track_index": track_index,
                "sample_path": sample_path,
                "device_type": device_type
            })
            return f"Loaded {device_type} with sample '{sample_path}' on track {result.get('track_name', 'unknown')}: {result.get('device_name', 'unknown')}"
            
        else:
            return {"error": f"Unknown action '{action}'. Available actions: create, fire, stop, set_name, add_notes, get_notes, load_audio_sample, load_simpler_with_sample"}
            
    except Exception as e:
        logger.error(f"Error in clip_operations: {str(e)}")
        return f"Error in clip_operations: {str(e)}"