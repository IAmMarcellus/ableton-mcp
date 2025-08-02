# Consolidated track management functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def track_management(ctx: Context, action: str, track_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Manage tracks in Ableton Live.
    
    Parameters:
    - action: The action to perform on the track
    - track_index: The index of the track (0-based)
    - params: Optional parameters for the action
    
    Actions:
    - get_info: Get information about a specific track
    - set_name: Set the track name (requires params: {"name": str})
    - set_volume: Set the track volume (requires params: {"volume": float, 0.0-1.0})
    - set_pan: Set the track pan (requires params: {"pan": float, -1.0 to 1.0})
    - arm: Arm the track for recording
    - disarm: Disarm the track
    - mute: Mute the track
    - unmute: Unmute the track
    - solo: Solo the track
    - unsolo: Unsolo the track
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get_info":
                result = ableton.send_command("get_track_info", {"track_index": track_index})
                return json.dumps(result, indent=2)
                
            elif action == "set_name":
                name = params.get("name")
                if name is None:
                    return "Error: name parameter is required for set_name action"
                result = ableton.send_command("set_track_name", {"track_index": track_index, "name": name})
                return f"Set track {track_index} name to '{name}'"
                
            elif action == "set_volume":
                volume = params.get("volume")
                if volume is None:
                    return "Error: volume parameter is required for set_volume action"
                if not 0.0 <= volume <= 1.0:
                    return "Error: volume must be between 0.0 and 1.0"
                result = ableton.send_command("set_track_volume", {"track_index": track_index, "volume": volume})
                return f"Set track {track_index} volume to {volume}"
                
            elif action == "set_pan":
                pan = params.get("pan")
                if pan is None:
                    return "Error: pan parameter is required for set_pan action"
                if not -1.0 <= pan <= 1.0:
                    return "Error: pan must be between -1.0 and 1.0"
                result = ableton.send_command("set_track_pan", {"track_index": track_index, "pan": pan})
                return f"Set track {track_index} pan to {pan}"
                
            elif action == "arm":
                result = ableton.send_command("arm_track", {"track_index": track_index})
                return f"Armed track {track_index} for recording"
                
            elif action == "disarm":
                result = ableton.send_command("disarm_track", {"track_index": track_index})
                return f"Disarmed track {track_index}"
                
            elif action == "mute":
                result = ableton.send_command("mute_track", {"track_index": track_index})
                return f"Muted track {track_index}"
                
            elif action == "unmute":
                result = ableton.send_command("unmute_track", {"track_index": track_index})
                return f"Unmuted track {track_index}"
                
            elif action == "solo":
                result = ableton.send_command("solo_track", {"track_index": track_index})
                return f"Soloed track {track_index}"
                
            elif action == "unsolo":
                result = ableton.send_command("unsolo_track", {"track_index": track_index})
                return f"Unsoloed track {track_index}"
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: get_info, set_name, set_volume, set_pan, arm, disarm, mute, unmute, solo, unsolo"
                
    except Exception as e:
        logger.error(f"Error in track_management: {str(e)}")
        return f"Error: {str(e)}"

@mcp.tool()
def track_creation(ctx: Context, track_type: str, name: Optional[str] = None) -> str:
    """
    Create new tracks in Ableton Live.
    
    Parameters:
    - track_type: Type of track to create ("midi", "audio", "return")
    - name: Optional name for the new track
    """
    try:
        with get_ableton_connection() as ableton:
            if track_type == "midi":
                result = ableton.send_command("create_midi_track", {"name": name} if name else {})
                track_name = name or "MIDI Track"
                return f"Created new MIDI track: {track_name}"
                
            elif track_type == "audio":
                result = ableton.send_command("create_audio_track", {"name": name} if name else {})
                track_name = name or "Audio Track"
                return f"Created new audio track: {track_name}"
                
            elif track_type == "return":
                result = ableton.send_command("create_return_track", {"name": name} if name else {})
                track_name = name or "Return Track"
                return f"Created new return track: {track_name}"
                
            else:
                return f"Error: Unknown track type '{track_type}'. Available types: midi, audio, return"
                
    except Exception as e:
        logger.error(f"Error in track_creation: {str(e)}")
        return f"Error: {str(e)}"