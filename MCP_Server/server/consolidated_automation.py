# Consolidated automation functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def clip_automation(ctx: Context, action: str, track_index: int, clip_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Control clip automation envelopes.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot
    - params: Optional parameters for the action
    
    Actions:
    - get_envelope: Get automation envelope data (params: {"device_name": str, "parameter_name": str})
    - set_envelope: Set automation envelope points (params: {"device_name": str, "parameter_name": str, "envelope_points": str})
    - clear_envelope: Clear automation envelope (params: {"device_name": str, "parameter_name": str})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get_envelope":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                
                if device_name is None or parameter_name is None:
                    return "Error: device_name and parameter_name are required for get_envelope action"
                
                result = ableton.send_command("get_clip_envelope", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name
                })
                return json.dumps(result, indent=2)
                
            elif action == "set_envelope":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                envelope_points = params.get("envelope_points")
                
                if device_name is None or parameter_name is None or envelope_points is None:
                    return "Error: device_name, parameter_name, and envelope_points are required for set_envelope action"
                    
                points = json.loads(envelope_points) if isinstance(envelope_points, str) else envelope_points
                result = ableton.send_command("set_clip_envelope", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "envelope_points": points
                })
                return json.dumps(result, indent=2)
                
            elif action == "clear_envelope":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                
                if device_name is None or parameter_name is None:
                    return "Error: device_name and parameter_name are required for clear_envelope action"
                    
                result = ableton.send_command("clear_clip_envelope", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name
                })
                return json.dumps(result, indent=2)
            
            else:
                return f"Error: Unknown action '{action}'. Available actions: get_envelope, set_envelope, clear_envelope"
            
    except Exception as e:
        logger.error(f"Error in clip_automation: {str(e)}")
        return f"Error in clip_automation: {str(e)}"

@mcp.tool()
def arrangement_automation(ctx: Context, action: str, track_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Control arrangement view automation.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track
    - params: Optional parameters for the action
    
    Actions:
    - get: Get arrangement automation data (params: {"device_name": str, "parameter_name": str})
    - set: Set arrangement automation points (params: {"device_name": str, "parameter_name": str, "envelope_points": str})
    - clear: Clear arrangement automation (params: {"device_name": str, "parameter_name": str})
    - draw_curve: Draw a smooth automation curve (params: {"device_name": str, "parameter_name": str, "start_time": float, "end_time": float, "start_value": float, "end_value": float, "curve_type": str, "num_points": int})
    - add_points: Add individual automation points (params: {"device_name": str, "parameter_name": str, "points": str})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                
                if device_name is None or parameter_name is None:
                    return "Error: device_name and parameter_name are required for get action"
                    
                result = ableton.send_command("get_arrangement_automation", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name
                })
                return json.dumps(result, indent=2)
                
            elif action == "set":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                envelope_points = params.get("envelope_points")
                
                if device_name is None or parameter_name is None or envelope_points is None:
                    return "Error: device_name, parameter_name, and envelope_points are required for set action"
                    
                points = json.loads(envelope_points) if isinstance(envelope_points, str) else envelope_points
                result = ableton.send_command("set_arrangement_automation", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "envelope_points": points
                })
                return json.dumps(result, indent=2)
                
            elif action == "clear":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                
                if device_name is None or parameter_name is None:
                    return "Error: device_name and parameter_name are required for clear action"
                    
                result = ableton.send_command("clear_arrangement_automation", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name
                })
                return json.dumps(result, indent=2)
                
            elif action == "draw_curve":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                start_time = params.get("start_time")
                end_time = params.get("end_time")
                start_value = params.get("start_value")
                end_value = params.get("end_value")
                curve_type = params.get("curve_type", "linear")
                num_points = params.get("num_points", 10)
                
                required_params = ["device_name", "parameter_name", "start_time", "end_time", "start_value", "end_value"]
                missing_params = [p for p in required_params if params.get(p) is None]
                if missing_params:
                    return f"Error: {', '.join(missing_params)} are required for draw_curve action"
                    
                result = ableton.send_command("draw_automation_curve", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "start_time": start_time,
                    "end_time": end_time,
                    "start_value": start_value,
                    "end_value": end_value,
                    "curve_type": curve_type,
                    "num_points": num_points
                })
                return json.dumps(result, indent=2)
                
            elif action == "add_points":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                points = params.get("points")
                
                if device_name is None or parameter_name is None or points is None:
                    return "Error: device_name, parameter_name, and points are required for add_points action"
                    
                point_list = json.loads(points) if isinstance(points, str) else points
                result = ableton.send_command("add_automation_points", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "points": point_list,
                    "target": "arrangement"
                })
                return json.dumps(result, indent=2)
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: get, set, clear, draw_curve, add_points"
            
    except Exception as e:
        logger.error(f"Error in arrangement_automation: {str(e)}")
        return f"Error in arrangement_automation: {str(e)}"

@mcp.tool()
def automation_recording(ctx: Context, action: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Control automation recording.
    
    Parameters:
    - action: The action to perform
    - params: Optional parameters for the action
    
    Actions:
    - start: Start automation recording (params: {"track_index": int} - optional)
    - stop: Stop automation recording
    - get_status: Get current automation recording status
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "start":
                track_index = params.get("track_index")
                result = ableton.send_command("start_automation_recording", {
                    "track_index": track_index
                })
                return json.dumps(result, indent=2)
                
            elif action == "stop":
                result = ableton.send_command("stop_automation_recording", {})
                return json.dumps(result, indent=2)
                
            elif action == "get_status":
                result = ableton.send_command("get_automation_recording_status", {})
                return json.dumps(result, indent=2)
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: start, stop, get_status"
            
    except Exception as e:
        logger.error(f"Error in automation_recording: {str(e)}")
        return f"Error in automation_recording: {str(e)}"