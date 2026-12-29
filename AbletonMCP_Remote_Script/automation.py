"""Live envelope operations and automation recording."""

import inspect
import math
import traceback
from typing import Callable, List, Optional, Tuple

from .commands.session_clips import require_clip, slot_at
from .host import LIVE_API_ERRORS, LiveHost, LiveObject, Payload
from .utils import get_track_by_index


def _point_number(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Envelope point {field} must be a finite number")
    return value


def _prepare_points(parameter: LiveObject, points: Optional[List[Payload]]) -> List[Payload]:
    """Validate a complete replacement without modifying the caller's list."""
    if not isinstance(points, list):
        raise ValueError("Envelope points must be a list")
    prepared: List[Payload] = []
    for point in points:
        if not isinstance(point, dict) or "time" not in point or "value" not in point:
            raise ValueError("Each envelope point must be a dict with 'time' and 'value' keys")
        _point_number(point["time"], "time")
        value = _point_number(point["value"], "value")
        prepared.append({**point, "value": max(parameter.min, min(parameter.max, value))})
    return prepared


def _write_method(
    envelope: LiveObject, name: str, fallback: Optional[str] = None
) -> Callable[..., object]:
    method: object = getattr(envelope, name, None)
    if method is None and fallback:
        method = getattr(envelope, fallback, None)
    if not callable(method):
        raise RuntimeError(f"Automation envelope does not support {name}")
    return method


def _replace_envelope(envelope: LiveObject, points: List[Payload], *, clip: bool) -> None:
    """Check all required write operations before erasing any existing data."""
    if envelope is None:
        raise RuntimeError("Automation envelope is unavailable")
    clear = _write_method(envelope, "clear_all", "clear" if clip else None)
    if not points:
        clear()
        return
    insert = _write_method(envelope, "insert_step", "add_point" if clip else None)
    try:
        signature = inspect.signature(insert)
    except (TypeError, ValueError):
        # Some embedded extension methods expose no Python call signature.
        pass
    else:
        signature.bind(points[0]["time"], points[0]["value"])
    points.sort(key=lambda point: point["time"])
    clear()
    for point in points:
        insert(point["time"], point["value"])


class AutomationMixin(LiveHost):
    """Mixin class containing automation-related methods for AbletonMCP"""

    def _get_mixer_parameter(self, mixer_device: LiveObject, parameter_name: str) -> LiveObject:
        """Helper method to get mixer parameters correctly"""
        parameter = None
        if parameter_name.lower() == "volume":
            parameter = mixer_device.volume
        elif parameter_name.lower() == "panning":
            parameter = mixer_device.panning
        elif parameter_name.lower().startswith("send"):
            # Handle send parameters (Send A, Send B, etc.)
            try:
                # Extract send index from parameter name like "Send A" -> 0, "Send B" -> 1
                send_letter = parameter_name.split()[-1].upper()
                send_index = (
                    ord(send_letter) - ord("A")
                    if len(send_letter) == 1 and send_letter.isalpha()
                    else 0
                )
                if send_index < len(mixer_device.sends):
                    parameter = mixer_device.sends[send_index]
            except LIVE_API_ERRORS:
                pass

        if parameter is None:
            available_params = ["Volume", "Panning"] + [
                f"Send {chr(ord('A') + i)}" for i in range(len(mixer_device.sends))
            ]
            raise ValueError(
                f"Mixer parameter '{parameter_name}' not found. Available: {', '.join(available_params)}"
            )

        return parameter

    def _get_device_and_parameter(
        self, track: LiveObject, device_name: str, parameter_name: str
    ) -> Tuple[LiveObject, LiveObject]:
        """Helper method to get device and parameter, handling mixer devices correctly"""
        device = None
        parameter = None

        if device_name.lower() == "mixer":
            device = track.mixer_device
            parameter = self._get_mixer_parameter(device, parameter_name)
        else:
            # Handle regular device parameters
            for dev in track.devices:
                if dev.name == device_name:
                    device = dev
                    break

            if device is None:
                raise ValueError(f"Device '{device_name}' not found on track")

            # Find the parameter
            for param in device.parameters:
                if param.name == parameter_name:
                    parameter = param
                    break

            if parameter is None:
                raise ValueError(
                    f"Parameter '{parameter_name}' not found in device '{device_name}'"
                )

        return device, parameter

    def _get_clip_envelope(
        self, track_index: int, clip_index: int, device_name: str, parameter_name: str
    ) -> Payload:
        """Get automation envelope data for a parameter within a clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            clip = require_clip(slot_at(track, clip_index), f"No clip found at index {clip_index}")

            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)

            # Get envelope data if it exists
            envelope_data = []
            try:
                # Try to get the automation envelope for this parameter
                if hasattr(clip, "automation_envelope"):
                    envelope = clip.automation_envelope(parameter)
                    if envelope is not None:
                        # Extract envelope points
                        for i in range(len(envelope)):
                            point = envelope[i]
                            envelope_data.append({"time": point.time, "value": point.value})
            except LIVE_API_ERRORS:
                # If envelope doesn't exist or can't be accessed, just return empty data
                pass

            return {
                "track_name": track.name,
                "clip_name": clip.name,
                "device_name": device.name if hasattr(device, "name") else "mixer",
                "parameter_name": parameter.name,
                "envelope_points": envelope_data,
                "parameter_min": parameter.min,
                "parameter_max": parameter.max,
                "current_value": parameter.value,
            }
        except Exception as e:
            self.log_message("Error getting clip envelope: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_clip_envelope(
        self,
        track_index: int,
        clip_index: int,
        device_name: str,
        parameter_name: str,
        envelope_points: Optional[List[Payload]],
    ) -> Payload:
        """Set automation envelope points for a parameter within a clip"""
        track = get_track_by_index(self._song, track_index)
        clip = require_clip(slot_at(track, clip_index), f"No clip found at index {clip_index}")
        device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
        points = _prepare_points(parameter, envelope_points)
        lookup = getattr(clip, "automation_envelope", None)
        if not callable(lookup):
            raise RuntimeError("Clip automation envelope is unavailable")
        _replace_envelope(lookup(parameter), points, clip=True)
        return {
            "track_name": track.name,
            "clip_name": clip.name,
            "device_name": getattr(device, "name", "mixer"),
            "parameter_name": parameter.name,
            "points_added": len(points),
            "envelope_points": points,
        }

    def _clear_clip_envelope(
        self, track_index: int, clip_index: int, device_name: str, parameter_name: str
    ) -> Payload:
        """Clear automation envelope for a parameter within a clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            clip = require_clip(slot_at(track, clip_index), f"No clip found at index {clip_index}")

            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)

            # Clear the envelope
            try:
                if hasattr(clip, "automation_envelope"):
                    envelope = clip.automation_envelope(parameter)
                    if envelope is not None:
                        envelope.clear_all()
            except LIVE_API_ERRORS:
                # If envelope doesn't exist, that's fine - nothing to clear
                pass

            return {
                "track_name": track.name,
                "clip_name": clip.name,
                "device_name": device.name if hasattr(device, "name") else "mixer",
                "parameter_name": parameter.name,
                "envelope_cleared": True,
            }
        except Exception as e:
            self.log_message("Error clearing clip envelope: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_arrangement_automation(
        self, track_index: int, device_name: str, parameter_name: str
    ) -> Payload:
        """Get arrangement view automation data for a parameter"""
        try:
            track = get_track_by_index(self._song, track_index)

            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)

            # Get automation envelope from arrangement
            envelope_data = []
            if hasattr(parameter, "automation_envelope"):
                envelope = parameter.automation_envelope

                # Extract envelope points
                for i in range(len(envelope)):
                    point = envelope[i]
                    envelope_data.append({"time": point.time, "value": point.value})

            return {
                "track_name": track.name,
                "device_name": device.name if hasattr(device, "name") else "mixer",
                "parameter_name": parameter.name,
                "envelope_points": envelope_data,
                "parameter_min": parameter.min,
                "parameter_max": parameter.max,
                "current_value": parameter.value,
                "is_automated": len(envelope_data) > 0,
            }
        except Exception as e:
            self.log_message("Error getting arrangement automation: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_arrangement_automation(
        self,
        track_index: int,
        device_name: str,
        parameter_name: str,
        envelope_points: Optional[List[Payload]],
    ) -> Payload:
        """Set arrangement view automation points for a parameter"""
        track = get_track_by_index(self._song, track_index)
        device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
        points = _prepare_points(parameter, envelope_points)
        _replace_envelope(getattr(parameter, "automation_envelope", None), points, clip=False)
        return {
            "track_name": track.name,
            "device_name": getattr(device, "name", "mixer"),
            "parameter_name": parameter.name,
            "points_added": len(points),
            "envelope_points": points,
        }

    def _clear_arrangement_automation(
        self, track_index: int, device_name: str, parameter_name: str
    ) -> Payload:
        """Clear arrangement view automation for a parameter"""
        try:
            track = get_track_by_index(self._song, track_index)

            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)

            # Clear automation envelope
            if hasattr(parameter, "automation_envelope"):
                envelope = parameter.automation_envelope
                envelope.clear_all()

            return {
                "track_name": track.name,
                "device_name": device.name if hasattr(device, "name") else "mixer",
                "parameter_name": parameter.name,
                "automation_cleared": True,
            }
        except Exception as e:
            self.log_message("Error clearing arrangement automation: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _start_automation_recording(self, track_index: Optional[int] = None) -> Payload:
        """Start automation recording for all parameters or specific track"""
        try:
            # Enable session automation recording
            self._song.session_automation_record = True

            # If specific track is provided, arm it for automation
            if track_index is not None:
                track = get_track_by_index(self._song, track_index)
                if hasattr(track, "arm"):
                    track.arm = True

            return {
                "automation_recording": True,
                "session_automation_record": self._song.session_automation_record,
                "track_armed": track_index is not None,
            }
        except Exception as e:
            self.log_message("Error starting automation recording: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _stop_automation_recording(self) -> Payload:
        """Stop automation recording"""
        try:
            # Disable session automation recording
            self._song.session_automation_record = False

            return {
                "automation_recording": False,
                "session_automation_record": self._song.session_automation_record,
            }
        except Exception as e:
            self.log_message("Error stopping automation recording: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_automation_recording_status(self) -> Payload:
        """Get current automation recording status"""
        try:
            return {
                "session_automation_record": self._song.session_automation_record,
                "arrangement_automation_record": getattr(
                    self._song, "arrangement_automation_record", False
                ),
                "automation_arm": getattr(self._song, "automation_arm", False),
            }
        except Exception as e:
            self.log_message("Error getting automation recording status: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _draw_automation_curve(
        self,
        track_index: int,
        device_name: str,
        parameter_name: str,
        start_time: float,
        end_time: float,
        start_value: float,
        end_value: float,
        curve_type: str = "linear",
        num_points: int = 10,
    ) -> Payload:
        """Draw a smooth automation curve between two points"""
        if not isinstance(num_points, int) or num_points < 2:
            raise ValueError("num_points must be an integer of at least 2")
        _point_number(start_time, "start_time")
        _point_number(end_time, "end_time")
        _point_number(start_value, "start_value")
        _point_number(end_value, "end_value")
        try:
            track = get_track_by_index(self._song, track_index)

            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)

            # Clamp values to parameter range
            start_value = max(parameter.min, min(parameter.max, start_value))
            end_value = max(parameter.min, min(parameter.max, end_value))

            # Generate curve points
            envelope_points = []
            time_step = (end_time - start_time) / (num_points - 1)

            for i in range(num_points):
                t = i / (num_points - 1)  # Normalized time (0 to 1)
                time = start_time + (i * time_step)

                if curve_type == "linear":
                    value = start_value + (end_value - start_value) * t
                elif curve_type == "exponential":
                    value = start_value + (end_value - start_value) * (t**2)
                elif curve_type == "logarithmic":
                    value = start_value + (end_value - start_value) * math.sqrt(t)
                elif curve_type == "sine":
                    # Sine curve from 0 to π/2
                    value = start_value + (end_value - start_value) * math.sin(t * math.pi / 2)
                else:
                    # Default to linear
                    value = start_value + (end_value - start_value) * t

                envelope_points.append({"time": time, "value": value})

            # Apply the curve using arrangement automation
            result = self._set_arrangement_automation(
                track_index, device_name, parameter_name, envelope_points
            )
            result.update(
                {
                    "curve_type": curve_type,
                    "start_time": start_time,
                    "end_time": end_time,
                    "start_value": start_value,
                    "end_value": end_value,
                    "num_points": num_points,
                }
            )

            return result
        except Exception as e:
            self.log_message("Error drawing automation curve: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _add_automation_points(
        self,
        track_index: int,
        device_name: str,
        parameter_name: str,
        points: List[Payload],
        target: str = "arrangement",
    ) -> Payload:
        """Add individual automation points to existing automation"""
        if target != "arrangement":
            raise ValueError("Clip automation point addition not yet implemented")

        track = get_track_by_index(self._song, track_index)
        _, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
        new_points = [
            {"time": point["time"], "value": point["value"]}
            for point in _prepare_points(parameter, points)
        ]
        if not new_points:
            raise ValueError("No valid points provided")

        existing = self._get_arrangement_automation(track_index, device_name, parameter_name)
        result = self._set_arrangement_automation(
            track_index, device_name, parameter_name, existing["envelope_points"] + new_points
        )
        result.update({"points_added": len(new_points), "new_points": new_points, "target": target})
        return result
