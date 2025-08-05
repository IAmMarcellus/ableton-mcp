# Consolidated device effects functionality for AbletonMCP
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection
from ..parameter_schemas import REVERB_PARAM_NAMES

# Constants are now imported from parameter_schemas

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def device_effects(ctx: Context, action: str, track_index: int, device_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Control specific effect parameters.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track containing the device
    - device_index: The index of the device on the track
    - params: Optional parameters for the action
    
    Actions:
    - set_reverb_amount: Set reverb amount/wet level (params: {"amount": float})
    - set_delay_time: Set delay time (params: {"time_ms": float})
    - set_filter_cutoff: Set filter cutoff frequency (params: {"frequency": float})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
        
            if action == "set_reverb_amount":
                amount = params.get("amount")
                if amount is None:
                    return "Error: amount parameter is required for set_reverb_amount action"
                    
                # Get device parameters to find the appropriate reverb parameter
                device_info = ableton.send_command("get_device_parameters", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                
                if "error" in device_info:
                    return f"Error getting device info: {device_info['error']}"
                
                # Look for common reverb parameter names in order of priority
                reverb_param_names = REVERB_PARAM_NAMES
                target_param = None
                
                # Search for parameters in priority order
                for reverb_name in reverb_param_names:
                    for param in device_info.get("parameters", []):
                        param_name_lower = param["name"].lower()
                        if reverb_name in param_name_lower:
                            target_param = param
                            break
                    if target_param:
                        break
                
                if not target_param:
                    return f"Could not find reverb amount parameter for device '{device_info.get('device_name', 'unknown')}'"
                
                # Set the parameter
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": target_param["name"],
                    "value": amount
                })
                
                if "parameter_name" in result:
                    return f"Set reverb amount '{result['parameter_name']}' to {result['value']}"
                else:
                    return f"Failed to set reverb amount: {result.get('message', 'Unknown error')}"
                    
            elif action == "set_delay_time":
                time_ms = params.get("time_ms")
                if time_ms is None:
                    return "Error: time_ms parameter is required for set_delay_time action"
                    
                # Get device parameters to find the appropriate delay time parameter
                device_info = ableton.send_command("get_device_parameters", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                
                if "error" in device_info:
                    return f"Error getting device info: {device_info['error']}"
                
                # Look for common delay time parameter names
                delay_param_names = ["time", "delay time", "delay", "left time", "right time"]
                target_param = None
                
                for param in device_info.get("parameters", []):
                    param_name_lower = param["name"].lower()
                    for delay_name in delay_param_names:
                        if delay_name in param_name_lower and "feedback" not in param_name_lower:
                            target_param = param
                            break
                    if target_param:
                        break
                
                if not target_param:
                    return f"Could not find delay time parameter for device '{device_info.get('device_name', 'unknown')}'"
                
                # Convert milliseconds to the appropriate value range
                max_delay_ms = 2000.0
                normalized_value = min(time_ms / max_delay_ms, 1.0)
                
                # Set the parameter
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": target_param["name"],
                    "value": normalized_value
                })
                
                if "parameter_name" in result:
                    return f"Set delay time '{result['parameter_name']}' to {time_ms}ms (normalized: {result['value']})"
                else:
                    return f"Failed to set delay time: {result.get('message', 'Unknown error')}"
                    
            elif action == "set_filter_cutoff":
                frequency = params.get("frequency")
                if frequency is None:
                    return "Error: frequency parameter is required for set_filter_cutoff action"
                    
                # Get device parameters to find the appropriate filter cutoff parameter
                device_info = ableton.send_command("get_device_parameters", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                
                if "error" in device_info:
                    return f"Error getting device info: {device_info['error']}"
                
                # Look for common filter cutoff parameter names
                cutoff_param_names = ["frequency", "freq", "cutoff", "cut"]
                target_param = None
                
                for param in device_info.get("parameters", []):
                    param_name_lower = param["name"].lower()
                    for cutoff_name in cutoff_param_names:
                        if cutoff_name in param_name_lower:
                            target_param = param
                            break
                    if target_param:
                        break
                
                if not target_param:
                    return f"Could not find filter cutoff parameter for device '{device_info.get('device_name', 'unknown')}'"
                
                # Convert frequency to normalized value (log scale, 20Hz to 20kHz)
                import math
                min_freq = 20.0
                max_freq = 20000.0
                frequency = max(min_freq, min(frequency, max_freq))
                normalized_value = math.log(frequency / min_freq) / math.log(max_freq / min_freq)
                
                # Set the parameter
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": target_param["name"],
                    "value": normalized_value
                })
                
                if "parameter_name" in result:
                    return f"Set filter cutoff '{result['parameter_name']}' to {frequency}Hz (normalized: {result['value']:.3f})"
                else:
                    return f"Failed to set filter cutoff: {result.get('message', 'Unknown error')}"
                    
            else:
                return f"Error: Unknown action '{action}'. Available actions: set_reverb_amount, set_delay_time, set_filter_cutoff"
            
    except Exception as e:
        logger.error(f"Error in device_effects: {str(e)}")
        return f"Error in device_effects: {str(e)}"