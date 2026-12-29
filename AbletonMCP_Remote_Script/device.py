# Device-related functionality for AbletonMCP Remote Script
import traceback
from typing import Dict, List, Optional, Union

from .host import LiveHost, LiveObject, Payload
from .utils import get_track_by_index


class DeviceMixin(LiveHost):
    """Mixin class containing device-related methods for AbletonMCP"""

    def _get_device_type(self, device: LiveObject) -> str:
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

    def _get_track_device(self, track_index: int, device_index: int) -> LiveObject:
        track = get_track_by_index(self._song, track_index)

        if device_index < 0 or device_index >= len(track.devices):
            raise IndexError("Device index out of range")

        return track.devices[device_index]

    def _plugin_presets_supported(self, device: LiveObject) -> bool:
        return (
            getattr(device, "class_name", None) == "PluginDevice"
            and hasattr(device, "presets")
            and hasattr(device, "selected_preset_index")
        )

    @staticmethod
    def _selected_preset_index(device: LiveObject) -> int:
        """Read the host's actual selection as a serializable Python index."""
        return int(device.selected_preset_index)

    def _get_plugin_presets(self, track_index: int, device_index: int) -> Payload:
        """Get host-exposed presets for a plugin device."""
        try:
            device = self._get_track_device(track_index, device_index)
            supports_plugin_presets = self._plugin_presets_supported(device)
            presets: List[str] = []
            selected_index = None
            selected_name = None

            if supports_plugin_presets:
                presets = [str(preset) for preset in list(device.presets)]
                selected_index = self._selected_preset_index(device)
                if 0 <= selected_index < len(presets):
                    selected_name = presets[selected_index]

            return {
                "status": "ok",
                "device_name": device.name,
                "device_class": device.class_name,
                "device_type": self._get_device_type(device),
                "supports_plugin_presets": supports_plugin_presets,
                "selected_preset_index": selected_index,
                "selected_preset_name": selected_name,
                "total_presets": len(presets),
                "presets": [{"index": index, "name": name} for index, name in enumerate(presets)],
            }
        except Exception as e:
            self.log_message("Error getting plugin presets: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _select_plugin_preset(
        self,
        track_index: int,
        device_index: int,
        preset_index: Optional[Union[str, int]] = None,
        preset_name: Optional[str] = None,
    ) -> Payload:
        """Select a host-exposed plugin preset by index or name."""
        try:
            device = self._get_track_device(track_index, device_index)
            if not self._plugin_presets_supported(device):
                return {
                    "status": "unsupported",
                    "device_name": device.name,
                    "device_class": device.class_name,
                    "device_type": self._get_device_type(device),
                    "supports_plugin_presets": False,
                    "message": "Device does not expose host plugin presets.",
                }

            presets = [str(preset) for preset in list(device.presets)]
            if preset_index is None and preset_name is None:
                raise ValueError("Either preset_index or preset_name must be provided")

            target_index = None
            if preset_index is not None:
                target_index = int(preset_index)
                if target_index < 0 or target_index >= len(presets):
                    raise IndexError("Preset index out of range")
            else:
                exact_matches = [index for index, name in enumerate(presets) if name == preset_name]
                if not exact_matches:
                    preset_name_lower = preset_name.lower()
                    exact_matches = [
                        index
                        for index, name in enumerate(presets)
                        if name.lower() == preset_name_lower
                    ]
                if not exact_matches:
                    raise ValueError("Preset '{0}' not found".format(preset_name))
                if len(exact_matches) > 1:
                    raise ValueError(
                        "Preset name '{0}' matched multiple presets".format(preset_name)
                    )
                target_index = exact_matches[0]

            device.selected_preset_index = target_index
            selected_index = self._selected_preset_index(device)
            selected_name = presets[selected_index] if 0 <= selected_index < len(presets) else None

            return {
                "status": "ok",
                "device_name": device.name,
                "device_class": device.class_name,
                "device_type": self._get_device_type(device),
                "supports_plugin_presets": True,
                "selected_preset_index": selected_index,
                "selected_preset_name": selected_name,
                "total_presets": len(presets),
            }
        except Exception as e:
            self.log_message("Error selecting plugin preset: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_device_parameters(self, track_index: int, device_index: int) -> Payload:
        """Get all parameters for a device"""
        try:
            device = self._get_track_device(track_index, device_index)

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
                    "is_quantized": param.is_quantized,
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
                "parameters": parameters,
            }
        except Exception as e:
            self.log_message("Error getting device parameters: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_device_parameter(
        self,
        track_index: int,
        device_index: int,
        parameter_name: Optional[str] = None,
        parameter_index: Optional[int] = None,
        value: Optional[Union[str, float]] = None,
    ) -> Payload:
        """Set a device parameter by name or index"""
        try:
            device = self._get_track_device(track_index, device_index)

            parameter = self._resolve_device_parameter(device, parameter_name, parameter_index)

            # Check if the parameter is enabled
            if not parameter.is_enabled:
                raise ValueError(f"Parameter '{parameter.name}' is not enabled")

            # Set the parameter value
            if value is None:
                raise ValueError("Value must be provided")

            value = self._coerce_parameter_value(parameter, value)

            # Set the parameter value
            parameter.value = value

            return {
                "device_name": device.name,
                "parameter_name": parameter.name,
                "parameter_index": list(device.parameters).index(parameter),
                "value": parameter.value,
                "min": parameter.min,
                "max": parameter.max,
            }
        except Exception as e:
            self.log_message("Error setting device parameter: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_eq_band(
        self,
        track_index: int,
        device_index: int,
        band_index: int,
        frequency: Optional[float] = None,
        gain: Optional[float] = None,
        q: Optional[float] = None,
        filter_type: Optional[Union[str, float]] = None,
    ) -> Payload:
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
            results: Payload = {}

            for key, label, value in (
                ("frequency", "Frequency", frequency),
                ("gain", "Gain", gain),
                ("q", "Resonance", q),
                ("filter_type", "Filter Type", filter_type),
            ):
                if value is None:
                    continue
                parameter = self._find_eq_parameter(device, f"{band_number} {label} A")
                if parameter:
                    results[key] = self._write_eq_parameter(parameter, key, value)

            return {"band_index": band_index, "band_number": band_number, "results": results}
        except Exception as e:
            self.log_message("Error setting EQ band: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_eq_global(
        self,
        track_index: int,
        device_index: int,
        scale: Optional[float] = None,
        mode: Optional[Union[str, float]] = None,
        oversampling: Optional[bool] = None,
    ) -> Payload:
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

            results: Payload = {}

            # Set scale if provided
            if scale is not None:
                scale_param = self._find_eq_parameter(device, "Scale")

                if scale_param:
                    # Scale is typically 0.5 to 2.0, normalize accordingly
                    normalized_scale = (scale - 0.5) / 1.5
                    normalized_scale = max(0.0, min(1.0, normalized_scale))

                    scale_param.value = normalized_scale
                    results["scale"] = scale

            # Set mode if provided
            if mode is not None:
                mode_param = self._find_eq_parameter(device, "Mode")

                if mode_param:
                    mode_value = self._eq_mode(mode)
                    mode_param.value = mode_value
                    results["mode"] = mode

            # Set oversampling if provided
            if oversampling is not None:
                oversample_param = self._find_eq_parameter(device, "Oversampling")

                if oversample_param:
                    oversample_value = 1 if oversampling else 0
                    oversample_param.value = oversample_value
                    results["oversampling"] = oversampling

            return {"results": results}
        except Exception as e:
            self.log_message("Error setting EQ global parameters: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _apply_eq_preset(self, track_index: int, device_index: int, preset_type: str) -> Payload:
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
            eq_presets: Dict[str, Payload] = {
                "low_cut": {
                    "description": "High-pass filter to remove low frequencies",
                    "bands": [{"band": 0, "frequency": 80, "gain": 0, "q": 0.7, "type": "low_cut"}],
                },
                "high_cut": {
                    "description": "Low-pass filter to remove high frequencies",
                    "bands": [
                        {"band": 7, "frequency": 8000, "gain": 0, "q": 0.7, "type": "high_cut"}
                    ],
                },
                "low_shelf": {
                    "description": "Boost/cut low frequencies with shelf",
                    "bands": [
                        {"band": 1, "frequency": 200, "gain": 3, "q": 0.7, "type": "low_shelf"}
                    ],
                },
                "high_shelf": {
                    "description": "Boost/cut high frequencies with shelf",
                    "bands": [
                        {"band": 6, "frequency": 5000, "gain": 2, "q": 0.7, "type": "high_shelf"}
                    ],
                },
                "bell": {
                    "description": "Bell curve EQ for mid frequencies",
                    "bands": [{"band": 3, "frequency": 1000, "gain": 3, "q": 1.0, "type": "bell"}],
                },
                "notch": {
                    "description": "Notch filter to remove specific frequency",
                    "bands": [
                        {"band": 4, "frequency": 2000, "gain": -12, "q": 5.0, "type": "notch"}
                    ],
                },
                "flat": {
                    "description": "Reset all bands to flat response",
                    "bands": [
                        {"band": i, "frequency": 1000, "gain": 0, "q": 0.7, "type": "flat"}
                        for i in range(8)
                    ],
                },
            }

            if preset_type not in eq_presets:
                available_presets = list(eq_presets.keys())
                raise ValueError(
                    f"EQ preset '{preset_type}' not found. Available presets: {', '.join(available_presets)}"
                )

            preset = eq_presets[preset_type]
            results = []

            for band_config in preset["bands"]:
                self._set_eq_band(
                    track_index,
                    device_index,
                    band_config["band"],
                    frequency=band_config.get("frequency"),
                    gain=band_config.get("gain"),
                    q=band_config.get("q"),
                    filter_type=band_config.get("type"),
                )
                results.append(f"Band {band_config['band'] + 1}")

            return {
                "preset_type": preset_type,
                "description": preset["description"],
                "bands_modified": results,
            }
        except Exception as e:
            self.log_message("Error applying EQ preset: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _resolve_device_parameter(
        self, device: LiveObject, parameter_name: Optional[str], parameter_index: Optional[int]
    ) -> LiveObject:
        # Find the parameter by name or index
        parameter = None
        if parameter_name is not None:
            # Find parameter by name
            for param in device.parameters:
                if param.name == parameter_name:
                    parameter = param
                    break

            if parameter is None:
                raise ValueError(
                    f"Parameter '{parameter_name}' not found in device '{device.name}'"
                )

        elif parameter_index is not None:
            # Find parameter by index
            if parameter_index < 0 or parameter_index >= len(device.parameters):
                raise IndexError("Parameter index out of range")

            parameter = device.parameters[parameter_index]

        else:
            raise ValueError("Either parameter_name or parameter_index must be provided")
        return parameter

    def _coerce_parameter_value(self, parameter: LiveObject, value: Union[str, float]) -> float:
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
                raise ValueError(
                    f"Value index {value} out of range for parameter '{parameter.name}'"
                )
        else:
            # For continuous parameters, ensure value is numeric and within range
            try:
                # Convert string values to float for continuous parameters
                value = float(value)
            except (ValueError, TypeError):
                raise ValueError(
                    f"Value '{value}' cannot be converted to a number for parameter '{parameter.name}'"
                ) from None

            # Check if value is within range
            if value < parameter.min or value > parameter.max:
                raise ValueError(
                    f"Value {value} out of range for parameter '{parameter.name}' (min: {parameter.min}, max: {parameter.max})"
                )
        return value

    def _eq_filter_type(self, filter_type: Union[str, float]) -> float:
        # Map filter type names to values
        filter_types = {
            "low_cut": 0,
            "high_cut": 1,
            "low_shelf": 2,
            "high_shelf": 3,
            "bell": 4,
            "notch": 5,
            "flat": 6,
        }

        if isinstance(filter_type, str):
            filter_type_lower = filter_type.lower()
            if filter_type_lower in filter_types:
                type_value = filter_types[filter_type_lower]
            else:
                raise ValueError(
                    f"Unknown filter type '{filter_type}'. Available types: {', '.join(filter_types.keys())}"
                )
        else:
            type_value = filter_type
        return type_value

    def _find_eq_parameter(self, device: LiveObject, name: str) -> LiveObject:
        return next((param for param in device.parameters if param.name == name), None)

    def _write_eq_parameter(
        self, parameter: LiveObject, key: str, value: Union[str, float]
    ) -> Union[str, float]:
        """Write the normalized value and report the requested musical units."""
        import math

        if key == "filter_type":
            parameter.value = self._eq_filter_type(value)
            return value
        if isinstance(value, str):
            raise ValueError("Expected a numeric EQ value")
        if key == "frequency":
            value = max(20.0, min(value, 20000.0))
            parameter.value = math.log(value / 20.0) / math.log(1000.0)
        elif key == "gain":
            parameter.value = max(0.0, min(1.0, (value + 12.0) / 24.0))
        elif key == "q":
            parameter.value = max(0.0, min(1.0, (value - 0.1) / 9.9))
        return value

    def _eq_mode(self, mode: Union[str, float]) -> float:
        if not isinstance(mode, str):
            return mode
        modes = {"stereo": 0, "l/r": 1, "m/s": 2}
        if mode.lower() not in modes:
            raise ValueError(f"Unknown mode '{mode}'. Available modes: {', '.join(modes)}")
        return modes[mode.lower()]
