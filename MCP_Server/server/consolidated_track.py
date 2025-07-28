# Consolidated track management functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional, List, Union
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def track_management(ctx: Context, action: str, track_index: Optional[int] = None, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Manage tracks and their properties.
    
    Parameters:
    - action: The action to perform
    - track_index: Optional track index for track-specific actions
    - params: Optional parameters for the action
    
    Actions:
    - create_midi: Create a new MIDI track (params: {"index": int})
    - create_audio: Create a new audio track (params: {"index": int})
    - create_return: Create a new return track
    - get_info: Get track information (requires track_index)
    - set_name: Set track name (requires track_index, params: {"name": str})
    - set_volume: Set track volume (requires track_index, params: {"value": float})
    - group: Group tracks together (params: {"track_indices": List[int]})
    - ungroup: Ungroup a group track (requires track_index)
    - get_group_info: Get group information (requires track_index)
    """
    try:
        ableton = get_ableton_connection()
        params = params or {}
        
        if action == "create_midi":
            index = params.get("index", -1)
            result = ableton.send_command("create_midi_track", {"index": index})
            return f"Created new MIDI track: {result.get('name', 'unknown')}"
            
        elif action == "create_audio":
            index = params.get("index", -1)
            result = ableton.send_command("create_audio_track", {"index": index})
            return f"Created new audio track: {result.get('name', 'unknown')} (has_audio_input: {result.get('has_audio_input', False)}, has_midi_input: {result.get('has_midi_input', False)})"
            
        elif action == "create_return":
            result = ableton.send_command("create_return_track", {})
            return f"Created new return track: {result.get('name', 'unknown')}"
            
        elif action == "get_info":
            if track_index is None:
                return "Error: track_index is required for get_info action"
            result = ableton.send_command("get_track_info", {"track_index": track_index})
            return json.dumps(result, indent=2)
            
        elif action == "set_name":
            if track_index is None:
                return "Error: track_index is required for set_name action"
            name = params.get("name")
            if name is None:
                return "Error: name parameter is required for set_name action"
            result = ableton.send_command("set_track_name", {"track_index": track_index, "name": name})
            return f"Renamed track to: {result.get('name', name)}"
            
        elif action == "set_volume":
            if track_index is None:
                return "Error: track_index is required for set_volume action"
            value = params.get("value")
            if value is None:
                return "Error: value parameter is required for set_volume action"
            result = ableton.send_command("set_track_volume", {"track_index": track_index, "value": value})
            volume_db = result.get('volume_db', 'unknown')
            if volume_db == float('-inf'):
                volume_db_str = "-∞ dB"
            else:
                volume_db_str = f"{volume_db:.1f} dB"
            return f"Set volume of track {result.get('track_name', 'unknown')} to {volume_db_str}"
            
        elif action == "group":
            track_indices = params.get("track_indices")
            if track_indices is None:
                return "Error: track_indices parameter is required for group action"
            result = ableton.send_command("group_tracks", {"track_indices": track_indices})
            if result.get("success", False):
                return f"Successfully grouped {len(result.get('grouped_track_names', []))} tracks into '{result.get('group_track_name', 'Group')}'"
            else:
                return f"Failed to group tracks: {result.get('message', 'Unknown error')}"
                
        elif action == "ungroup":
            if track_index is None:
                return "Error: track_index is required for ungroup action"
            result = ableton.send_command("ungroup_tracks", {"group_track_index": track_index})
            if result.get("success", False):
                return f"Successfully ungrouped '{result.get('original_group_name', 'Group')}' into {len(result.get('ungrouped_track_names', []))} individual tracks"
            else:
                return f"Failed to ungroup tracks: {result.get('message', 'Unknown error')}"
                
        elif action == "get_group_info":
            if track_index is None:
                return "Error: track_index is required for get_group_info action"
            result = ableton.send_command("get_group_info", {"track_index": track_index})
            return json.dumps(result, indent=2)
            
        else:
            return f"Error: Unknown action '{action}'. Available actions: create_midi, create_audio, create_return, get_info, set_name, set_volume, group, ungroup, get_group_info"
            
    except Exception as e:
        logger.error(f"Error in track_management: {str(e)}")
        return f"Error in track_management: {str(e)}"