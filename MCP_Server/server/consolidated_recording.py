# Consolidated recording functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def recording_control(ctx: Context, action: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Control recording operations in Ableton Live.
    
    Parameters:
    - action: The action to perform
    - params: Optional parameters for the action
    
    Actions:
    - start: Start recording
    - stop: Stop recording
    - get_status: Get current recording status
    - get_recording_length: Get length of current recording
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "start":
                result = ableton.send_command("start_recording", {})
                return "Started recording"
                
            elif action == "stop":
                result = ableton.send_command("stop_recording", {})
                return "Stopped recording"
                
            elif action == "get_status":
                result = ableton.send_command("get_recording_status", {})
                return json.dumps(result, indent=2)
                
            elif action == "get_recording_length":
                result = ableton.send_command("get_recording_length", {})
                return json.dumps(result, indent=2)
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: start, stop, get_status, get_recording_length"
                
    except Exception as e:
        logger.error(f"Error in recording_control: {str(e)}")
        return f"Error: {str(e)}"