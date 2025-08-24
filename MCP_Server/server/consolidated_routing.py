# Consolidated routing functionality for AbletonMCP
import logging
from typing import Dict, Any, Optional, Literal
from fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def routing_management(
    ctx: Context,
    action: Literal[
        "get_sends",
        "set_send",
        "get_routing_info",
        "get_input_routing",
        "set_input_routing",
        "set_sidechain",
        "get_sidechain",
    ],
    track_index: int,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Manage routing for tracks, sends, and returns.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track
    - params: Optional parameters for the action
    
    Actions:
    - get_sends: Get send information for a track (uses get_track_info)
    - set_send: Set send level (requires params: {"send_index": int, "level": float})
    - get_routing_info: Get detailed routing information for a track
    - get_input_routing: Get input routing for a track
    - set_input_routing: Set input routing (requires params: {"input_type": str, "input_channel": int (optional)})
    - set_sidechain: Set sidechain routing (requires params: {"device_index": int, "sidechain_track_index": int})
    - get_sidechain: Get sidechain routing (requires params: {"device_index": int})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get_sends":
                # Use get_track_info which includes send information
                result = ableton.send_command("get_track_info", {"track_index": track_index})
                # Extract send information from track info
                sends_info = {
                    "track_index": track_index,
                    "track_name": result.get("name", ""),
                    "sends": result.get("sends", []),
                    "num_sends": len(result.get("sends", []))
                }
                return {"status": "ok", "data": sends_info}
                
            elif action == "set_send":
                send_index = params.get("send_index")
                level = params.get("level")
                if send_index is None or level is None:
                    return {"status": "error", "message": "send_index and level parameters are required for set_send action"}
                if not 0.0 <= level <= 1.0:
                    return {"status": "error", "message": "level must be between 0.0 and 1.0"}
                result = ableton.send_command("set_send_level", {
                    "track_index": track_index,
                    "send_index": send_index,
                    "value": level
                })
                return {"status": "ok", "message": "Send level set", "data": {"track_index": track_index, "send_index": send_index, "level": level, "result": result}}
                
            elif action == "get_routing_info":
                result = ableton.send_command("get_track_routing_info", {"track_index": track_index})
                return {"status": "ok", "data": result}
                
            elif action == "get_input_routing":
                result = ableton.send_command("get_track_input_routing", {"track_index": track_index})
                return {"status": "ok", "data": result}
                
            elif action == "set_input_routing":
                input_type = params.get("input_type")
                input_channel = params.get("input_channel")
                if input_type is None:
                    return {"status": "error", "message": "input_type parameter is required for set_input_routing action"}
                result = ableton.send_command("set_track_input_routing", {
                    "track_index": track_index,
                    "input_type": input_type,
                    "input_channel": input_channel
                })
                return {"status": "ok", "message": "Input routing set", "data": {"track_index": track_index, "input_type": input_type, "input_channel": input_channel, "result": result}}
                
            elif action == "set_sidechain":
                device_index = params.get("device_index")
                sidechain_track_index = params.get("sidechain_track_index")
                if device_index is None or sidechain_track_index is None:
                    return {"status": "error", "message": "device_index and sidechain_track_index parameters are required for set_sidechain action"}
                result = ableton.send_command("set_sidechain_routing", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "sidechain_track_index": sidechain_track_index
                })
                return {"status": "ok", "message": "Sidechain routing set", "data": {"track_index": track_index, "device_index": device_index, "sidechain_track_index": sidechain_track_index, "result": result}}
                
            elif action == "get_sidechain":
                device_index = params.get("device_index")
                if device_index is None:
                    return {"status": "error", "message": "device_index parameter is required for get_sidechain action"}
                result = ableton.send_command("get_sidechain_routing", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                return {"status": "ok", "data": result}
                
            else:
                return {"status": "error", "message": "Unknown action", "action": action}
                
    except Exception as e:
        logger.error(f"Error in routing_management: {str(e)}")
        return {"status": "error", "message": str(e)}