# Consolidated device effects functionality for AbletonMCP
import logging
from typing import Dict, Any, Optional, Literal
from fastmcp import Context
from . import mcp, get_ableton_connection
from ..parameter_schemas import REVERB_PARAM_NAMES

# Constants are now imported from parameter_schemas

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def device_effects(
    ctx: Context,
    action: Literal["set_reverb_amount", "set_delay_time", "set_filter_cutoff"],
    track_index: int,
    device_index: int,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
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
                    return {"status": "error", "message": "amount parameter is required for set_reverb_amount action"}
                    
                # Get device parameters to find the appropriate reverb parameter
                device_info = ableton.send_command("get_device_parameters", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                
                if "error" in device_info:
                    return {"status": "error", "message": f"Error getting device info: {device_info['error']}", "data": device_info}
                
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
                    return {"status": "error", "message": f"Could not find reverb amount parameter for device '{device_info.get('device_name', 'unknown')}'"}
                
                # Set the parameter
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": target_param["name"],
                    "value": amount
                })
                
                if "parameter_name" in result:
                    return {"status": "ok", "message": "Reverb amount set", "data": {"parameter_name": result.get("parameter_name"), "value": result.get("value"), "result": result}}
                else:
                    return {"status": "error", "message": f"Failed to set reverb amount: {result.get('message', 'Unknown error')}", "data": result}
                    
            elif action == "set_delay_time":
                time_ms = params.get("time_ms")
                if time_ms is None:
                    return {"status": "error", "message": "time_ms parameter is required for set_delay_time action"}
                    
                # Get device parameters to find the appropriate delay time parameter
                device_info = ableton.send_command("get_device_parameters", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                
                if "error" in device_info:
                    return {"status": "error", "message": f"Error getting device info: {device_info['error']}", "data": device_info}
                
                # Prefer real time parameters; avoid matching mode/sync/feedback
                params_list = device_info.get("parameters", [])
                excluded_tokens = ("mode", "sync", "feedback", "offset", "rate", "note", "division")
                preferred_tokens = ("time",)
                
                def is_time_param(name: str) -> bool:
                    n = name.lower()
                    if any(tok in n for tok in excluded_tokens):
                        return False
                    return any(tok in n for tok in preferred_tokens)
                
                # Try generic time first (no left/right), then left/right pairs
                generic_time = None
                left_time = None
                right_time = None
                for p in params_list:
                    n = p["name"].lower()
                    if not is_time_param(n):
                        continue
                    if "left" in n or n.startswith("1 "):
                        left_time = left_time or p
                    elif "right" in n or n.startswith("2 "):
                        right_time = right_time or p
                    elif n == "time" or n.endswith(" time") or n.endswith(" delay time"):
                        # Prefer exact/generic matches
                        generic_time = generic_time or p
                
                # Convert milliseconds to normalized value (cap to 2000ms)
                max_delay_ms = 2000.0
                normalized_value = min(max(time_ms, 0.0) / max_delay_ms, 1.0)
                
                results = []
                if generic_time is not None:
                    res = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": generic_time["name"],
                        "value": normalized_value
                    })
                    results.append(res)
                elif left_time is not None or right_time is not None:
                    if left_time is not None:
                        res_l = ableton.send_command("set_device_parameter", {
                            "track_index": track_index,
                            "device_index": device_index,
                            "parameter_name": left_time["name"],
                            "value": normalized_value
                        })
                        results.append(res_l)
                    if right_time is not None:
                        res_r = ableton.send_command("set_device_parameter", {
                            "track_index": track_index,
                            "device_index": device_index,
                            "parameter_name": right_time["name"],
                            "value": normalized_value
                        })
                        results.append(res_r)
                
                if not results:
                    return {"status": "error", "message": f"Could not find delay time parameter for device '{device_info.get('device_name', 'unknown')}'"}
                
                # Success summary
                return {
                    "status": "ok",
                    "message": "Delay time set",
                    "data": {
                        "time_ms": time_ms,
                        "normalized_value": normalized_value,
                        "updated_parameters": [
                            {"parameter_name": r.get("parameter_name"), "value": r.get("value")} for r in results if isinstance(r, dict)
                        ],
                        "results": results,
                    }
                }
                    
            elif action == "set_filter_cutoff":
                frequency = params.get("frequency")
                if frequency is None:
                    return {"status": "error", "message": "frequency parameter is required for set_filter_cutoff action"}
                    
                # Get device parameters to find the appropriate filter cutoff parameter
                device_info = ableton.send_command("get_device_parameters", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                
                if "error" in device_info:
                    return {"status": "error", "message": f"Error getting device info: {device_info['error']}", "data": device_info}
                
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
                    return {"status": "error", "message": f"Could not find filter cutoff parameter for device '{device_info.get('device_name', 'unknown')}'"}
                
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
                    return {"status": "ok", "message": "Filter cutoff set", "data": {"parameter_name": result.get("parameter_name"), "frequency": frequency, "normalized_value": result.get("value"), "result": result}}
                else:
                    return {"status": "error", "message": f"Failed to set filter cutoff: {result.get('message', 'Unknown error')}", "data": result}
                    
            else:
                return {"status": "error", "message": "Unknown action", "action": action}
            
    except Exception as e:
        logger.error(f"Error in device_effects: {str(e)}")
        return {"status": "error", "message": str(e)}