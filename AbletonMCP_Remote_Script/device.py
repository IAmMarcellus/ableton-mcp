# Device-related functionality for AbletonMCP Remote Script
import traceback
from .utils import get_track_by_index


class DeviceMixin:
    """Mixin class containing device-related methods for AbletonMCP"""
    
    def _get_device_type(self, device):
        """Get the type of a device"""
        if device.class_name == "PluginDevice":
            return "plugin"
        elif device.class_name == "InstrumentGroupDevice":
            return "instrument_rack"
        elif device.class_name == "DrumGroupDevice":
            return "drum_rack"
        elif device.can_have_drum_pads:
            return "drum_device"
        elif device.can_have_chains:
            return "rack"
        else:
            return "device"
    
    def _get_device_parameters(self, track_index, device_index):
        """Get all parameters for a device"""
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)
            
            if device_index < 0 or device_index >= len(track.devices):
                raise IndexError("Device index out of range")
            
            device = track.devices[device_index]
            
            # Get all parameters for the device
            parameters = []
            for param_index, param in enumerate(device.parameters):
                # Skip parameters that are not automatable or are just for display
                if not param.is_enabled or param.is_quantized and len(param.value_items) <= 1:
                    continue
                
                param_info = {
                    "index": param_index,
                    "name": param.name,
                    "value": param.value,
                    "min": param.min,
                    "max": param.max,
                }
                
                # Add value items for quantized parameters (e.g., filter types)
                if param.is_quantized and len(param.value_items) > 1:
                    param_info["value_items"] = [str(item) for item in param.value_items]
                    param_info["value_item_index"] = int(param.value)
                    param_info["value_item"] = str(param.value_items[int(param.value)])
                
                parameters.append(param_info)
            
            return {
                "device_name": device.name,
                "device_class": device.class_name,
                "device_type": self._get_device_type(device),
                "parameters": parameters
            }
        except Exception as e:
            self.log_message("Error getting device parameters: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _set_device_parameter(self, track_index, device_index, parameter_name=None, parameter_index=None, value=None):
        """Set a device parameter by name or index"""
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)
            
            if device_index < 0 or device_index >= len(track.devices):
                raise IndexError("Device index out of range")
            
            device = track.devices[device_index]
            
            # Find the parameter by name or index
            parameter = None
            if parameter_name is not None:
                # Find parameter by name
                for param in device.parameters:
                    if param.name == parameter_name:
                        parameter = param
                        break
                
                if parameter is None:
                    raise ValueError(f"Parameter '{parameter_name}' not found in device '{device.name}'")
            
            elif parameter_index is not None:
                # Find parameter by index
                if parameter_index < 0 or parameter_index >= len(device.parameters):
                    raise IndexError("Parameter index out of range")
                
                parameter = device.parameters[parameter_index]
            
            else:
                raise ValueError("Either parameter_name or parameter_index must be provided")
            
            # Check if the parameter is enabled
            if not parameter.is_enabled:
                raise ValueError(f"Parameter '{parameter.name}' is not enabled")
            
            # Set the parameter value
            if value is None:
                raise ValueError("Value must be provided")
            
            # Handle quantized parameters (e.g., filter types)
            if parameter.is_quantized and len(parameter.value_items) > 1:
                # If value is a string, find the matching value item
                if isinstance(value, str):
                    value_index = None
                    for i, item in enumerate(parameter.value_items):
                        if str(item).lower() == value.lower():
                            value_index = i
                            break
                    
                    if value_index is None:
                        raise ValueError(f"Value '{value}' not found in parameter value items")
                
                    value = value_index
            
                # Ensure value is an integer for quantized parameters
                value = int(value)
                
                # Check if value is in range
                if value < 0 or value >= len(parameter.value_items):
                    raise ValueError(f"Value index {value} out of range for parameter '{parameter.name}'")
            else:
                # For continuous parameters, ensure value is numeric and within range
                try:
                    # Convert string values to float for continuous parameters
                    value = float(value)
                except (ValueError, TypeError):
                    raise ValueError(f"Value '{value}' cannot be converted to a number for parameter '{parameter.name}'")
                
                # Check if value is within range
                if value < parameter.min or value > parameter.max:
                    raise ValueError(f"Value {value} out of range for parameter '{parameter.name}' (min: {parameter.min}, max: {parameter.max})")
            
            # Set the parameter value
            parameter.value = value
            
            return {
                "device_name": device.name,
                "parameter_name": parameter.name,
                "parameter_index": list(device.parameters).index(parameter),
                "value": parameter.value,
                "min": parameter.min,
                "max": parameter.max
            }
        except Exception as e:
            self.log_message("Error setting device parameter: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _set_eq_band(self, track_index, device_index, band_index, frequency=None, gain=None, q=None, filter_type=None):
        """Set parameters for a specific band in an EQ Eight device"""
        try:
            # Get the track and device
            track = get_track_by_index(self._song, track_index)
            
            if device_index < 0 or device_index >= len(track.devices):
                raise IndexError("Device index out of range")
            
            device = track.devices[device_index]
            
            # Verify this is an EQ Eight device
            if "EQ Eight" not in device.name:
                raise ValueError(f"Device at index {device_index} is not an EQ Eight device")
            
            # EQ Eight has 8 bands (0-7)
            if band_index < 0 or band_index > 7:
                raise ValueError("Band index must be between 0 and 7")
            
            # Convert band_index (0-7) to the actual band number (1-8)
            band_number = band_index + 1
            
            # Set parameters as requested
            results = {}
            
            # Set frequency if provided
            if frequency is not None:
                freq_param_name = f"{band_number} Frequency A"
                freq_param = None
                
                # Find the frequency parameter
                for param in device.parameters:
                    if param.name == freq_param_name:
                        freq_param = param
                        break
                
                if freq_param:
                    # Convert Hz to normalized value (log scale)
                    import math
                    min_freq = 20.0
                    max_freq = 20000.0
                    frequency = max(min_freq, min(frequency, max_freq))
                    normalized_freq = math.log(frequency / min_freq) / math.log(max_freq / min_freq)
                    
                    freq_param.value = normalized_freq
                    results["frequency"] = frequency
            
            # Set gain if provided
            if gain is not None:
                gain_param_name = f"{band_number} Gain A"
                gain_param = None
                
                # Find the gain parameter
                for param in device.parameters:
                    if param.name == gain_param_name:
                        gain_param = param
                        break
                
                if gain_param:
                    # Convert dB to normalized value (-12dB to +12dB range)
                    normalized_gain = (gain + 12.0) / 24.0
                    normalized_gain = max(0.0, min(1.0, normalized_gain))
                    
                    gain_param.value = normalized_gain
                    results["gain"] = gain
            
            # Set Q if provided
            if q is not None:
                q_param_name = f"{band_number} Resonance A"
                q_param = None
                
                # Find the Q parameter
                for param in device.parameters:
                    if param.name == q_param_name:
                        q_param = param
                        break
                
                if q_param:
                    # Q factor is typically 0.1 to 10, normalize to 0-1
                    normalized_q = (q - 0.1) / 9.9
                    normalized_q = max(0.0, min(1.0, normalized_q))
                    
                    q_param.value = normalized_q
                    results["q"] = q
            
            # Set filter type if provided
            if filter_type is not None:
                type_param_name = f"{band_number} Filter Type A"
                type_param = None
                
                # Find the filter type parameter
                for param in device.parameters:
                    if param.name == type_param_name:
                        type_param = param
                        break
                
                if type_param:
                    # Map filter type names to values
                    filter_types = {
                        "low_cut": 0, "high_cut": 1, "low_shelf": 2, "high_shelf": 3,
                        "bell": 4, "notch": 5, "flat": 6
                    }
                    
                    if isinstance(filter_type, str):
                        filter_type_lower = filter_type.lower()
                        if filter_type_lower in filter_types:
                            type_value = filter_types[filter_type_lower]
                        else:
                            raise ValueError(f"Unknown filter type '{filter_type}'. Available types: {', '.join(filter_types.keys())}")
                    else:
                        type_value = filter_type
                    
                    type_param.value = type_value
                    results["filter_type"] = filter_type
            
            return {
                "band_index": band_index,
                "band_number": band_number,
                "results": results
            }
        except Exception as e:
            self.log_message("Error setting EQ band: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _set_eq_global(self, track_index, device_index, scale=None, mode=None, oversampling=None):
        """Set global parameters for an EQ Eight device"""
        try:
            # Get the track and device
            track = get_track_by_index(self._song, track_index)
            
            if device_index < 0 or device_index >= len(track.devices):
                raise IndexError("Device index out of range")
            
            device = track.devices[device_index]
            
            # Verify this is an EQ Eight device
            if "EQ Eight" not in device.name:
                raise ValueError(f"Device at index {device_index} is not an EQ Eight device")
            
            results = {}
            
            # Set scale if provided
            if scale is not None:
                scale_param = None
                for param in device.parameters:
                    if param.name == "Scale":
                        scale_param = param
                        break
                
                if scale_param:
                    # Scale is typically 0.5 to 2.0, normalize accordingly
                    normalized_scale = (scale - 0.5) / 1.5
                    normalized_scale = max(0.0, min(1.0, normalized_scale))
                    
                    scale_param.value = normalized_scale
                    results["scale"] = scale
            
            # Set mode if provided
            if mode is not None:
                mode_param = None
                for param in device.parameters:
                    if param.name == "Mode":
                        mode_param = param
                        break
                
                if mode_param:
                    mode_map = {"stereo": 0, "l/r": 1, "m/s": 2}
                    
                    if isinstance(mode, str):
                        mode_lower = mode.lower()
                        if mode_lower in mode_map:
                            mode_value = mode_map[mode_lower]
                        else:
                            raise ValueError(f"Unknown mode '{mode}'. Available modes: {', '.join(mode_map.keys())}")
                    else:
                        mode_value = mode
                    
                    mode_param.value = mode_value
                    results["mode"] = mode
            
            # Set oversampling if provided
            if oversampling is not None:
                oversample_param = None
                for param in device.parameters:
                    if param.name == "Oversampling":
                        oversample_param = param
                        break
                
                if oversample_param:
                    oversample_value = 1 if oversampling else 0
                    oversample_param.value = oversample_value
                    results["oversampling"] = oversampling
            
            return {
                "results": results
            }
        except Exception as e:
            self.log_message("Error setting EQ global parameters: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _apply_eq_preset(self, track_index, device_index, preset_type):
        """Apply a preset to an EQ Eight device"""
        try:
            # Get the track and device
            track = get_track_by_index(self._song, track_index)
            
            if device_index < 0 or device_index >= len(track.devices):
                raise IndexError("Device index out of range")
            
            device = track.devices[device_index]
            
            # Verify this is an EQ Eight device
            if "EQ Eight" not in device.name:
                raise ValueError(f"Device at index {device_index} is not an EQ Eight device")
            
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
                raise ValueError(f"EQ preset '{preset_type}' not found. Available presets: {', '.join(available_presets)}")
            
            preset = eq_presets[preset_type]
            results = []
            
            for band_config in preset["bands"]:
                band_result = self._set_eq_band(
                    track_index, device_index, band_config["band"],
                    frequency=band_config.get("frequency"),
                    gain=band_config.get("gain"),
                    q=band_config.get("q"),
                    filter_type=band_config.get("type")
                )
                results.append(f"Band {band_config['band'] + 1}")
            
            return {
                "preset_type": preset_type,
                "description": preset["description"],
                "bands_modified": results
            }
        except Exception as e:
            self.log_message("Error applying EQ preset: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _remove_device(self, track_index, device_index):
        """Remove a device from a track"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            if device_index < 0 or device_index >= len(track.devices):
                raise IndexError("Device index out of range")
            
            device = track.devices[device_index]
            device_name = device.name
            device_class = device.class_name
            
            # Delete the device
            track.delete_device(device_index)
            
            return {
                "removed_device": device_name,
                "device_class": device_class,
                "track_index": track_index,
                "device_index": device_index,
                "remaining_devices": len(track.devices)
            }
        except Exception as e:
            self.log_message("Error removing device: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _clear_track_devices(self, track_index):
        """Remove all devices from a track"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            removed_devices = []
            device_count = len(track.devices)
            
            # Store device info before removal
            for device in track.devices:
                removed_devices.append({
                    "name": device.name,
                    "class": device.class_name
                })
            
            # Remove all devices (iterate backwards to avoid index issues)
            for i in range(device_count - 1, -1, -1):
                track.delete_device(i)
            
            return {
                "track_index": track_index,
                "removed_devices": removed_devices,
                "devices_removed_count": device_count,
                "remaining_devices": len(track.devices)
            }
        except Exception as e:
            self.log_message("Error clearing track devices: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _move_device(self, track_index, from_index, to_index):
        """Move a device to a different position in the device chain"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            if from_index < 0 or from_index >= len(track.devices):
                raise IndexError("Source device index out of range")
            
            if to_index < 0 or to_index >= len(track.devices):
                raise IndexError("Target device index out of range")
            
            if from_index == to_index:
                raise ValueError("Source and target indices cannot be the same")
            
            device = track.devices[from_index]
            device_name = device.name
            
            # Move the device
            # Note: Ableton Live API doesn't have a direct move method,
            # so we need to use the available methods
            if hasattr(track, 'move_device'):
                track.move_device(from_index, to_index)
            else:
                # Fallback: This might not be available in all Live versions
                # We'll document this limitation
                raise NotImplementedError("Device moving not supported in this Live version")
            
            return {
                "device_name": device_name,
                "track_index": track_index,
                "from_index": from_index,
                "to_index": to_index,
                "total_devices": len(track.devices)
            }
        except Exception as e:
            self.log_message("Error moving device: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _get_device_chain(self, track_index):
        """Get comprehensive information about all devices on a track"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            devices = []
            for i, device in enumerate(track.devices):
                device_info = {
                    "index": i,
                    "name": device.name,
                    "class_name": device.class_name,
                    "type": self._get_device_type(device),
                    "is_enabled": device.is_enabled if hasattr(device, 'is_enabled') else True,
                    "parameter_count": len(device.parameters),
                    "can_have_chains": device.can_have_chains if hasattr(device, 'can_have_chains') else False,
                    "can_have_drum_pads": device.can_have_drum_pads if hasattr(device, 'can_have_drum_pads') else False
                }
                
                # Add preset information if available
                if hasattr(device, 'presets') and device.presets:
                    device_info["preset_count"] = len(device.presets)
                    if hasattr(device, 'selected_preset_index'):
                        device_info["selected_preset_index"] = device.selected_preset_index
                
                devices.append(device_info)
            
            return {
                "track_index": track_index,
                "device_count": len(devices),
                "devices": devices
            }
        except Exception as e:
            self.log_message("Error getting device chain: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _replace_device(self, track_index, device_index, new_device_uri):
        """Replace a device with another device"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            if device_index < 0 or device_index >= len(track.devices):
                raise IndexError("Device index out of range")
            
            old_device = track.devices[device_index]
            old_device_name = old_device.name
            old_device_class = old_device.class_name
            
            # Store the position for insertion
            target_position = device_index
            
            # Remove the old device
            track.delete_device(device_index)
            
            # Load the new device at the same position
            # Note: This requires browser functionality integration
            # For now, we'll provide the framework
            
            return {
                "track_index": track_index,
                "replaced_device": {
                    "name": old_device_name,
                    "class": old_device_class
                },
                "target_position": target_position,
                "new_device_uri": new_device_uri,
                "status": "Device removed, new device loading requires browser integration"
            }
            
        except Exception as e:
            self.log_message("Error replacing device: " + str(e))
            self.log_message(traceback.format_exc())
            raise
