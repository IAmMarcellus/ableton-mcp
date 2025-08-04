# Consolidated EQ control functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection
from ..parameter_conversion import (
    musical_to_normalized, format_musical_value, ParameterConversionError, ParameterValidationError
)
from ..parameter_schemas import ParameterUnit, EQ_PRESETS, DEVICE_PRESETS

# Constants are now imported from parameter_schemas

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def eq_control(ctx: Context, action: str, track_index: int, device_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Control EQ Eight parameters and presets.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track containing the EQ Eight
    - device_index: The index of the EQ Eight device on the track
    - params: Optional parameters for the action
    
    Actions:
    - set_band: Set parameters for a specific band (params: {"band_index": int, "frequency": float (Hz), "gain": float (dB), "q"|"resonance": float, "filter_type"|"type": str/int})
    - set_global: Set global EQ parameters (params: {"scale": float (dB), "mode": str/int, "oversampling": bool})
    - apply_preset: Apply an EQ preset (params: {"preset_type": str})
    - apply_device_preset: Apply a device preset (params: {"preset_name": str})
    - get_available_presets: Get list of available presets
    - set_band_musical: Set band parameters using musical units (params: {"band_index": int, "frequency": float (Hz), "gain": float (dB), "q"|"resonance": float, "filter_type"|"type": str})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
        
        # First, verify that this is an EQ Eight device for most actions
        if action != "get_available_presets":
            device_info = ableton.send_command("get_device_parameters", {
                "track_index": track_index,
                "device_index": device_index
            })
            
            if "device_name" not in device_info or "EQ Eight" not in device_info["device_name"]:
                return f"Error: Device at index {device_index} is not an EQ Eight device"
        
        if action == "set_band":
            band_index = params.get("band_index")
            frequency = params.get("frequency")
            gain = params.get("gain")
            # Support both "q" and "resonance" for backward compatibility
            q = params.get("q") if "q" in params else params.get("resonance")
            # Support both "filter_type" and "type" for backward compatibility
            filter_type = params.get("filter_type") if "filter_type" in params else params.get("type")
            
            if band_index is None:
                return "Error: band_index is required for set_band action"
            if band_index < 0 or band_index > 7:
                return "Error: Band index must be between 0 and 7"
            
            results = []
            
            # Set frequency if provided
            if frequency is not None:
                freq_param_name = f"{band_index + 1} Frequency A"
                try:
                    normalized_freq = musical_to_normalized("EQ Eight", freq_param_name, frequency)
                    result = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": freq_param_name,
                        "value": normalized_freq
                    })
                    results.append(f"frequency: {format_musical_value(frequency, ParameterUnit.HZ)}")
                except (ParameterConversionError, ParameterValidationError) as e:
                    results.append(f"frequency error: {str(e)}")
            
            # Set gain if provided
            if gain is not None:
                gain_param_name = f"{band_index + 1} Gain A"
                try:
                    normalized_gain = musical_to_normalized("EQ Eight", gain_param_name, gain)
                    result = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": gain_param_name,
                        "value": normalized_gain
                    })
                    results.append(f"gain: {format_musical_value(gain, ParameterUnit.DB)}")
                except (ParameterConversionError, ParameterValidationError) as e:
                    results.append(f"gain error: {str(e)}")
            
            # Set Q if provided
            if q is not None:
                q_param_name = f"{band_index + 1} Resonance A"
                try:
                    normalized_q = musical_to_normalized("EQ Eight", q_param_name, q)
                    result = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": q_param_name,
                        "value": normalized_q
                    })
                    results.append(f"Q: {q:.2f}")
                except (ParameterConversionError, ParameterValidationError) as e:
                    results.append(f"Q error: {str(e)}")
            
            # Set filter type if provided
            if filter_type is not None:
                type_param_name = f"{band_index + 1} Filter Type A"
                
                # Map preset filter type names to schema names for compatibility
                filter_type_mapping = {
                    "low_cut": "Low Cut 48",
                    "high_cut": "High Cut 48", 
                    "low_shelf": "Low Shelf",
                    "high_shelf": "High Shelf",
                    "bell": "Bell",
                    "notch": "Notch",
                    "flat": "Bell"  # Flat is essentially a bell with 0 gain
                }
                
                # Convert to string and lowercase for comparison
                filter_type_key = str(filter_type).lower()
                if filter_type_key in filter_type_mapping:
                    schema_filter_type = filter_type_mapping[filter_type_key]
                else:
                    # Try using the value as-is (in case it's already in schema format)
                    schema_filter_type = filter_type
                
                try:
                    normalized_type = musical_to_normalized("EQ Eight", type_param_name, schema_filter_type)
                    result = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": type_param_name,
                        "value": normalized_type
                    })
                    results.append(f"type: {filter_type}")
                except (ParameterConversionError, ParameterValidationError) as e:
                    results.append(f"type error: {str(e)}")
            
            if results:
                return f"Set EQ band {band_index + 1}: {', '.join(results)}"
            else:
                return "No parameters were provided to set"
                
        elif action == "set_global":
            scale = params.get("scale")
            mode = params.get("mode")
            oversampling = params.get("oversampling")
            
            results = []
            
            # Set scale if provided
            if scale is not None:
                normalized_scale = (scale - 0.5) / 1.5
                normalized_scale = max(0.0, min(1.0, normalized_scale))
                
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": "Scale",
                    "value": normalized_scale
                })
                results.append(f"scale: {scale}")
            
            # Set mode if provided
            if mode is not None:
                mode_map = {"stereo": 0, "l/r": 1, "m/s": 2}
                
                if isinstance(mode, str):
                    mode_lower = mode.lower()
                    if mode_lower in mode_map:
                        mode_value = mode_map[mode_lower] / 2.0
                    else:
                        return f"Error: Unknown mode '{mode}'. Available modes: {', '.join(mode_map.keys())}"
                else:
                    mode_value = mode / 2.0
                
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": "Mode",
                    "value": mode_value
                })
                results.append(f"mode: {mode}")
            
            # Set oversampling if provided
            if oversampling is not None:
                oversample_value = 1.0 if oversampling else 0.0
                
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": "Oversampling",
                    "value": oversample_value
                })
                results.append(f"oversampling: {'on' if oversampling else 'off'}")
            
            if results:
                return f"Set EQ global parameters: {', '.join(results)}"
            else:
                return "No parameters were provided to set"
                
        elif action == "apply_preset":
            preset_type = params.get("preset_type")
            if preset_type is None:
                return "Error: preset_type is required for apply_preset action"
                
            eq_presets = EQ_PRESETS
            
            if preset_type not in eq_presets:
                available_presets = list(eq_presets.keys())
                return f"EQ preset '{preset_type}' not found. Available presets: {', '.join(available_presets)}"
            
            preset = eq_presets[preset_type]
            results = []
            
            for band_config in preset["bands"]:
                band_index = band_config["band"]
                
                # Apply the band configuration using the set_band logic
                band_results = []
                
                # Set frequency if provided
                if "frequency" in band_config:
                    freq_param_name = f"{band_index + 1} Frequency A"
                    frequency = band_config["frequency"]
                    try:
                        normalized_freq = musical_to_normalized("EQ Eight", freq_param_name, frequency)
                        ableton.send_command("set_device_parameter", {
                            "track_index": track_index,
                            "device_index": device_index,
                            "parameter_name": freq_param_name,
                            "value": normalized_freq
                        })
                        band_results.append(f"frequency: {format_musical_value(frequency, ParameterUnit.HZ)}")
                    except (ParameterConversionError, ParameterValidationError) as e:
                        band_results.append(f"frequency error: {str(e)}")
                
                # Set gain if provided
                if "gain" in band_config:
                    gain_param_name = f"{band_index + 1} Gain A"
                    gain = band_config["gain"]
                    try:
                        normalized_gain = musical_to_normalized("EQ Eight", gain_param_name, gain)
                        ableton.send_command("set_device_parameter", {
                            "track_index": track_index,
                            "device_index": device_index,
                            "parameter_name": gain_param_name,
                            "value": normalized_gain
                        })
                        band_results.append(f"gain: {format_musical_value(gain, ParameterUnit.DB)}")
                    except (ParameterConversionError, ParameterValidationError) as e:
                        band_results.append(f"gain error: {str(e)}")
                
                # Set Q if provided - support both "resonance" and "q" for backward compatibility
                q_value = band_config.get("resonance") if "resonance" in band_config else band_config.get("q")
                if q_value is not None:
                    q_param_name = f"{band_index + 1} Resonance A"
                    try:
                        normalized_q = musical_to_normalized("EQ Eight", q_param_name, q_value)
                        ableton.send_command("set_device_parameter", {
                            "track_index": track_index,
                            "device_index": device_index,
                            "parameter_name": q_param_name,
                            "value": normalized_q
                        })
                        band_results.append(f"Q: {q_value:.2f}")
                    except (ParameterConversionError, ParameterValidationError) as e:
                        band_results.append(f"Q error: {str(e)}")
                
                # Set filter type if provided - support both "filter_type" and "type" for backward compatibility
                filter_type = band_config.get("filter_type") if "filter_type" in band_config else band_config.get("type")
                if filter_type is not None:
                    type_param_name = f"{band_index + 1} Filter Type A"
                    
                    # Map preset filter type names to schema names for compatibility
                    filter_type_mapping = {
                        "low_cut": "Low Cut 48",
                        "high_cut": "High Cut 48", 
                        "low_shelf": "Low Shelf",
                        "high_shelf": "High Shelf",
                        "bell": "Bell",
                        "notch": "Notch",
                        "flat": "Bell"  # Flat is essentially a bell with 0 gain
                    }
                    
                    # Convert to string and lowercase for comparison
                    filter_type_key = str(filter_type).lower()
                    if filter_type_key in filter_type_mapping:
                        schema_filter_type = filter_type_mapping[filter_type_key]
                    else:
                        # Try using the value as-is (in case it's already in schema format)
                        schema_filter_type = filter_type
                    
                    try:
                        normalized_type = musical_to_normalized("EQ Eight", type_param_name, schema_filter_type)
                        ableton.send_command("set_device_parameter", {
                            "track_index": track_index,
                            "device_index": device_index,
                            "parameter_name": type_param_name,
                            "value": normalized_type
                        })
                        band_results.append(f"type: {filter_type}")
                    except (ParameterConversionError, ParameterValidationError) as e:
                        band_results.append(f"type error: {str(e)}")
                results.append(f"Band {band_index + 1}: {', '.join(band_results) if band_results else 'configured'}")
            
            return f"Applied EQ preset '{preset_type}' ({preset['description']}) to bands: {', '.join(results)}"
            
        elif action == "apply_device_preset":
            preset_name = params.get("preset_name")
            if preset_name is None:
                return "Error: preset_name is required for apply_device_preset action"
            
            if preset_name not in DEVICE_PRESETS:
                available_presets = list(DEVICE_PRESETS.keys())
                return f"Device preset '{preset_name}' not found. Available presets: {', '.join(available_presets)}"
            
            preset = DEVICE_PRESETS[preset_name]
            results = []
            
            for param_config in preset["parameters"]:
                try:
                    # Handle different parameter types and names
                    if "name" in param_config:
                        param_name = param_config["name"]
                    elif "type" in param_config:
                        # Map common parameter types to actual parameter names
                        param_type = param_config["type"]
                        param_name = param_type.capitalize()  # Basic mapping
                    else:
                        continue
                    
                    # Set the parameter value - require explicit value to avoid configuration errors
                    if "value" not in param_config:
                        results.append(f"Error: Missing 'value' field for parameter {param_config}")
                        continue
                    value = param_config["value"]
                    result = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": param_name,
                        "value": value
                    })
                    
                    if "parameter_name" in result:
                        results.append(f"Set {result['parameter_name']} to {result['value']}")
                    else:
                        results.append(f"Failed to set {param_name}: {result.get('message', 'Unknown error')}")
                        
                except Exception as e:
                    results.append(f"Error setting {param_config}: {str(e)}")
            
            return f"Applied device preset '{preset_name}': {'; '.join(results)}"
            
        elif action == "set_global":
            scale = params.get("scale")
            mode = params.get("mode")
            oversampling = params.get("oversampling")
            
            results = []
            
            # Set scale if provided
            if scale is not None:
                normalized_scale = (scale - 0.5) / 1.5
                normalized_scale = max(0.0, min(1.0, normalized_scale))
                
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": "Scale",
                    "value": normalized_scale
                })
                results.append(f"scale: {scale}")
            
            # Set mode if provided
            if mode is not None:
                mode_map = {"stereo": 0, "l/r": 1, "m/s": 2}
                
                if isinstance(mode, str):
                    mode_lower = mode.lower()
                    if mode_lower in mode_map:
                        mode_value = mode_map[mode_lower] / 2.0
                    else:
                        return f"Error: Unknown mode '{mode}'. Available modes: {', '.join(mode_map.keys())}"
                else:
                    mode_value = mode / 2.0
                
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": "Mode",
                    "value": mode_value
                })
                results.append(f"mode: {mode}")
            
            # Set oversampling if provided
            if oversampling is not None:
                oversampling_value = 1.0 if oversampling else 0.0
                result = ableton.send_command("set_device_parameter", {
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter_name": "Oversampling",
                    "value": oversampling_value
                })
                results.append(f"oversampling: {oversampling}")
            
            return f"Set global EQ parameters: {', '.join(results)}"
            
        elif action == "get_available_presets":
            eq_presets = EQ_PRESETS
            
            return json.dumps({
                "eq_presets": list(eq_presets.keys()),
                "eq_preset_descriptions": {name: preset["description"] for name, preset in eq_presets.items()},
                "device_presets": list(DEVICE_PRESETS.keys()),
                "device_preset_descriptions": {name: preset["description"] for name, preset in DEVICE_PRESETS.items()}
            }, indent=2)
            
        elif action == "set_band_musical":
            # This is an alias for set_band that explicitly uses musical units
            # All parameters are expected in musical units (Hz, dB, Q factor, filter type name)
            band_index = params.get("band_index")
            frequency = params.get("frequency")
            gain = params.get("gain")
            q = params.get("q")
            filter_type = params.get("filter_type")
            
            if band_index is None:
                return "Error: band_index is required for set_band_musical action"
            if band_index < 0 or band_index > 7:
                return "Error: Band index must be between 0 and 7"
            
            results = []
            
            # Set frequency if provided (expects Hz)
            if frequency is not None:
                freq_param_name = f"{band_index + 1} Frequency A"
                try:
                    normalized_freq = musical_to_normalized("EQ Eight", freq_param_name, frequency)
                    result = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": freq_param_name,
                        "value": normalized_freq
                    })
                    results.append(f"frequency: {format_musical_value(frequency, ParameterUnit.HZ)}")
                except (ParameterConversionError, ParameterValidationError) as e:
                    results.append(f"frequency error: {str(e)}")
            
            # Set gain if provided (expects dB)
            if gain is not None:
                gain_param_name = f"{band_index + 1} Gain A"
                try:
                    normalized_gain = musical_to_normalized("EQ Eight", gain_param_name, gain)
                    result = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": gain_param_name,
                        "value": normalized_gain
                    })
                    results.append(f"gain: {format_musical_value(gain, ParameterUnit.DB)}")
                except (ParameterConversionError, ParameterValidationError) as e:
                    results.append(f"gain error: {str(e)}")
            
            # Set Q if provided (expects Q factor)
            if q is not None:
                q_param_name = f"{band_index + 1} Resonance A"
                try:
                    normalized_q = musical_to_normalized("EQ Eight", q_param_name, q)
                    result = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": q_param_name,
                        "value": normalized_q
                    })
                    results.append(f"Q: {q:.2f}")
                except (ParameterConversionError, ParameterValidationError) as e:
                    results.append(f"Q error: {str(e)}")
            
            # Set filter type if provided (expects type name)
            if filter_type is not None:
                type_param_name = f"{band_index + 1} Filter Type A"
                try:
                    normalized_type = musical_to_normalized("EQ Eight", type_param_name, filter_type)
                    ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": type_param_name,
                        "value": normalized_type
                    })
                    results.append(f"type: {filter_type}")
                except (ParameterConversionError, ParameterValidationError) as e:
                    results.append(f"filter type error: {str(e)}")
            
            if results:
                return f"Set EQ band {band_index + 1} parameters: {', '.join(results)}"
            else:
                return "Error: At least one parameter (frequency, gain, q, filter_type) must be provided"
        
        else:
            return f"Error: Unknown action '{action}'. Available actions: set_band, set_global, apply_preset, apply_device_preset, get_available_presets, set_band_musical"
            
    except Exception as e:
        logger.error(f"Error in eq_control: {str(e)}")
        return f"Error in eq_control: {str(e)}"