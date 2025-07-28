# Consolidated device parameters functionality for AbletonMCP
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
from constants import PARAMETER_CATEGORIES, ESSENTIAL_KEYWORDS, MODULATION_KEYWORDS, EFFECTS_KEYWORDS, FILTER_KEYWORDS, PARAMETER_SUGGESTIONS_STRUCTURE, DEVICE_SUGGESTIONS, DEVICE_TYPE_KEYWORDS

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def device_parameters(ctx: Context, action: str, track_index: int, device_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Control device parameters with intelligent suggestions.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track containing the device
    - device_index: The index of the device on the track
    - params: Optional parameters for the action
    
    Actions:
    - get: Get all parameters for a device
    - set: Set a device parameter (params: {"parameter_name": str OR "parameter_index": int, "value": float/int/str})
    - get_common: Get commonly used parameters categorized by type
    - set_by_type: Set parameter by type (params: {"parameter_type": str, "value": float})
    - search: Search for parameters by name (params: {"search_term": str})
    - get_suggestions: Get intelligent parameter suggestions based on device type
    - set_macro: Set macro control value (params: {"macro_number": int, "value": float})
    """
    try:
        ableton = get_ableton_connection()
        params = params or {}
        
        if action == "get":
            result = ableton.send_command("get_device_parameters", {
                "track_index": track_index,
                "device_index": device_index
            })
            return json.dumps(result, indent=2)
            
        elif action == "set":
            parameter_name = params.get("parameter_name")
            parameter_index = params.get("parameter_index")
            value = params.get("value")
            
            if parameter_name is None and parameter_index is None:
                return "Error: Either parameter_name or parameter_index must be provided"
            if value is None:
                return "Error: Value must be provided"
                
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
                
        elif action == "get_common":
            device_info = ableton.send_command("get_device_parameters", {
                "track_index": track_index,
                "device_index": device_index
            })
            
            if "error" in device_info:
                return json.dumps(device_info, indent=2)
            
            # Categorize parameters by common types
            categories = PARAMETER_CATEGORIES.copy()
            
            essential_keywords = ESSENTIAL_KEYWORDS
            modulation_keywords = MODULATION_KEYWORDS
            effects_keywords = EFFECTS_KEYWORDS
            filter_keywords = FILTER_KEYWORDS
            
            for param in device_info.get("parameters", []):
                param_name_lower = param["name"].lower()
                categorized = False
                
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
            
            result = {
                "device_name": device_info.get("device_name"),
                "categories": categories,
                "total_parameters": len(device_info.get("parameters", []))
            }
            return json.dumps(result, indent=2)
            
        elif action == "set_by_type":
            parameter_type = params.get("parameter_type")
            value = params.get("value")
            
            if parameter_type is None or value is None:
                return "Error: parameter_type and value are required for set_by_type action"
                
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
                
        elif action == "search":
            search_term = params.get("search_term")
            if search_term is None:
                return "Error: search_term is required for search action"
                
            device_info = ableton.send_command("get_device_parameters", {
                "track_index": track_index,
                "device_index": device_index
            })
            
            if "error" in device_info:
                return json.dumps(device_info, indent=2)
            
            # Search for matching parameters
            matching_params = []
            search_lower = search_term.lower()
            
            for param in device_info.get("parameters", []):
                if search_lower in param["name"].lower():
                    matching_params.append(param)
            
            result = {
                "device_name": device_info.get("device_name"),
                "search_term": search_term,
                "matching_parameters": matching_params,
                "total_matches": len(matching_params)
            }
            return json.dumps(result, indent=2)
            
        elif action == "get_suggestions":
            device_info = ableton.send_command("get_device_parameters", {
                "track_index": track_index,
                "device_index": device_index
            })
            
            if "error" in device_info:
                return json.dumps(device_info, indent=2)
            
            device_name = device_info.get("device_name", "").lower()
            device_class = device_info.get("device_class", "").lower()
            
            suggestions = PARAMETER_SUGGESTIONS_STRUCTURE.copy()
            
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
            
            result = {
                "device_name": device_info.get('device_name'),
                "device_type": matched_type or 'unknown',
                "suggestions": suggestions,
                "total_suggestions": sum(len(cat) for cat in suggestions.values())
            }
            return json.dumps(result, indent=2)
            
        elif action == "set_macro":
            macro_number = params.get("macro_number")
            value = params.get("value")
            
            if macro_number is None or value is None:
                return "Error: macro_number and value are required for set_macro action"
            if macro_number < 1 or macro_number > 8:
                return "Error: Macro number must be between 1 and 8"
            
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
                
        else:
            return f"Error: Unknown action '{action}'. Available actions: get, set, get_common, set_by_type, search, get_suggestions, set_macro"
            
    except Exception as e:
        logger.error(f"Error in device_parameters: {str(e)}")
        return f"Error in device_parameters: {str(e)}"