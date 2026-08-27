# Consolidated device parameters functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional, Union
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection
from ..utils import _get_parameter_purpose
from ..parameter_conversion import (
    musical_to_normalized, normalized_to_musical, get_parameter_info,
    format_musical_value, suggest_musical_value, ParameterConversionError,
    ParameterValidationError
)
from ..parameter_schemas import (
    get_device_schema, get_parameter_schema, list_supported_devices,
    list_device_parameters, ParameterUnit, PARAMETER_CATEGORIES, ESSENTIAL_KEYWORDS,
    MODULATION_KEYWORDS, EFFECTS_KEYWORDS, FILTER_KEYWORDS, PARAMETER_SUGGESTIONS_STRUCTURE,
    DEVICE_SUGGESTIONS, DEVICE_TYPE_KEYWORDS
)

# Constants are now imported from parameter_schemas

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
    - get_plugin_presets: Get host-exposed plugin presets for a plugin device
    - select_plugin_preset: Select a host-exposed plugin preset (params: {"preset_index": int OR "preset_name": str})
    - get_common: Get commonly used parameters categorized by type
    - set_by_type: Set parameter by type (params: {"parameter_type": str, "value": float})
    - search: Search for parameters by name (params: {"search_term": str})
    - get_suggestions: Get intelligent parameter suggestions based on device type
    - set_macro: Set macro control value (params: {"macro_number": int, "value": float})
    - set_musical: Set parameter using musical units (params: {"parameter_name": str, "value": float/str, "unit": str (optional)})
    - get_schema: Get parameter schema for a device
    - get_musical_values: Get current parameters in musical units
    - validate_musical_value: Check if a musical value is valid for a parameter (params: {"parameter_name": str, "value": float/str})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get":
                result = ableton.send_command("get_device_parameters", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                return json.dumps(result, indent=2)

            elif action == "get_plugin_presets":
                result = ableton.send_command("get_plugin_presets", {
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

            elif action == "select_plugin_preset":
                preset_index = params.get("preset_index")
                preset_name = params.get("preset_name")

                if preset_index is None and preset_name is None:
                    return "Error: Either preset_index or preset_name must be provided"

                result = ableton.send_command("select_plugin_preset", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "preset_index": preset_index,
                    "preset_name": preset_name
                })
                return json.dumps(result, indent=2)
                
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
                
            elif action == "set_musical":
                parameter_name = params.get("parameter_name")
                value = params.get("value")
                # unit = params.get("unit")  # Optional unit override - TODO: implement unit override
                
                if parameter_name is None or value is None:
                    return "Error: parameter_name and value are required for set_musical action"
                
                try:
                    # Get device info to determine device name
                    device_info = ableton.send_command("get_device_parameters", {
                        "track_index": track_index,
                        "device_index": device_index
                    })
                    
                    if "error" in device_info:
                        return json.dumps(device_info, indent=2)
                    
                    device_name = device_info.get("device_name", "Unknown")
                    
                    # Convert musical value to normalized
                    normalized_value = musical_to_normalized(device_name, parameter_name, value)
                    
                    # Set the parameter using normalized value
                    result = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": parameter_name,
                        "value": normalized_value
                    })
                    
                    if "parameter_name" in result:
                        # Get parameter info for formatting
                        param_info = get_parameter_info(device_name, parameter_name)
                        if param_info:
                            formatted_value = format_musical_value(value, ParameterUnit(param_info["unit"]))
                            return f"Set parameter '{result['parameter_name']}' of device '{result['device_name']}' to {formatted_value}"
                        else:
                            return f"Set parameter '{result['parameter_name']}' of device '{result['device_name']}' to {value}"
                    else:
                        return f"Failed to set parameter: {result.get('message', 'Unknown error')}"
                    
                except (ParameterConversionError, ParameterValidationError) as e:
                    return f"Parameter error: {str(e)}"
                except Exception as e:
                    return f"Error setting musical parameter: {str(e)}"
                
            elif action == "get_schema":
                try:
                    # Get device info to determine device name
                    device_info = ableton.send_command("get_device_parameters", {
                        "track_index": track_index,
                        "device_index": device_index
                    })
                    
                    if "error" in device_info:
                        return json.dumps(device_info, indent=2)
                    
                    device_name = device_info.get("device_name", "Unknown")
                    device_schema = get_device_schema(device_name)
                    
                    if not device_schema:
                        return f"No parameter schema available for device '{device_name}'. Supported devices: {', '.join(list_supported_devices())}"
                    
                    # Convert schema to JSON-serializable format
                    schema_info = {
                        "device_name": device_name,
                        "supported_parameters": {},
                        "total_parameters": len(device_schema)
                    }
                    
                    for param_name, schema in device_schema.items():
                        schema_info["supported_parameters"][param_name] = {
                            "scaling": schema.scaling.value,
                            "range": [schema.range_min, schema.range_max],
                            "unit": schema.unit.value,
                            "musical_meaning": schema.musical_meaning,
                            "step_size": schema.step_size,
                            "allowed_values": schema.allowed_values
                        }
                    
                    return json.dumps(schema_info, indent=2)
                    
                except Exception as e:
                    return f"Error getting schema: {str(e)}"
                    
            elif action == "get_musical_values":
                try:
                    # Get current device parameters
                    device_info = ableton.send_command("get_device_parameters", {
                        "track_index": track_index,
                        "device_index": device_index
                    })
                    
                    if "error" in device_info:
                        return json.dumps(device_info, indent=2)
                    
                    device_name = device_info.get("device_name", "Unknown")
                    parameters = device_info.get("parameters", [])
                    
                    musical_values = {
                        "device_name": device_name,
                        "parameters": {},
                        "unsupported_parameters": []
                    }
                    
                    for param in parameters:
                        param_name = param["name"]
                        normalized_value = param["value"]
                        
                        try:
                            # Convert to musical value
                            musical_value = normalized_to_musical(device_name, param_name, normalized_value)
                            param_info = get_parameter_info(device_name, param_name)
                            
                            if param_info:
                                formatted_value = format_musical_value(musical_value, ParameterUnit(param_info["unit"]))
                                musical_values["parameters"][param_name] = {
                                    "musical_value": musical_value,
                                    "formatted_value": formatted_value,
                                    "unit": param_info["unit"],
                                    "normalized_value": normalized_value,
                                    "musical_meaning": param_info["musical_meaning"]
                                }
                            else:
                                musical_values["parameters"][param_name] = {
                                    "musical_value": musical_value,
                                    "formatted_value": str(musical_value),
                                    "normalized_value": normalized_value
                                }
                        except (ParameterConversionError, ParameterValidationError):
                            # Parameter not supported by schema
                            musical_values["unsupported_parameters"].append({
                                "name": param_name,
                                "normalized_value": normalized_value
                            })
                    
                    return json.dumps(musical_values, indent=2)
                    
                except Exception as e:
                    return f"Error getting musical values: {str(e)}"
                    
            elif action == "validate_musical_value":
                parameter_name = params.get("parameter_name")
                value = params.get("value")
                
                if parameter_name is None or value is None:
                    return "Error: parameter_name and value are required for validate_musical_value action"
                
                try:
                    # Get device info to determine device name
                    device_info = ableton.send_command("get_device_parameters", {
                        "track_index": track_index,
                        "device_index": device_index
                    })
                    
                    if "error" in device_info:
                        return json.dumps(device_info, indent=2)
                    
                    device_name = device_info.get("device_name", "Unknown")
                    
                    # Try to convert the value (this will validate it)
                    normalized_value = musical_to_normalized(device_name, parameter_name, value)
                    param_info = get_parameter_info(device_name, parameter_name)
                    
                    validation_result = {
                        "valid": True,
                        "device_name": device_name,
                        "parameter_name": parameter_name,
                        "musical_value": value,
                        "normalized_value": normalized_value
                    }
                    
                    if param_info:
                        formatted_value = format_musical_value(value, ParameterUnit(param_info["unit"]))
                        validation_result.update({
                            "formatted_value": formatted_value,
                            "unit": param_info["unit"],
                            "range": param_info["range"],
                            "musical_meaning": param_info["musical_meaning"]
                        })
                    
                    return json.dumps(validation_result, indent=2)
                    
                except (ParameterConversionError, ParameterValidationError) as e:
                    validation_result = {
                        "valid": False,
                        "error": str(e),
                        "parameter_name": parameter_name,
                        "attempted_value": value
                    }
                    
                    # Try to get parameter info for helpful error context
                    try:
                        device_info = ableton.send_command("get_device_parameters", {
                            "track_index": track_index,
                            "device_index": device_index
                        })
                        device_name = device_info.get("device_name", "Unknown")
                        param_info = get_parameter_info(device_name, parameter_name)
                        if param_info:
                            validation_result.update({
                                "expected_range": param_info["range"],
                                "expected_unit": param_info["unit"],
                                "suggestion": suggest_musical_value(device_name, parameter_name)
                            })
                    except Exception:
                        pass
                    
                    return json.dumps(validation_result, indent=2)
                except Exception as e:
                    return f"Error validating musical value: {str(e)}"
        
            else:
                return f"Error: Unknown action '{action}'. Available actions: get, set, get_plugin_presets, select_plugin_preset, get_common, set_by_type, search, get_suggestions, set_macro, set_musical, get_schema, get_musical_values, validate_musical_value"
            
    except Exception as e:
        logger.error(f"Error in device_parameters: {str(e)}")
        return f"Error in device_parameters: {str(e)}"
