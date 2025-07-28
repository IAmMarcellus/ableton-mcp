# Automation tools for AbletonMCP MCP Server
from mcp.server.fastmcp import Context
from typing import List, Dict, Any, Optional
import json
import logging
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def get_clip_envelope(
    ctx: Context,
    track_index: int,
    clip_index: int, 
    device_name: str,
    parameter_name: str
) -> str:
    """
    Get automation envelope data for a parameter within a clip.
    
    Parameters:
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot containing the clip
    - device_name: The name of the device (or "mixer" for mixer parameters)
    - parameter_name: The name of the parameter to get envelope for
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_clip_envelope", {
            "track_index": track_index,
            "clip_index": clip_index,
            "device_name": device_name,
            "parameter_name": parameter_name
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting clip envelope from Ableton: {str(e)}")
        return f"Error getting clip envelope: {str(e)}"

@mcp.tool()
def set_clip_envelope(
    ctx: Context,
    track_index: int,
    clip_index: int,
    device_name: str,
    parameter_name: str,
    envelope_points: str
) -> str:
    """
    Set automation envelope points for a parameter within a clip.
    
    Parameters:
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot containing the clip
    - device_name: The name of the device (or "mixer" for mixer parameters)
    - parameter_name: The name of the parameter to automate
    - envelope_points: JSON string of automation points, each with 'time' and 'value' keys
    """
    try:
        ableton = get_ableton_connection()
        points = json.loads(envelope_points)
        result = ableton.send_command("set_clip_envelope", {
            "track_index": track_index,
            "clip_index": clip_index,
            "device_name": device_name,
            "parameter_name": parameter_name,
            "envelope_points": points
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error setting clip envelope in Ableton: {str(e)}")
        return f"Error setting clip envelope: {str(e)}"

@mcp.tool()
def clear_clip_envelope(
    ctx: Context,
    track_index: int,
    clip_index: int,
    device_name: str,
    parameter_name: str
) -> str:
    """
    Clear automation envelope for a parameter within a clip.
    
    Parameters:
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot containing the clip
    - device_name: The name of the device (or "mixer" for mixer parameters)
    - parameter_name: The name of the parameter to clear automation for
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("clear_clip_envelope", {
            "track_index": track_index,
            "clip_index": clip_index,
            "device_name": device_name,
            "parameter_name": parameter_name
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error clearing clip envelope in Ableton: {str(e)}")
        return f"Error clearing clip envelope: {str(e)}"

@mcp.tool()
def get_arrangement_automation(
    ctx: Context,
    track_index: int,
    device_name: str,
    parameter_name: str
) -> str:
    """
    Get arrangement view automation data for a parameter.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_name: The name of the device (or "mixer" for mixer parameters)
    - parameter_name: The name of the parameter to get automation for
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_arrangement_automation", {
            "track_index": track_index,
            "device_name": device_name,
            "parameter_name": parameter_name
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting arrangement automation from Ableton: {str(e)}")
        return f"Error getting arrangement automation: {str(e)}"

@mcp.tool()
def set_arrangement_automation(
    ctx: Context,
    track_index: int,
    device_name: str,
    parameter_name: str,
    envelope_points: str
) -> str:
    """
    Set arrangement view automation points for a parameter.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_name: The name of the device (or "mixer" for mixer parameters)
    - parameter_name: The name of the parameter to automate
    - envelope_points: JSON string of automation points, each with 'time' and 'value' keys
    """
    try:
        ableton = get_ableton_connection()
        points = json.loads(envelope_points)
        result = ableton.send_command("set_arrangement_automation", {
            "track_index": track_index,
            "device_name": device_name,
            "parameter_name": parameter_name,
            "envelope_points": points
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error setting arrangement automation in Ableton: {str(e)}")
        return f"Error setting arrangement automation: {str(e)}"

@mcp.tool()
def clear_arrangement_automation(
    ctx: Context,
    track_index: int,
    device_name: str,
    parameter_name: str
) -> str:
    """
    Clear arrangement view automation for a parameter.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_name: The name of the device (or "mixer" for mixer parameters)
    - parameter_name: The name of the parameter to clear automation for
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("clear_arrangement_automation", {
            "track_index": track_index,
            "device_name": device_name,
            "parameter_name": parameter_name
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error clearing arrangement automation in Ableton: {str(e)}")
        return f"Error clearing arrangement automation: {str(e)}"

@mcp.tool()
def start_automation_recording(
    ctx: Context,
    track_index: Optional[int] = None
) -> str:
    """
    Start automation recording for all parameters or specific track.
    
    Parameters:
    - track_index: Optional track index to arm for automation (None for global recording)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("start_automation_recording", {
            "track_index": track_index
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error starting automation recording in Ableton: {str(e)}")
        return f"Error starting automation recording: {str(e)}"

@mcp.tool()
def stop_automation_recording(ctx: Context) -> str:
    """
    Stop automation recording.
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("stop_automation_recording", {})
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error stopping automation recording in Ableton: {str(e)}")
        return f"Error stopping automation recording: {str(e)}"

@mcp.tool()
def get_automation_recording_status(ctx: Context) -> str:
    """
    Get current automation recording status.
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_automation_recording_status", {})
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting automation recording status from Ableton: {str(e)}")
        return f"Error getting automation recording status: {str(e)}"

@mcp.tool()
def draw_automation_curve(
    ctx: Context,
    track_index: int,
    device_name: str,
    parameter_name: str,
    start_time: float,
    end_time: float,
    start_value: float,
    end_value: float,
    curve_type: str = "linear",
    num_points: int = 10
) -> str:
    """
    Draw a smooth automation curve between two points.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_name: The name of the device (or "mixer" for mixer parameters)
    - parameter_name: The name of the parameter to automate
    - start_time: Start time of the curve in beats
    - end_time: End time of the curve in beats
    - start_value: Starting parameter value
    - end_value: Ending parameter value
    - curve_type: Type of curve ("linear", "exponential", "logarithmic", "sine")
    - num_points: Number of points to generate for the curve
    """
    try:
        ableton = get_ableton_connection()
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
    except Exception as e:
        logger.error(f"Error drawing automation curve in Ableton: {str(e)}")
        return f"Error drawing automation curve: {str(e)}"

@mcp.tool()
def add_automation_points(
    ctx: Context,
    track_index: int,
    device_name: str,
    parameter_name: str,
    points: str,
    target: str = "arrangement"
) -> str:
    """
    Add individual automation points to existing automation.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_name: The name of the device (or "mixer" for mixer parameters)
    - parameter_name: The name of the parameter to add points to
    - points: JSON string of automation points, each with 'time' and 'value' keys
    - target: Target automation type ("arrangement" or "clip")
    """
    try:
        ableton = get_ableton_connection()
        point_list = json.loads(points)
        result = ableton.send_command("add_automation_points", {
            "track_index": track_index,
            "device_name": device_name,
            "parameter_name": parameter_name,
            "points": point_list,
            "target": target
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error adding automation points in Ableton: {str(e)}")
        return f"Error adding automation points: {str(e)}"
