# Consolidated track management functionality for AbletonMCP
from typing import Dict, Any, Optional, Literal
from fastmcp import Context
from . import mcp, get_ableton_connection

@mcp.tool()
def track_management(
    ctx: Context,
    action: Literal[
        "get_info",
        "set_name",
        "set_volume",
        "set_pan",
        "arm",
        "disarm",
        "mute",
        "unmute",
        "solo",
        "unsolo",
        "group",
        "ungroup",
        "get_group_info",
    ],
    track_index: Optional[int] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Manage tracks in Ableton Live.
    
    Parameters:
    - action: The action to perform on the track
    - track_index: The index of the track (0-based) - optional for some actions
    - params: Optional parameters for the action
    
    Actions:
    - get_info: Get information about a specific track (requires track_index)
    - set_name: Set the track name (requires track_index, params: {"name": str})
    - set_volume: Set the track volume (requires track_index, params: {"volume": float, 0.0-1.0} or {"value": float, 0.0-1.0} for backward compatibility)
    - set_pan: Set the track pan (requires track_index, params: {"pan": float, -1.0 to 1.0})
    - arm: Arm the track for recording (requires track_index)
    - disarm: Disarm the track (requires track_index)
    - mute: Mute the track (requires track_index)
    - unmute: Unmute the track (requires track_index)
    - solo: Solo the track (requires track_index)
    - unsolo: Unsolo the track (requires track_index)
    - group: Group multiple tracks together (params: {"track_indices": list of int})
    - ungroup: Ungroup a group track (requires track_index of group track)
    - get_group_info: Get group information for a track (requires track_index)
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            # Actions that don't require track_index or handle it differently
            if action == "group":
                track_indices = params.get("track_indices")
                if not track_indices:
                    return {"status": "error", "message": "track_indices parameter is required for group action"}
                if not isinstance(track_indices, list) or len(track_indices) < 2:
                    return {"status": "error", "message": "track_indices must be a list of at least 2 track indices"}
                ctx.info(f"Grouping tracks: {track_indices}")
                result = ableton.send_command("group_tracks", {"track_indices": track_indices})
                return {"status": "ok", "message": "Tracks grouped", "data": {"track_indices": track_indices, "result": result}}
            
            # All other actions require track_index
            if track_index is None:
                return {"status": "error", "message": f"track_index parameter is required for '{action}' action"}
            
            if action == "get_info":
                ctx.info(f"Getting track info for index {track_index}")
                result = ableton.send_command("get_track_info", {"track_index": track_index})
                return {"status": "ok", "data": result}
                
            elif action == "set_name":
                name = params.get("name")
                if name is None:
                    return {"status": "error", "message": "name parameter is required for set_name action"}
                ctx.info(f"Setting track {track_index} name to '{name}'")
                result = ableton.send_command("set_track_name", {"track_index": track_index, "name": name})
                return {"status": "ok", "message": "Track name set", "data": {"track_index": track_index, "name": name, "result": result}}
                
            elif action == "set_volume":
                # Support both 'volume' (new) and 'value' (legacy) parameters for backward compatibility
                volume = params.get("volume")
                if volume is None:
                    volume = params.get("value")  # Backward compatibility
                if volume is None:
                    return {"status": "error", "message": "volume parameter (or value for backward compatibility) is required for set_volume action"}
                if not 0.0 <= volume <= 1.0:
                    return {"status": "error", "message": "volume must be between 0.0 and 1.0"}
                ctx.info(f"Setting track {track_index} volume to {volume}")
                result = ableton.send_command("set_track_volume", {"track_index": track_index, "value": volume})
                return {"status": "ok", "message": "Track volume set", "data": {"track_index": track_index, "volume": volume, "result": result}}
                
            elif action == "set_pan":
                pan = params.get("pan")
                if pan is None:
                    return {"status": "error", "message": "pan parameter is required for set_pan action"}
                if not -1.0 <= pan <= 1.0:
                    return {"status": "error", "message": "pan must be between -1.0 and 1.0"}
                ctx.info(f"Setting track {track_index} pan to {pan}")
                result = ableton.send_command("set_track_pan", {"track_index": track_index, "pan": pan})
                return {"status": "ok", "message": "Track pan set", "data": {"track_index": track_index, "pan": pan, "result": result}}
                
            elif action == "arm":
                ctx.info(f"Arming track {track_index}")
                result = ableton.send_command("arm_track", {"track_index": track_index})
                return {"status": "ok", "message": "Track armed", "data": {"track_index": track_index, "result": result}}
                
            elif action == "disarm":
                ctx.info(f"Disarming track {track_index}")
                result = ableton.send_command("disarm_track", {"track_index": track_index})
                return {"status": "ok", "message": "Track disarmed", "data": {"track_index": track_index, "result": result}}
                
            elif action == "mute":
                ctx.info(f"Muting track {track_index}")
                result = ableton.send_command("mute_track", {"track_index": track_index})
                return {"status": "ok", "message": "Track muted", "data": {"track_index": track_index, "result": result}}
                
            elif action == "unmute":
                ctx.info(f"Unmuting track {track_index}")
                result = ableton.send_command("unmute_track", {"track_index": track_index})
                return {"status": "ok", "message": "Track unmuted", "data": {"track_index": track_index, "result": result}}
                
            elif action == "solo":
                ctx.info(f"Soloing track {track_index}")
                result = ableton.send_command("solo_track", {"track_index": track_index})
                return {"status": "ok", "message": "Track soloed", "data": {"track_index": track_index, "result": result}}
                
            elif action == "unsolo":
                ctx.info(f"Unsoloing track {track_index}")
                result = ableton.send_command("unsolo_track", {"track_index": track_index})
                return {"status": "ok", "message": "Track unsoloed", "data": {"track_index": track_index, "result": result}}
                
            elif action == "ungroup":
                ctx.info(f"Ungrouping group track {track_index}")
                result = ableton.send_command("ungroup_tracks", {"group_track_index": track_index})
                return {"status": "ok", "message": "Tracks ungrouped", "data": {"group_track_index": track_index, "result": result}}
                
            elif action == "get_group_info":
                ctx.info(f"Getting group info for track {track_index}")
                result = ableton.send_command("get_group_info", {"track_index": track_index})
                return {"status": "ok", "data": result}
                
            else:
                return {"status": "error", "message": "Unknown action", "action": str(action)}
                
    except Exception as e:
        ctx.error(f"Error in track_management: {str(e)}")
        return {"status": "error", "message": str(e)}

@mcp.tool()
def track_creation(
    ctx: Context,
    track_type: Literal["midi", "audio", "return"],
    name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Create new tracks in Ableton Live.
    
    Parameters:
    - track_type: Type of track to create ("midi", "audio", "return")
    - name: Optional name for the new track
    """
    try:
        with get_ableton_connection() as ableton:
            if track_type == "midi":
                ctx.info(f"Creating MIDI track name={name}")
                result = ableton.send_command("create_midi_track", {"name": name} if name else {})
                if result and "index" in result and "name" in result:
                    actual_track_name = result["name"]
                    track_idx = result["index"]
                    return {"status": "ok", "message": "MIDI track created", "data": {"name": actual_track_name, "index": track_idx}}
                else:
                    error_msg = result.get("error", "Unknown error") if result else "No response from Ableton"
                    return {"status": "error", "message": f"Error creating MIDI track: {error_msg}", "data": {"result": result}}
                
            elif track_type == "audio":
                ctx.info(f"Creating Audio track name={name}")
                result = ableton.send_command("create_audio_track", {"name": name} if name else {})
                if result and "index" in result and "name" in result:
                    actual_track_name = result["name"]
                    track_idx = result["index"]
                    return {"status": "ok", "message": "Audio track created", "data": {"name": actual_track_name, "index": track_idx}}
                else:
                    error_msg = result.get("error", "Unknown error") if result else "No response from Ableton"
                    return {"status": "error", "message": f"Error creating audio track: {error_msg}", "data": {"result": result}}
                
            elif track_type == "return":
                ctx.info(f"Creating Return track name={name}")
                result = ableton.send_command("create_return_track", {"name": name} if name else {})
                if result and "index" in result and "name" in result:
                    actual_track_name = result["name"]
                    track_idx = result["index"]
                    return {"status": "ok", "message": "Return track created", "data": {"name": actual_track_name, "index": track_idx}}
                else:
                    error_msg = result.get("error", "Unknown error") if result else "No response from Ableton"
                    return {"status": "error", "message": f"Error creating return track: {error_msg}", "data": {"result": result}}
                
            else:
                return {"status": "error", "message": "Unknown track type", "track_type": track_type}
                
    except Exception as e:
        ctx.error(f"Error in track_creation: {str(e)}")
        return {"status": "error", "message": str(e)}