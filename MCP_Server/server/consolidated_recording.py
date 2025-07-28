# Consolidated recording control functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def recording_control(ctx: Context, action: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Control recording operations.
    
    Parameters:
    - action: The action to perform
    - params: Optional parameters for the action
    
    Actions:
    - arm_track: Arm or disarm a track for recording (params: {"track_index": int, "arm_state": bool})
    - start_recording: Start recording in the Ableton session
    - stop_recording: Stop recording in the Ableton session
    """
    try:
        ableton = get_ableton_connection()
        params = params or {}
        
        if action == "arm_track":
            track_index = params.get("track_index")
            arm_state = params.get("arm_state", True)
            if track_index is None:
                return "Error: track_index parameter is required for arm_track action"
            result = ableton.send_command("arm_track", {
                "track_index": track_index,
                "arm_state": arm_state
            })
            arm_status = "armed" if result.get('armed', False) else "disarmed"
            return f"Track {result.get('track_name', 'unknown')} is now {arm_status} for recording"
            
        elif action == "start_recording":
            result = ableton.send_command("start_recording", {})
            status = "Recording started" if result.get('recording', False) else "Failed to start recording"
            return f"{status} (playing: {result.get('playing', False)})"
            
        elif action == "stop_recording":
            result = ableton.send_command("stop_recording", {})
            status = "Recording stopped" if not result.get('recording', True) else "Failed to stop recording"
            return f"{status} (playing: {result.get('playing', False)})"
            
        else:
            return f"Error: Unknown action '{action}'. Available actions: arm_track, start_recording, stop_recording"
            
    except Exception as e:
        logger.error(f"Error in recording_control: {str(e)}")
        return f"Error in recording_control: {str(e)}"