# Consolidated automation functionality for AbletonMCP
import json
from typing import Dict, Any, Optional, Literal
from fastmcp import Context
from . import mcp, get_ableton_connection

@mcp.tool()
def clip_automation(
    ctx: Context,
    action: Literal["get_envelope", "set_envelope", "clear_envelope"],
    track_index: int,
    clip_index: int,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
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
                    return {"status": "error", "message": "device_name and parameter_name are required", "action": action}
                
                ctx.info(f"Getting clip envelope t={track_index} c={clip_index} device='{device_name}' param='{parameter_name}'")
                result = ableton.send_command("get_clip_envelope", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name
                })
                return {"status": "ok", "data": result}
                
            elif action == "set_envelope":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                envelope_points = params.get("envelope_points")
                
                if device_name is None or parameter_name is None or envelope_points is None:
                    return {"status": "error", "message": "device_name, parameter_name, and envelope_points are required", "action": action}
                    
                points = json.loads(envelope_points) if isinstance(envelope_points, str) else envelope_points
                ctx.info(f"Setting clip envelope t={track_index} c={clip_index} device='{device_name}' param='{parameter_name}' points={len(points) if isinstance(points, list) else 'n/a'}")
                result = ableton.send_command("set_clip_envelope", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "envelope_points": points
                })
                return {"status": "ok", "data": result}
                
            elif action == "clear_envelope":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                
                if device_name is None or parameter_name is None:
                    return {"status": "error", "message": "device_name and parameter_name are required", "action": action}
                    
                ctx.info(f"Clearing clip envelope t={track_index} c={clip_index} device='{device_name}' param='{parameter_name}'")
                result = ableton.send_command("clear_clip_envelope", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name
                })
                return {"status": "ok", "data": result}
            
            else:
                return {"status": "error", "message": "Unknown action", "action": str(action)}
            
    except Exception as e:
        ctx.error(f"Error in clip_automation: {str(e)}")
        return {"status": "error", "message": str(e)}

@mcp.tool()
def arrangement_automation(
    ctx: Context,
    action: Literal["get", "set", "clear", "draw_curve", "add_points"],
    track_index: int,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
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
                    return {"status": "error", "message": "device_name and parameter_name are required", "action": action}
                    
                ctx.info(f"Getting arrangement automation t={track_index} device='{device_name}' param='{parameter_name}'")
                result = ableton.send_command("get_arrangement_automation", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name
                })
                return {"status": "ok", "data": result}
                
            elif action == "set":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                envelope_points = params.get("envelope_points")
                
                if device_name is None or parameter_name is None or envelope_points is None:
                    return {"status": "error", "message": "device_name, parameter_name, and envelope_points are required", "action": action}
                    
                points = json.loads(envelope_points) if isinstance(envelope_points, str) else envelope_points
                ctx.info(f"Setting arrangement automation t={track_index} device='{device_name}' param='{parameter_name}' points={len(points) if isinstance(points, list) else 'n/a'}")
                result = ableton.send_command("set_arrangement_automation", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "envelope_points": points
                })
                return {"status": "ok", "data": result}
                
            elif action == "clear":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                
                if device_name is None or parameter_name is None:
                    return {"status": "error", "message": "device_name and parameter_name are required", "action": action}
                    
                ctx.info(f"Clearing arrangement automation t={track_index} device='{device_name}' param='{parameter_name}'")
                result = ableton.send_command("clear_arrangement_automation", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name
                })
                return {"status": "ok", "data": result}
                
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
                    return {"status": "error", "message": f"Missing required params: {', '.join(missing_params)}", "action": action}
                    
                ctx.info(f"Drawing automation curve t={track_index} device='{device_name}' param='{parameter_name}' {start_time}->{end_time} {start_value}->{end_value} type={curve_type} points={num_points}")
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
                return {"status": "ok", "data": result}
                
            elif action == "add_points":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                points = params.get("points")
                
                if device_name is None or parameter_name is None or points is None:
                    return {"status": "error", "message": "device_name, parameter_name, and points are required", "action": action}
                    
                point_list = json.loads(points) if isinstance(points, str) else points
                ctx.info(f"Adding automation points t={track_index} device='{device_name}' param='{parameter_name}' count={len(point_list) if isinstance(point_list, list) else 'n/a'}")
                result = ableton.send_command("add_automation_points", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "points": point_list,
                    "target": "arrangement"
                })
                return {"status": "ok", "data": result}
                
            else:
                return {"status": "error", "message": "Unknown action", "action": str(action)}
            
    except Exception as e:
        ctx.error(f"Error in arrangement_automation: {str(e)}")
        return {"status": "error", "message": str(e)}

@mcp.tool()
def automation_recording(
    ctx: Context,
    action: Literal["start", "stop", "get_status"],
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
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
                ctx.info(f"Starting automation recording track_index={track_index}")
                result = ableton.send_command("start_automation_recording", {
                    "track_index": track_index
                })
                return {"status": "ok", "message": "Automation recording started", "data": result}
                
            elif action == "stop":
                ctx.info("Stopping automation recording")
                result = ableton.send_command("stop_automation_recording", {})
                return {"status": "ok", "data": result}
                
            elif action == "get_status":
                ctx.info("Getting automation recording status")
                result = ableton.send_command("get_automation_recording_status", {})
                return {"status": "ok", "data": result}
                
            else:
                return {"status": "error", "message": "Unknown action", "action": action}
            
    except Exception as e:
        ctx.error(f"Error in automation_recording: {str(e)}")
        return {"status": "error", "message": str(e), "error_code": "automation_recording_error"}