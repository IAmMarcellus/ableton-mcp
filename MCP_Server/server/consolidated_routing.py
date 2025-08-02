# Consolidated routing functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def routing_management(ctx: Context, action: str, track_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Manage routing for tracks, sends, and returns.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track
    - params: Optional parameters for the action
    
    Actions:
    - get_sends: Get send information for a track
    - set_send: Set send level (requires params: {"send_index": int, "level": float})
    - get_routing_info: Get detailed routing information for a track
    - set_input_routing: Set input routing (requires params: {"input_type": str, "input_sub_type": str})
    - set_output_routing: Set output routing (requires params: {"output_type": str, "output_sub_type": str})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get_sends":
                result = ableton.send_command("get_send_info", {"track_index": track_index})
                return json.dumps(result, indent=2)
                
            elif action == "set_send":
                send_index = params.get("send_index")
                level = params.get("level")
                if send_index is None or level is None:
                    return "Error: send_index and level parameters are required for set_send action"
                if not 0.0 <= level <= 1.0:
                    return "Error: level must be between 0.0 and 1.0"
                result = ableton.send_command("set_send_level", {
                    "track_index": track_index,
                    "send_index": send_index,
                    "level": level
                })
                return f"Set send {send_index} level to {level} for track {track_index}"
                
            elif action == "get_routing_info":
                result = ableton.send_command("get_routing_info", {"track_index": track_index})
                return json.dumps(result, indent=2)
                
            elif action == "set_input_routing":
                input_type = params.get("input_type")
                input_sub_type = params.get("input_sub_type")
                if input_type is None:
                    return "Error: input_type parameter is required for set_input_routing action"
                result = ableton.send_command("set_input_routing", {
                    "track_index": track_index,
                    "input_type": input_type,
                    "input_sub_type": input_sub_type
                })
                return f"Set input routing for track {track_index} to {input_type}"
                
            elif action == "set_output_routing":
                output_type = params.get("output_type")
                output_sub_type = params.get("output_sub_type")
                if output_type is None:
                    return "Error: output_type parameter is required for set_output_routing action"
                result = ableton.send_command("set_output_routing", {
                    "track_index": track_index,
                    "output_type": output_type,
                    "output_sub_type": output_sub_type
                })
                return f"Set output routing for track {track_index} to {output_type}"
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: get_sends, set_send, get_routing_info, set_input_routing, set_output_routing"
                
    except Exception as e:
        logger.error(f"Error in routing_management: {str(e)}")
        return f"Error: {str(e)}"