# Consolidated session control functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def session_control(ctx: Context, action: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Control session-level operations.
    
    Parameters:
    - action: The action to perform ("get_info", "set_tempo", "start_playback", "stop_playback")
    - params: Optional parameters for the action
    
    Actions:
    - get_info: Get detailed information about the current Ableton session
    - set_tempo: Set the tempo (requires params: {"tempo": float})
    - start_playback: Start playing the Ableton session
    - stop_playback: Stop playing the Ableton session
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get_info":
                result = ableton.send_command("get_session_info", {})
                return json.dumps(result, indent=2)
                
            elif action == "set_tempo":
                tempo = params.get("tempo")
                if tempo is None:
                    return "Error: tempo parameter is required for set_tempo action"
                result = ableton.send_command("set_tempo", {"tempo": tempo})
                return f"Set tempo to {tempo} BPM"
                
            elif action == "start_playback":
                result = ableton.send_command("start_playback")
                return "Started playback"
                
            elif action == "stop_playback":
                result = ableton.send_command("stop_playback")
                return "Stopped playback"
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: get_info, set_tempo, start_playback, stop_playback"
                
    except Exception as e:
        logger.error(f"Error in session_control: {str(e)}")
        return f"Error: {str(e)}"