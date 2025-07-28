# Consolidated track routing functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def track_routing(ctx: Context, action: str, track_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Manage track routing, monitoring, sends, and sidechain.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track
    - params: Optional parameters for the action
    
    Actions:
    - get_routing_info: Get comprehensive routing information for a track
    - set_monitoring: Set monitoring state (params: {"monitoring_state": str})
    - get_monitoring: Get current monitoring state
    - set_input_routing: Set input routing (params: {"input_type": str, "input_channel": int})
    - get_input_routing: Get current input routing configuration
    - set_send_level: Set send level (params: {"send_index": int, "value": float})
    - set_sidechain: Set sidechain routing (params: {"device_index": int, "sidechain_track_index": int})
    - get_sidechain: Get sidechain routing (params: {"device_index": int})
    """
    try:
        ableton = get_ableton_connection()
        params = params or {}
        
        if action == "get_routing_info":
            result = ableton.send_command("get_track_routing_info", {"track_index": track_index})
            return json.dumps(result, indent=2)
            
        elif action == "set_monitoring":
            monitoring_state = params.get("monitoring_state")
            if monitoring_state is None:
                return "Error: monitoring_state parameter is required for set_monitoring action"
            result = ableton.send_command("set_track_monitoring", {
                "track_index": track_index,
                "monitoring_state": monitoring_state
            })
            return f"Set monitoring state of track {result.get('track_name', 'unknown')} to {result.get('monitoring_state', monitoring_state)}"
            
        elif action == "get_monitoring":
            result = ableton.send_command("get_track_monitoring", {"track_index": track_index})
            return json.dumps(result, indent=2)
            
        elif action == "set_input_routing":
            input_type = params.get("input_type")
            if input_type is None:
                return "Error: input_type parameter is required for set_input_routing action"
            route_params = {"track_index": track_index, "input_type": input_type}
            input_channel = params.get("input_channel")
            if input_channel is not None:
                route_params["input_channel"] = input_channel
            result = ableton.send_command("set_track_input_routing", route_params)
            return f"Set input routing of track {result.get('track_name', 'unknown')} to {result.get('input_type', input_type)} - {result.get('input_channel', 'default')}"
            
        elif action == "get_input_routing":
            result = ableton.send_command("get_track_input_routing", {"track_index": track_index})
            return json.dumps(result, indent=2)
            
        elif action == "set_send_level":
            send_index = params.get("send_index")
            value = params.get("value")
            if send_index is None or value is None:
                return "Error: send_index and value parameters are required for set_send_level action"
            result = ableton.send_command("set_send_level", {
                "track_index": track_index,
                "send_index": send_index,
                "value": value
            })
            return f"Set send level from track {result.get('track_name', 'unknown')} to {result.get('return_track_name', 'unknown')} to {result.get('value', value)}"
            
        elif action == "set_sidechain":
            device_index = params.get("device_index")
            sidechain_track_index = params.get("sidechain_track_index")
            if device_index is None or sidechain_track_index is None:
                return "Error: device_index and sidechain_track_index parameters are required for set_sidechain action"
            result = ableton.send_command("set_sidechain_routing", {
                "track_index": track_index,
                "device_index": device_index,
                "sidechain_track_index": sidechain_track_index
            })
            return f"Set sidechain routing for {result.get('device_name', 'device')} on track {result.get('track_name', 'unknown')} to use {result.get('sidechain_track_name', 'unknown')} as sidechain input"
            
        elif action == "get_sidechain":
            device_index = params.get("device_index")
            if device_index is None:
                return "Error: device_index parameter is required for get_sidechain action"
            result = ableton.send_command("get_sidechain_routing", {
                "track_index": track_index,
                "device_index": device_index
            })
            return json.dumps(result, indent=2)
            
        else:
            return f"Error: Unknown action '{action}'. Available actions: get_routing_info, set_monitoring, get_monitoring, set_input_routing, get_input_routing, set_send_level, set_sidechain, get_sidechain"
            
    except Exception as e:
        logger.error(f"Error in track_routing: {str(e)}")
        return f"Error in track_routing: {str(e)}"