# Consolidated device parameters functionality for AbletonMCP
import logging
from typing import Dict, Any, Optional, Literal
from fastmcp import Context
from . import mcp, get_ableton_connection
from ..utils import _get_parameter_purpose
from ..parameter_conversion import (
    musical_to_normalized, normalized_to_musical, get_parameter_info,
    format_musical_value, suggest_musical_value, ParameterConversionError,
    ParameterValidationError
)
from ..parameter_schemas import (
    get_device_schema, list_supported_devices,
    ParameterUnit, PARAMETER_CATEGORIES, ESSENTIAL_KEYWORDS,
    MODULATION_KEYWORDS, EFFECTS_KEYWORDS, FILTER_KEYWORDS, PARAMETER_SUGGESTIONS_STRUCTURE,
    DEVICE_SUGGESTIONS, DEVICE_TYPE_KEYWORDS
)

# Constants are now imported from parameter_schemas

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def device_parameters(
    ctx: Context,
    action: Literal[
        "get",
        "set",
        "get_common",
        "set_by_type",
        "search",
        "get_suggestions",
        "set_macro",
        "set_musical",
        "get_schema",
        "get_musical_values",
        "validate_musical_value",
    ],
    track_index: int,
    device_index: int,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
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
                return {"status": "ok", "data": result}
            
            elif action == "set":
                parameter_name = params.get("parameter_name")
                parameter_index = params.get("parameter_index")
                value = params.get("value")
                
                if parameter_name is None and parameter_index is None:
                    return {"status": "error", "message": "Either parameter_name or parameter_index must be provided"}
                if value is None:
                    return {"status": "error", "message": "value must be provided"}
                
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": parameter_name,
                    "parameter_index": parameter_index,
                    "value": value
                })
                
                if "parameter_name" in result:
                    return {
                        "status": "ok",
                        "device_name": result.get("device_name"),
                        "parameter_name": result.get("parameter_name"),
                        "value": result.get("value"),
                    }
                else:
                    return {"status": "error", "message": result.get("message", "Unknown error"), "result": result}
                
            elif action == "get_common":
                device_info = ableton.send_command("get_device_parameters", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                
                if "error" in device_info:
                    return {"status": "error", "message": device_info.get("error"), "data": device_info}
                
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
                return {"status": "ok", "data": result}
                
            elif action == "set_by_type":
                parameter_type = params.get("parameter_type")
                value = params.get("value")
                
                if parameter_type is None or value is None:
                    return {"status": "error", "message": "parameter_type and value are required"}
                
                device_info = ableton.send_command("get_device_parameters", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                
                if "error" in device_info:
                    return {"status": "error", "message": device_info.get("error"), "data": device_info}
                
                # Find parameter that matches the type
                matching_params = []
                for param in device_info.get("parameters", []):
                    if parameter_type.lower() in param["name"].lower():
                        matching_params.append(param)
                
                if not matching_params:
                    return {"status": "error", "message": f"No parameters found matching type '{parameter_type}'"}
                
                # Use the first matching parameter
                target_param = matching_params[0]
                
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": target_param["name"],
                    "value": value
                })
                
                if "parameter_name" in result:
                    return {"status": "ok", "parameter_type": parameter_type, "parameter_name": result.get("parameter_name"), "value": result.get("value")}
                else:
                    return {"status": "error", "message": result.get("message", "Unknown error"), "result": result}
                
            elif action == "search":
                search_term = params.get("search_term")
                if search_term is None:
                    return {"status": "error", "message": "search_term is required"}
                
                device_info = ableton.send_command("get_device_parameters", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                
                if "error" in device_info:
                    return {"status": "error", "message": device_info.get("error"), "data": device_info}
                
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
                return {"status": "ok", "data": result}
                
            elif action == "get_suggestions":
                device_info = ableton.send_command("get_device_parameters", {
                    "track_index": track_index,
                    "device_index": device_index
                })
                
                if "error" in device_info:
                    return {"status": "error", "message": device_info.get("error"), "data": device_info}
                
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
                return {"status": "ok", "data": result}
                
            elif action == "set_macro":
                macro_number = params.get("macro_number")
                value = params.get("value")
                
                if macro_number is None or value is None:
                    return {"status": "error", "message": "macro_number and value are required"}
                if macro_number < 1 or macro_number > 8:
                    return {"status": "error", "message": "Macro number must be between 1 and 8"}
                
                macro_name = f"Macro {macro_number}"
                
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": macro_name,
                    "value": value
                })
                
                if "parameter_name" in result:
                    return {"status": "ok", "parameter_name": macro_name, "value": result.get("value")}
                else:
                    return {"status": "error", "message": result.get("message", "Parameter not found or device does not support macros"), "result": result}
                
            elif action == "set_musical":
                parameter_name = params.get("parameter_name")
                value = params.get("value")
                # unit = params.get("unit")  # Optional override (not used currently)

                if parameter_name is None or value is None:
                    return {"status": "error", "message": "parameter_name and value are required"}

                try:
                    # Get device info to determine device name
                    device_info = ableton.send_command("get_device_parameters", {
                        "track_index": track_index,
                        "device_index": device_index
                    })

                    if "error" in device_info:
                        return {"status": "error", "message": device_info.get("error"), "data": device_info}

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
                            return {"status": "ok", "device_name": result.get("device_name"), "parameter_name": result.get("parameter_name"), "value": formatted_value}
                        else:
                            return {"status": "ok", "device_name": result.get("device_name"), "parameter_name": result.get("parameter_name"), "value": value}
                    else:
                        return {"status": "error", "message": result.get("message", "Unknown error"), "result": result}

                except (ParameterConversionError, ParameterValidationError) as e:
                    return {"status": "error", "message": str(e)}
                except Exception as e:
                    return {"status": "error", "message": f"Error setting musical parameter: {str(e)}"}
            
            elif action == "get_musical_values":
                try:
                    # Get current device parameters
                    device_info = ableton.send_command("get_device_parameters", {
                        "track_index": track_index,
                        "device_index": device_index
                    })
                    
                    if "error" in device_info:
                        return {"status": "error", "message": device_info.get("error"), "data": device_info}
                    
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
                    
                    return {"status": "ok", "data": musical_values}
                    
                except Exception as e:
                    return {"status": "error", "message": f"Error getting musical values: {str(e)}"}
            
            elif action == "validate_musical_value":
                parameter_name = params.get("parameter_name")
                value = params.get("value")
                
                if parameter_name is None or value is None:
                    return {"status": "error", "message": "parameter_name and value are required"}
                
                try:
                    # Get device info to determine device name
                    device_info = ableton.send_command("get_device_parameters", {
                        "track_index": track_index,
                        "device_index": device_index
                    })
                    
                    if "error" in device_info:
                        return {"status": "error", "message": device_info.get("error"), "data": device_info}
                    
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
                    
                    return {"status": "ok", "data": validation_result}
                    
                except (ParameterConversionError, ParameterValidationError) as e:
                    validation_result = {
                        "valid": False,
                        "error": str(e),
                        "parameter_name": parameter_name,
                        "attempted_value": value,
                        "suggestion": suggest_musical_value(device_name, parameter_name)
                    }
                    return {"status": "error", "data": validation_result}
                except Exception as e:
                    return {"status": "error", "message": f"Error validating musical value: {str(e)}"}
        
            elif action == "get_schema":
                try:
                    # Get device info to determine device name
                    device_info = ableton.send_command("get_device_parameters", {
                        "track_index": track_index,
                        "device_index": device_index
                    })
                    
                    if "error" in device_info:
                        return {"status": "error", "message": device_info.get("error"), "data": device_info}
                    
                    device_name = device_info.get("device_name", "Unknown")
                    device_schema = get_device_schema(device_name)
                    
                    if not device_schema:
                        return {
                            "status": "error",
                            "message": f"No parameter schema available for device '{device_name}'",
                            "supported_devices": list(list_supported_devices()),
                        }
                    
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
                    
                    return {"status": "ok", "data": schema_info}
                
                except Exception as e:
                    return {"status": "error", "message": f"Error getting schema: {str(e)}"}
            
            else:
                return {"status": "error", "message": "Unknown action", "action": str(action)}
    
    except Exception as e:
        logger.error(f"Error in device_parameters: {str(e)}")
        return {"status": "error", "message": str(e)}