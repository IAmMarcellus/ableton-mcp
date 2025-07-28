# Device parameter control functionality for AbletonMCP
import json
import logging
import sys
import os
from typing import Dict, Any, Optional, Union
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection
from ..utils import _get_parameter_purpose

# Add the project root to sys.path to import constants
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from constants import PARAMETER_CATEGORIES, ESSENTIAL_KEYWORDS, MODULATION_KEYWORDS, EFFECTS_KEYWORDS, FILTER_KEYWORDS, PARAMETER_SUGGESTIONS_STRUCTURE, DEVICE_SUGGESTIONS, DEVICE_TYPE_KEYWORDS, REVERB_PARAM_NAMES

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def get_device_parameters(ctx: Context, track_index: int, device_index: int) -> Dict[str, Any]:
    """
    Get all parameters for a device.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_index: The index of the device on the track
    
    Returns:
    - Dictionary with device information and parameters
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_device_parameters", {
            "track_index": track_index,
            "device_index": device_index
        })
        
        return result
    except Exception as e:
        logger.error(f"Error getting device parameters: {str(e)}")
        return {"error": f"Error getting device parameters: {str(e)}"}

@mcp.tool()
def set_device_parameter(ctx: Context, track_index: int, device_index: int, 
                         parameter_name: Optional[str] = None, 
                         parameter_index: Optional[int] = None, 
                         value: Optional[Union[float, int, str]] = None) -> str:
    """
    Set a device parameter by name or index.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_index: The index of the device on the track
    - parameter_name: The name of the parameter to set (alternative to parameter_index)
    - parameter_index: The index of the parameter to set (alternative to parameter_name)
    - value: The value to set the parameter to
    
    Returns:
    - String with the result of the operation
    """
    try:
        if parameter_name is None and parameter_index is None:
            return "Error: Either parameter_name or parameter_index must be provided"
        
        if value is None:
            return "Error: Value must be provided"
        
        ableton = get_ableton_connection()
        result = ableton.send_command("set_device_parameter", {
            "track_index": track_index,
            "device_index": device_index,
            "parameter_name": parameter_name,
            "parameter_index": parameter_index,
            "value": value
        })
        
        if "parameter_name" in result:
            return f"Set parameter '{result['parameter_name']}' of device '{result['device_name']}' to {result['value']}"
        else:
            return f"Failed to set parameter: {result.get('message', 'Unknown error')}"
    except Exception as e:
        logger.error(f"Error setting device parameter: {str(e)}")
        return f"Error setting device parameter: {str(e)}"

@mcp.tool()
def get_common_parameters(ctx: Context, track_index: int, device_index: int) -> Dict[str, Any]:
    """
    Get commonly used parameters for a device, categorized by type.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_index: The index of the device on the track
    
    Returns:
    - Dictionary with categorized parameters
    """
    try:
        ableton = get_ableton_connection()
        device_info = ableton.send_command("get_device_parameters", {
            "track_index": track_index,
            "device_index": device_index
        })
        
        if "error" in device_info:
            return device_info
        
        # Categorize parameters by common types
        categories = PARAMETER_CATEGORIES.copy()
        
        # Common parameter keywords for categorization
        essential_keywords = ESSENTIAL_KEYWORDS
        modulation_keywords = MODULATION_KEYWORDS
        effects_keywords = EFFECTS_KEYWORDS
        filter_keywords = FILTER_KEYWORDS
        
        for param in device_info.get("parameters", []):
            param_name_lower = param["name"].lower()
            categorized = False
            
            # Check each category
            for keyword in essential_keywords:
                if keyword in param_name_lower:
                    categories["essential"].append(param)
                    categorized = True
                    break
            
            if not categorized:
                for keyword in modulation_keywords:
                    if keyword in param_name_lower:
                        categories["modulation"].append(param)
                        categorized = True
                        break
            
            if not categorized:
                for keyword in effects_keywords:
                    if keyword in param_name_lower:
                        categories["effects"].append(param)
                        categorized = True
                        break
            
            if not categorized:
                for keyword in filter_keywords:
                    if keyword in param_name_lower:
                        categories["filters"].append(param)
                        categorized = True
                        break
            
            if not categorized:
                categories["other"].append(param)
        
        return {
            "device_name": device_info.get("device_name"),
            "categories": categories,
            "total_parameters": len(device_info.get("parameters", []))
        }
    except Exception as e:
        logger.error(f"Error getting common parameters: {str(e)}")
        return {"error": f"Error getting common parameters: {str(e)}"}

@mcp.tool()
def set_parameter_by_type(ctx: Context, track_index: int, device_index: int, 
                         parameter_type: str, value: float) -> str:
    """
    Set a parameter by its common type (e.g., 'reverb', 'delay', 'cutoff', 'resonance').
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_index: The index of the device on the track
    - parameter_type: Type of parameter ('reverb', 'delay', 'cutoff', 'resonance', 'mix', etc.)
    - value: The parameter value (0.0 to 1.0 for most parameters)
    """
    try:
        ableton = get_ableton_connection()
        device_info = ableton.send_command("get_device_parameters", {
            "track_index": track_index,
            "device_index": device_index
        })
        
        if "error" in device_info:
            return f"Error getting device info: {device_info['error']}"
        
        # Find parameter that matches the type
        matching_params = []
        for param in device_info.get("parameters", []):
            if parameter_type.lower() in param["name"].lower():
                matching_params.append(param)
        
        if not matching_params:
            return f"No parameters found matching type '{parameter_type}'"
        
        # Use the first matching parameter
        target_param = matching_params[0]
        
        result = ableton.send_command("set_device_parameter", {
            "track_index": track_index,
            "device_index": device_index,
            "parameter_name": target_param["name"],
            "value": value
        })
        
        if "parameter_name" in result:
            return f"Set {parameter_type} parameter '{result['parameter_name']}' to {result['value']}"
        else:
            return f"Failed to set {parameter_type} parameter: {result.get('message', 'Unknown error')}"
    except Exception as e:
        logger.error(f"Error setting parameter by type: {str(e)}")
        return f"Error setting parameter by type: {str(e)}"

@mcp.tool()
def search_device_parameters(ctx: Context, track_index: int, device_index: int, search_term: str) -> Dict[str, Any]:
    """
    Search for device parameters by name or keyword.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_index: The index of the device on the track
    - search_term: Term to search for in parameter names
    
    Returns:
    - Dictionary with matching parameters
    """
    try:
        ableton = get_ableton_connection()
        device_info = ableton.send_command("get_device_parameters", {
            "track_index": track_index,
            "device_index": device_index
        })
        
        if "error" in device_info:
            return device_info
        
        # Search for matching parameters
        matching_params = []
        search_lower = search_term.lower()
        
        for param in device_info.get("parameters", []):
            if search_lower in param["name"].lower():
                matching_params.append(param)
        
        return {
            "device_name": device_info.get("device_name"),
            "search_term": search_term,
            "matching_parameters": matching_params,
            "total_matches": len(matching_params)
        }
    except Exception as e:
        logger.error(f"Error searching device parameters: {str(e)}")
        return {"error": f"Error searching device parameters: {str(e)}"}

@mcp.tool()
def set_reverb_amount(ctx: Context, track_index: int, device_index: int, amount: float) -> str:
    """
    Set the reverb amount/wet level for a reverb device.
    
    Parameters:
    - track_index: The index of the track containing the reverb device
    - device_index: The index of the reverb device on the track
    - amount: Reverb amount/wet level (0.0 to 1.0)
    """
    try:
        ableton = get_ableton_connection()
        
        # Get device parameters to find the appropriate reverb parameter
        device_info = ableton.send_command("get_device_parameters", {
            "track_index": track_index,
            "device_index": device_index
        })
        
        if "error" in device_info:
            return f"Error getting device info: {device_info['error']}"
        
        # Look for common reverb parameter names in order of priority
        # Prioritize dry/wet and mix controls over other parameters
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
    except Exception as e:
        logger.error(f"Error setting reverb amount: {str(e)}")
        return f"Error setting reverb amount: {str(e)}"

@mcp.tool()
def set_delay_time(ctx: Context, track_index: int, device_index: int, time_ms: float) -> str:
    """
    Set the delay time for a delay device.
    
    Parameters:
    - track_index: The index of the track containing the delay device
    - device_index: The index of the delay device on the track
    - time_ms: Delay time in milliseconds
    """
    try:
        ableton = get_ableton_connection()
        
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
        # Most delay parameters expect values between 0.0 and 1.0
        # We'll map milliseconds to this range (assuming max delay of 2000ms)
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
    except Exception as e:
        logger.error(f"Error setting delay time: {str(e)}")
        return f"Error setting delay time: {str(e)}"

@mcp.tool()
def set_filter_cutoff(ctx: Context, track_index: int, device_index: int, frequency: float) -> str:
    """
    Set the cutoff frequency for a filter device.
    
    Parameters:
    - track_index: The index of the track containing the filter device
    - device_index: The index of the filter device on the track
    - frequency: Cutoff frequency in Hz (20-20000)
    """
    try:
        ableton = get_ableton_connection()
        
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
    except Exception as e:
        logger.error(f"Error setting filter cutoff: {str(e)}")
        return f"Error setting filter cutoff: {str(e)}"

@mcp.tool()
def set_macro_control(ctx: Context, track_index: int, device_index: int, macro_number: int, value: float) -> str:
    """
    Set a macro control value on a device (like Instrument/Audio Effect Rack).
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_index: The index of the device on the track
    - macro_number: The macro number (1-8)
    - value: The macro value (0.0 to 1.0)
    """
    try:
        if macro_number < 1 or macro_number > 8:
            return "Error: Macro number must be between 1 and 8"
        
        ableton = get_ableton_connection()
        
        # Macro parameters are typically named "Macro 1", "Macro 2", etc.
        macro_name = f"Macro {macro_number}"
        
        result = ableton.send_command("set_device_parameter", {
            "track_index": track_index,
            "device_index": device_index,
            "parameter_name": macro_name,
            "value": value
        })
        
        if "parameter_name" in result:
            return f"Set {macro_name} to {result['value']}"
        else:
            return f"Failed to set {macro_name}: {result.get('message', 'Parameter not found or device does not support macros')}"
    except Exception as e:
        logger.error(f"Error setting macro control: {str(e)}")
        return f"Error setting macro control: {str(e)}"

@mcp.tool()
def get_parameter_suggestions(ctx: Context, track_index: int, device_index: int) -> Dict[str, Any]:
    """
    Get intelligent parameter suggestions based on device type and common use cases.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_index: The index of the device on the track
    
    Returns:
    - Dictionary with suggested parameters and their purposes
    """
    try:
        ableton = get_ableton_connection()
        device_info = ableton.send_command("get_device_parameters", {
            "track_index": track_index,
            "device_index": device_index
        })
        
        if "error" in device_info:
            return device_info
        
        device_name = device_info.get("device_name", "").lower()
        device_class = device_info.get("device_class", "").lower()
        
        suggestions = PARAMETER_SUGGESTIONS_STRUCTURE.copy()
        
        # Device-specific suggestions
        device_suggestions = DEVICE_SUGGESTIONS
        
        # Find matching device type
        matched_type = None
        for device_type, keywords in DEVICE_TYPE_KEYWORDS.items():
            if any(keyword in device_name or keyword in device_class for keyword in keywords):
                matched_type = device_type
                break
        
        # Get suggestions for matched device type
        if matched_type and matched_type in device_suggestions:
            type_suggestions = device_suggestions[matched_type]
            
            # Find actual parameters that match suggestions
            for category, suggested_names in type_suggestions.items():
                for suggested_name in suggested_names:
                    for param in device_info.get('parameters', []):
                        param_name_lower = param['name'].lower()
                        if suggested_name in param_name_lower:
                            suggestions[category].append({
                                'parameter': param,
                                'purpose': f"Controls {suggested_name} - {_get_parameter_purpose(suggested_name)}"
                            })
                            break
        
        # If no specific suggestions, provide general ones
        if not any(suggestions.values()):
            common_params = ['dry/wet', 'mix', 'amount', 'level', 'gain', 'frequency', 'volume', 'rate']
            for param in device_info.get('parameters', []):
                param_name_lower = param['name'].lower()
                for common_param in common_params:
                    if common_param in param_name_lower:
                        suggestions['essential'].append({
                            'parameter': param,
                            'purpose': f"Controls {common_param}"
                        })
                        break
        
        return {
            "device_name": device_info.get('device_name'),
            "device_type": matched_type or 'unknown',
            "suggestions": suggestions,
            "total_suggestions": sum(len(cat) for cat in suggestions.values())
        }
    except Exception as e:
        logger.error(f"Error getting parameter suggestions: {str(e)}")
        return {"error": f"Error getting parameter suggestions: {str(e)}"}

# Device Management Tools

@mcp.tool()
def remove_device(ctx: Context, track_index: int, device_index: int) -> str:
    """
    Remove a device from a track.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_index: The index of the device to remove
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("remove_device", {
            "track_index": track_index,
            "device_index": device_index
        })
        
        return f"Removed device '{result.get('removed_device', 'unknown')}' from track {track_index}. Remaining devices: {result.get('remaining_devices', 0)}"
    except Exception as e:
        logger.error(f"Error removing device: {str(e)}")
        return f"Error removing device: {str(e)}"

@mcp.tool()
def clear_track_devices(ctx: Context, track_index: int) -> str:
    """
    Remove all devices from a track.
    
    Parameters:
    - track_index: The index of the track to clear devices from
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("clear_track_devices", {
            "track_index": track_index
        })
        
        removed_count = result.get('devices_removed_count', 0)
        removed_devices = result.get('removed_devices', [])
        device_names = [d.get('name', 'unknown') for d in removed_devices]
        
        if removed_count > 0:
            return f"Removed {removed_count} devices from track {track_index}: {', '.join(device_names)}"
        else:
            return f"No devices to remove from track {track_index}"
    except Exception as e:
        logger.error(f"Error clearing track devices: {str(e)}")
        return f"Error clearing track devices: {str(e)}"

@mcp.tool()
def move_device(ctx: Context, track_index: int, from_index: int, to_index: int) -> str:
    """
    Move a device to a different position in the device chain.
    
    Parameters:
    - track_index: The index of the track containing the device
    - from_index: The current index of the device to move
    - to_index: The target index to move the device to
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("move_device", {
            "track_index": track_index,
            "from_index": from_index,
            "to_index": to_index
        })
        
        return f"Moved device '{result.get('device_name', 'unknown')}' from position {from_index} to position {to_index} on track {track_index}"
    except Exception as e:
        logger.error(f"Error moving device: {str(e)}")
        return f"Error moving device: {str(e)}"

@mcp.tool()
def get_device_chain(ctx: Context, track_index: int) -> Dict[str, Any]:
    """
    Get comprehensive information about all devices on a track.
    
    Parameters:
    - track_index: The index of the track to get device chain information for
    
    Returns:
    - Dictionary with device chain information
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_device_chain", {
            "track_index": track_index
        })
        
        return result
    except Exception as e:
        logger.error(f"Error getting device chain: {str(e)}")
        return {"error": f"Error getting device chain: {str(e)}"}

@mcp.tool()
def replace_device(ctx: Context, track_index: int, device_index: int, new_device_uri: str) -> str:
    """
    Replace a device with another device.
    
    Parameters:
    - track_index: The index of the track containing the device to replace
    - device_index: The index of the device to replace
    - new_device_uri: The URI of the new device to load
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("replace_device", {
            "track_index": track_index,
            "device_index": device_index,
            "new_device_uri": new_device_uri
        })
        
        replaced_device = result.get('replaced_device', {})
        return f"Replaced device '{replaced_device.get('name', 'unknown')}' at position {device_index} on track {track_index}. Status: {result.get('status', 'unknown')}"
    except Exception as e:
        logger.error(f"Error replacing device: {str(e)}")
        return f"Error replacing device: {str(e)}"
