# Consolidated session control functionality for AbletonMCP
from typing import Dict, Any, Optional, Literal
from fastmcp import Context
from . import mcp, get_ableton_connection

@mcp.tool()
def session_control(
    ctx: Context,
    action: Literal["get_info", "set_tempo", "start_playback", "stop_playback"],
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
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
                ctx.info("Getting session info")
                result = ableton.send_command("get_session_info", {})
                return {"status": "ok", "data": result}
                
            elif action == "set_tempo":
                tempo = params.get("tempo")
                if tempo is None:
                    return {"status": "error", "message": "tempo parameter is required for set_tempo action"}
                ctx.info(f"Setting tempo to {tempo}")
                result = ableton.send_command("set_tempo", {"tempo": tempo})
                return {"status": "ok", "message": "Tempo set", "data": {"tempo": tempo, "result": result}}
                
            elif action == "start_playback":
                ctx.info("Starting playback")
                result = ableton.send_command("start_playback")
                return {"status": "ok", "message": "Playback started", "data": {"result": result}}
                
            elif action == "stop_playback":
                ctx.info("Stopping playback")
                result = ableton.send_command("stop_playback")
                return {"status": "ok", "message": "Playback stopped", "data": {"result": result}}
                
            else:
                return {"status": "error", "message": "Unknown action", "action": action}
                
    except Exception as e:
        ctx.error(f"Error in session_control: {str(e)}")
        return {"status": "error", "message": str(e)}