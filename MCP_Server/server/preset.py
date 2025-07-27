# Preset and EQ functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional, Union
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def apply_device_preset(ctx: Context, track_index: int, device_index: int, preset_name: str) -> str:
    """
    Apply a preset configuration to a device with common parameter combinations.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_index: The index of the device on the track
    - preset_name: Name of the preset ('warm_reverb', 'short_delay', 'low_pass_filter', etc.)
    """
    try:
        ableton = get_ableton_connection()
        
        # Define preset configurations
        presets = {
            # Reverb presets
            'warm_reverb': {
                'description': 'Warm, medium-sized reverb',
                'parameters': [
                    {'type': 'reverb', 'value': 0.4},
                    {'name': 'Room Size', 'value': 0.6},
                    {'name': 'Damping', 'value': 0.3}
                ]
            },
            'hall_reverb': {
                'description': 'Large hall reverb',
                'parameters': [
                    {'type': 'reverb', 'value': 0.6},
                    {'name': 'Room Size', 'value': 0.9},
                    {'name': 'Damping', 'value': 0.2}
                ]
            },
            'plate_reverb': {
                'description': 'Classic plate reverb',
                'parameters': [
                    {'type': 'reverb', 'value': 0.5},
                    {'name': 'Room Size', 'value': 0.4},
                    {'name': 'Damping', 'value': 0.7}
                ]
            },
            
            # Delay presets
            'short_delay': {
                'description': 'Short slapback delay',
                'parameters': [
                    {'type': 'delay', 'value': 0.3},
                    {'name': 'Time', 'value': 0.1},  # ~100ms
                    {'name': 'Feedback', 'value': 0.2}
                ]
            },
            'echo_delay': {
                'description': 'Medium echo delay',
                'parameters': [
                    {'type': 'delay', 'value': 0.4},
                    {'name': 'Time', 'value': 0.25},  # ~250ms
                    {'name': 'Feedback', 'value': 0.4}
                ]
            },
            'long_delay': {
                'description': 'Long atmospheric delay',
                'parameters': [
                    {'type': 'delay', 'value': 0.5},
                    {'name': 'Time', 'value': 0.5},  # ~500ms
                    {'name': 'Feedback', 'value': 0.6}
                ]
            },
            
            # Filter presets
            'low_pass_filter': {
                'description': 'Warm low-pass filter',
                'parameters': [
                    {'type': 'cutoff', 'value': 0.6},  # ~2kHz
                    {'type': 'resonance', 'value': 0.3}
                ]
            },
            'high_pass_filter': {
                'description': 'Clean high-pass filter',
                'parameters': [
                    {'type': 'cutoff', 'value': 0.2},  # ~200Hz
                    {'type': 'resonance', 'value': 0.1}
                ]
            },
            'resonant_filter': {
                'description': 'High resonance filter sweep',
                'parameters': [
                    {'type': 'cutoff', 'value': 0.5},
                    {'type': 'resonance', 'value': 0.8}
                ]
            },
            
            # Compressor presets
            'vocal_compressor': {
                'description': 'Gentle vocal compression',
                'parameters': [
                    {'name': 'Ratio', 'value': 0.3},  # 3:1
                    {'name': 'Threshold', 'value': 0.7},
                    {'name': 'Attack', 'value': 0.2},
                    {'name': 'Release', 'value': 0.4}
                ]
            },
            'drum_compressor': {
                'description': 'Punchy drum compression',
                'parameters': [
                    {'name': 'Ratio', 'value': 0.6},  # 6:1
                    {'name': 'Threshold', 'value': 0.5},
                    {'name': 'Attack', 'value': 0.1},
                    {'name': 'Release', 'value': 0.2}
                ]
            }
        }
        
        if preset_name not in presets:
            available_presets = list(presets.keys())
            return f"Preset '{preset_name}' not found. Available presets: {', '.join(available_presets)}"
        
        preset = presets[preset_name]
        
        # Get device info to find matching parameters
        device_info = ableton.send_command("get_device_parameters", {
            "track_index": track_index,
            "device_index": device_index
        })
        
        if "error" in device_info:
            return f"Error getting device info: {device_info['error']}"
        
        results = []
        for param_config in preset['parameters']:
            if 'type' in param_config:
                # Find parameter by type
                param_type = param_config['type']
                matching_params = []
                for param in device_info.get("parameters", []):
                    if param_type.lower() in param["name"].lower():
                        matching_params.append(param)
                
                if matching_params:
                    target_param = matching_params[0]
                    result = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": target_param["name"],
                        "value": param_config['value']
                    })
                    results.append(f"Set {target_param['name']} to {param_config['value']}")
            elif 'name' in param_config:
                # Find parameter by exact name match
                param_name = param_config['name']
                matching_params = []
                for param in device_info.get("parameters", []):
                    if param_name.lower() in param["name"].lower():
                        matching_params.append(param)
                
                if matching_params:
                    target_param = matching_params[0]
                    result = ableton.send_command("set_device_parameter", {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": target_param["name"],
                        "value": param_config['value']
                    })
                    results.append(f"Set {target_param['name']} to {param_config['value']}")
        
        if results:
            return f"Applied preset '{preset_name}' ({preset['description']}): {'; '.join(results)}"
        else:
            return f"Could not apply preset '{preset_name}' - no matching parameters found"
    except Exception as e:
        logger.error(f"Error applying device preset: {str(e)}")
        return f"Error applying device preset: {str(e)}"

@mcp.tool()
def get_available_presets(ctx: Context) -> Dict[str, Any]:
    """
    Get a list of all available device presets with descriptions.
    
    Returns:
    - Dictionary with preset categories and descriptions
    """
    try:
        presets = {
            "reverb": {
                "warm_reverb": "Warm, medium-sized reverb",
                "hall_reverb": "Large hall reverb",
                "plate_reverb": "Classic plate reverb"
            },
            "delay": {
                "short_delay": "Short slapback delay",
                "echo_delay": "Medium echo delay",
                "long_delay": "Long atmospheric delay"
            },
            "filter": {
                "low_pass_filter": "Warm low-pass filter",
                "high_pass_filter": "Clean high-pass filter",
                "resonant_filter": "High resonance filter sweep"
            },
            "compressor": {
                "vocal_compressor": "Gentle vocal compression",
                "drum_compressor": "Punchy drum compression"
            }
        }
        
        return {
            "categories": presets,
            "total_presets": sum(len(category) for category in presets.values()),
            "usage": "Use apply_device_preset with any of these preset names"
        }
    except Exception as e:
        logger.error(f"Error getting available presets: {str(e)}")
        return {"error": f"Error getting available presets: {str(e)}"}

@mcp.tool()
def set_eq_band(ctx: Context, track_index: int, device_index: int, band_index: int,
                frequency: Optional[float] = None, gain: Optional[float] = None,
                q: Optional[float] = None, filter_type: Optional[Union[int, str]] = None) -> str:
    """
    Set parameters for a specific band in an EQ Eight device.
    
    Parameters:
    - track_index: The index of the track containing the EQ Eight
    - device_index: The index of the EQ Eight device on the track
    - band_index: The index of the band to modify (0-7)
    - frequency: The frequency value to set (Hz)
    - gain: The gain value to set (dB)
    - q: The Q factor to set
    - filter_type: The filter type to set (either index or name)
    
    Returns:
    - String with the result of the operation
    """
    try:
        ableton = get_ableton_connection()
        
        # First, verify that this is an EQ Eight device
        device_info = ableton.send_command("get_device_parameters", {
            "track_index": track_index,
            "device_index": device_index
        })
        
        if "device_name" not in device_info or "EQ Eight" not in device_info["device_name"]:
            return f"Error: Device at index {device_index} is not an EQ Eight device"
        
        if band_index < 0 or band_index > 7:
            return "Error: Band index must be between 0 and 7"
        
        results = []
        
        # Set frequency if provided
        if frequency is not None:
            freq_param_name = f"{band_index + 1} Frequency A"
            # Convert Hz to normalized value (log scale)
            import math
            min_freq = 20.0
            max_freq = 20000.0
            frequency = max(min_freq, min(frequency, max_freq))
            normalized_freq = math.log(frequency / min_freq) / math.log(max_freq / min_freq)
            
            result = ableton.send_command("set_device_parameter", {
                "track_index": track_index,
                "device_index": device_index,
                "parameter_name": freq_param_name,
                "value": normalized_freq
            })
            results.append(f"frequency: {frequency}Hz")
        
        # Set gain if provided
        if gain is not None:
            gain_param_name = f"{band_index + 1} Gain A"
            # Convert dB to normalized value (-12dB to +12dB range)
            normalized_gain = (gain + 12.0) / 24.0
            normalized_gain = max(0.0, min(1.0, normalized_gain))
            
            result = ableton.send_command("set_device_parameter", {
                "track_index": track_index,
                "device_index": device_index,
                "parameter_name": gain_param_name,
                "value": normalized_gain
            })
            results.append(f"gain: {gain}dB")
        
        # Set Q if provided
        if q is not None:
            q_param_name = f"{band_index + 1} Resonance A"
            # Q factor is typically 0.1 to 10, normalize to 0-1
            normalized_q = (q - 0.1) / 9.9
            normalized_q = max(0.0, min(1.0, normalized_q))
            
            result = ableton.send_command("set_device_parameter", {
                "track_index": track_index,
                "device_index": device_index,
                "parameter_name": q_param_name,
                "value": normalized_q
            })
            results.append(f"Q: {q}")
        
        # Set filter type if provided
        if filter_type is not None:
            type_param_name = f"{band_index + 1} Filter Type A"
            
            # Map filter type names to values
            filter_types = {
                "low_cut": 0, "high_cut": 1, "low_shelf": 2, "high_shelf": 3,
                "bell": 4, "notch": 5, "flat": 6
            }
            
            if isinstance(filter_type, str):
                filter_type_lower = filter_type.lower()
                if filter_type_lower in filter_types:
                    type_value = filter_types[filter_type_lower] / 6.0  # Normalize to 0-1
                else:
                    return f"Error: Unknown filter type '{filter_type}'. Available types: {', '.join(filter_types.keys())}"
            else:
                type_value = filter_type / 6.0  # Assume it's an index
            
            result = ableton.send_command("set_device_parameter", {
                "track_index": track_index,
                "device_index": device_index,
                "parameter_name": type_param_name,
                "value": type_value
            })
            results.append(f"type: {filter_type}")
        
        if results:
            return f"Set EQ band {band_index + 1}: {', '.join(results)}"
        else:
            return "No parameters were provided to set"
    except Exception as e:
        logger.error(f"Error setting EQ band: {str(e)}")
        return f"Error setting EQ band: {str(e)}"

@mcp.tool()
def set_eq_global(ctx: Context, track_index: int, device_index: int,
                 scale: Optional[float] = None, mode: Optional[Union[int, str]] = None,
                 oversampling: Optional[bool] = None) -> str:
    """
    Set global parameters for an EQ Eight device.
    
    Parameters:
    - track_index: The index of the track containing the EQ Eight
    - device_index: The index of the EQ Eight device on the track
    - scale: The scale value to set (0.5 = 50%, 1.0 = 100%, 2.0 = 200%, etc.)
    - mode: The mode to set (either index or name: "Stereo" or "L/R" or "M/S")
    - oversampling: Whether to enable oversampling (true/false)
    
    Returns:
    - String with the result of the operation
    """
    try:
        ableton = get_ableton_connection()
        
        # First, verify that this is an EQ Eight device
        device_info = ableton.send_command("get_device_parameters", {
            "track_index": track_index,
            "device_index": device_index
        })
        
        if "device_name" not in device_info or "EQ Eight" not in device_info["device_name"]:
            return f"Error: Device at index {device_index} is not an EQ Eight device"
        
        results = []
        
        # Set scale if provided
        if scale is not None:
            # Scale is typically 0.5 to 2.0, normalize accordingly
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
                    mode_value = mode_map[mode_lower] / 2.0  # Normalize to 0-1
                else:
                    return f"Error: Unknown mode '{mode}'. Available modes: {', '.join(mode_map.keys())}"
            else:
                mode_value = mode / 2.0  # Assume it's an index
            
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
    except Exception as e:
        logger.error(f"Error setting EQ global parameters: {str(e)}")
        return f"Error setting EQ global parameters: {str(e)}"

@mcp.tool()
def apply_eq_preset(ctx: Context, track_index: int, device_index: int, preset_type: str) -> str:
    """
    Apply a preset to an EQ Eight device.
    
    Parameters:
    - track_index: The index of the track containing the EQ Eight
    - device_index: The index of the EQ Eight device on the track
    - preset_type: The type of preset to apply ("low_cut", "high_cut", "low_shelf", "high_shelf", "bell", "notch", "flat")
    
    Returns:
    - String with the result of the operation
    """
    try:
        ableton = get_ableton_connection()
        
        # First, verify that this is an EQ Eight device
        device_info = ableton.send_command("get_device_parameters", {
            "track_index": track_index,
            "device_index": device_index
        })
        
        if "device_name" not in device_info or "EQ Eight" not in device_info["device_name"]:
            return f"Error: Device at index {device_index} is not an EQ Eight device"
        
        # Define EQ presets
        eq_presets = {
            "low_cut": {
                "description": "High-pass filter to remove low frequencies",
                "bands": [
                    {"band": 0, "frequency": 80, "gain": 0, "q": 0.7, "type": "low_cut"}
                ]
            },
            "high_cut": {
                "description": "Low-pass filter to remove high frequencies",
                "bands": [
                    {"band": 7, "frequency": 8000, "gain": 0, "q": 0.7, "type": "high_cut"}
                ]
            },
            "low_shelf": {
                "description": "Boost/cut low frequencies with shelf",
                "bands": [
                    {"band": 1, "frequency": 200, "gain": 3, "q": 0.7, "type": "low_shelf"}
                ]
            },
            "high_shelf": {
                "description": "Boost/cut high frequencies with shelf",
                "bands": [
                    {"band": 6, "frequency": 5000, "gain": 2, "q": 0.7, "type": "high_shelf"}
                ]
            },
            "bell": {
                "description": "Bell curve EQ for mid frequencies",
                "bands": [
                    {"band": 3, "frequency": 1000, "gain": 3, "q": 1.0, "type": "bell"}
                ]
            },
            "notch": {
                "description": "Notch filter to remove specific frequency",
                "bands": [
                    {"band": 4, "frequency": 2000, "gain": -12, "q": 5.0, "type": "notch"}
                ]
            },
            "flat": {
                "description": "Reset all bands to flat response",
                "bands": [
                    {"band": i, "frequency": 1000, "gain": 0, "q": 0.7, "type": "flat"}
                    for i in range(8)
                ]
            }
        }
        
        if preset_type not in eq_presets:
            available_presets = list(eq_presets.keys())
            return f"EQ preset '{preset_type}' not found. Available presets: {', '.join(available_presets)}"
        
        preset = eq_presets[preset_type]
        results = []
        
        for band_config in preset["bands"]:
            band_index = band_config["band"]
            
            # Apply the band configuration
            band_result = set_eq_band(
                ctx, track_index, device_index, band_index,
                frequency=band_config.get("frequency"),
                gain=band_config.get("gain"),
                q=band_config.get("q"),
                filter_type=band_config.get("type")
            )
            results.append(f"Band {band_index + 1}")
        
        return f"Applied EQ preset '{preset_type}' ({preset['description']}) to bands: {', '.join(results)}"
    except Exception as e:
        logger.error(f"Error applying EQ preset: {str(e)}")
        return f"Error applying EQ preset: {str(e)}"
