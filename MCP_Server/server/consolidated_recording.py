# Consolidated recording functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from fastmcp import Context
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
    - start: Start recording (prepares recording and ensures playback is running)
    - stop: Stop recording (acknowledges stop; some actions require manual interaction)
    - get_status: Get basic session/recording-related status (proxied via get_session_info)
    - get_recording_length: Not supported by current Remote Script (returns informative message)
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "start":
                ableton.send_command("start_recording", {})
                return "Started recording"
                
            elif action == "stop":
                ableton.send_command("stop_recording", {})
                return "Stopped recording"
                
            elif action == "get_status":
                # Remote Script doesn't implement a dedicated get_recording_status.
                # Use session info as a proxy for state (e.g., playing) and report limitations.
                session = ableton.send_command("get_session_info", {})
                status = {
                    "playing": session.get("is_playing", False),
                    "tempo": session.get("tempo"),
                    "time_signature": f"{session.get('signature_numerator')}/{session.get('signature_denominator')}",
                    "note": "Dedicated recording status is not exposed by the current Remote Script; reporting session playback state instead."
                }
                return json.dumps(status, indent=2)
                
            elif action == "get_recording_length":
                # Not implemented in Remote Script; return explanatory payload
                info = {
                    "supported": False,
                    "message": "Recording length retrieval is not supported by the current Remote Script.",
                    "hint": "Consider tracking length externally or via arrangement markers."
                }
                return json.dumps(info, indent=2)
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: start, stop, get_status, get_recording_length"
                
    except Exception as e:
        logger.error(f"Error in recording_control: {str(e)}")
        return f"Error: {str(e)}"