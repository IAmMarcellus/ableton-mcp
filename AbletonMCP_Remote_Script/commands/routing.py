"""Live routing operations."""

import traceback
from typing import Optional

from ..host import LiveHost, Payload
from ..utils import get_track_by_index, validate_index


class RoutingMixin(LiveHost):
    def _set_send_level(self, track_index: int, send_index: int, value: float) -> Payload:
        """Set the level of a send from a track to a return track"""
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)

            # Return tracks don't have sends, so make sure this is a regular track
            if track_index >= len(self._song.tracks):
                raise ValueError("Return tracks don't have sends")

            # Verify the send index is valid
            if send_index < 0 or send_index >= len(track.mixer_device.sends):
                raise IndexError("Send index out of range")

            # Get the send and set its value
            send = track.mixer_device.sends[send_index]
            send.value = value

            result = {
                "track_name": track.name,
                "send_index": send_index,
                "return_track_name": self._song.return_tracks[send_index].name,
                "value": send.value,
            }
            return result
        except Exception as e:
            self.log_message("Error setting send level: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_track_monitoring(self, track_index: int, monitoring_state: str) -> Payload:
        """Set the monitoring state of a track (In, Auto, Off)"""
        try:
            track = get_track_by_index(self._song, track_index)

            # Return tracks don't have monitoring states
            if track_index >= len(self._song.tracks):
                raise ValueError("Return tracks don't have monitoring states")

            # Map string values to Live constants
            monitoring_map = {
                "in": 0,  # MonitoringState.IN
                "auto": 1,  # MonitoringState.AUTO
                "off": 2,  # MonitoringState.OFF
            }

            monitoring_state_lower = monitoring_state.lower()
            if monitoring_state_lower not in monitoring_map:
                raise ValueError(
                    f"Invalid monitoring state: {monitoring_state}. Must be 'In', 'Auto', or 'Off'"
                )

            track.current_monitoring_state = monitoring_map[monitoring_state_lower]

            # Get the string representation for the result
            state_names = {0: "In", 1: "Auto", 2: "Off"}

            result = {
                "track_name": track.name,
                "monitoring_state": state_names[track.current_monitoring_state],
            }
            return result
        except Exception as e:
            self.log_message("Error setting track monitoring: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_track_monitoring(self, track_index: int) -> Payload:
        """Get the current monitoring state of a track"""
        try:
            track = get_track_by_index(self._song, track_index)

            # Return tracks don't have monitoring states
            if track_index >= len(self._song.tracks):
                raise ValueError("Return tracks don't have monitoring states")

            # Get the string representation
            state_names = {0: "In", 1: "Auto", 2: "Off"}

            result = {
                "track_name": track.name,
                "monitoring_state": state_names[track.current_monitoring_state],
            }
            return result
        except Exception as e:
            self.log_message("Error getting track monitoring: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_track_input_routing(
        self, track_index: int, input_type: str, input_channel: Optional[int] = None
    ) -> Payload:
        """Set the input routing for a track"""
        try:
            track = get_track_by_index(self._song, track_index)

            # Return tracks don't have input routing
            if track_index >= len(self._song.tracks):
                raise ValueError("Return tracks don't have input routing")

            if input_channel is not None:
                validate_index(input_channel, "Input channel")

            # Get available input routing types
            available_types = list(track.available_input_routing_types)

            # Find the matching input type
            matching_type = None
            for routing_type in available_types:
                if routing_type.display_name.lower() == input_type.lower():
                    matching_type = routing_type
                    break

            if matching_type is None:
                available_names = [rt.display_name for rt in available_types]
                raise ValueError(
                    f"Input type '{input_type}' not found. Available types: {available_names}"
                )

            # Set the input routing type
            track.input_routing_type = matching_type

            # Set input channel if specified
            if input_channel is not None:
                available_channels = list(track.available_input_routing_channels)
                if input_channel < len(available_channels):
                    track.input_routing_channel = available_channels[input_channel]

            result = {
                "track_name": track.name,
                "input_type": track.input_routing_type.display_name,
                "input_channel": track.input_routing_channel.display_name
                if hasattr(track.input_routing_channel, "display_name")
                else str(track.input_routing_channel),
            }
            return result
        except Exception as e:
            self.log_message("Error setting track input routing: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_track_input_routing(self, track_index: int) -> Payload:
        """Get the current input routing configuration for a track"""
        try:
            track = get_track_by_index(self._song, track_index)

            # Return tracks don't have input routing
            if track_index >= len(self._song.tracks):
                raise ValueError("Return tracks don't have input routing")

            # Get available and current routing
            available_types = [rt.display_name for rt in track.available_input_routing_types]
            available_channels = [
                rc.display_name if hasattr(rc, "display_name") else str(rc)
                for rc in track.available_input_routing_channels
            ]

            result = {
                "track_name": track.name,
                "current_input_type": track.input_routing_type.display_name,
                "current_input_channel": track.input_routing_channel.display_name
                if hasattr(track.input_routing_channel, "display_name")
                else str(track.input_routing_channel),
                "available_input_types": available_types,
                "available_input_channels": available_channels,
            }
            return result
        except Exception as e:
            self.log_message("Error getting track input routing: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_sidechain_routing(
        self, track_index: int, device_index: int, sidechain_track_index: int
    ) -> Payload:
        """Configure sidechain routing for a compressor device"""
        try:
            track = get_track_by_index(self._song, track_index)

            # Get the device
            if device_index < 0 or device_index >= len(track.devices):
                raise IndexError("Device index out of range")

            device = track.devices[device_index]

            # Check if device supports sidechain (typically compressors)
            if not hasattr(device, "parameters") or device.class_name not in [
                "Compressor2",
                "Compressor",
                "MultibandDynamics",
            ]:
                raise ValueError(f"Device '{device.name}' does not support sidechain routing")

            # Get the sidechain track
            sidechain_track = get_track_by_index(self._song, sidechain_track_index)

            # Look for sidechain-related parameters
            sidechain_params = []
            for param in device.parameters:
                param_name = param.name.lower()
                # Check for both full "sidechain" and abbreviated "s/c" parameters
                if "sidechain" in param_name or "side chain" in param_name or "s/c" in param_name:
                    sidechain_params.append(param)

            if not sidechain_params:
                raise ValueError(f"No sidechain parameters found on device '{device.name}'")

            # Enable sidechain (this is device-specific implementation)
            # For Ableton's Compressor, we need to enable the sidechain
            for param in device.parameters:
                param_name = param.name.lower()
                # Look for sidechain enable parameter (S/C On or similar)
                if ("sidechain" in param_name or "s/c" in param_name) and "on" in param_name:
                    param.value = 1.0  # Enable sidechain
                    break

            result = {
                "track_name": track.name,
                "device_name": device.name,
                "sidechain_track_name": sidechain_track.name,
                "sidechain_enabled": True,
            }
            return result
        except Exception as e:
            self.log_message("Error setting sidechain routing: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_sidechain_routing(self, track_index: int, device_index: int) -> Payload:
        """Get the current sidechain routing configuration for a device"""
        try:
            track = get_track_by_index(self._song, track_index)

            # Get the device
            if device_index < 0 or device_index >= len(track.devices):
                raise IndexError("Device index out of range")

            device = track.devices[device_index]

            # Check if device supports sidechain
            if not hasattr(device, "parameters") or device.class_name not in [
                "Compressor2",
                "Compressor",
                "MultibandDynamics",
            ]:
                raise ValueError(f"Device '{device.name}' does not support sidechain routing")

            # Get sidechain-related parameters
            sidechain_info = {}
            for param in device.parameters:
                param_name = param.name.lower()
                # Check for both full "sidechain" and abbreviated "s/c" parameters
                if "sidechain" in param_name or "side chain" in param_name or "s/c" in param_name:
                    sidechain_info[param.name] = param.value

            result = {
                "track_name": track.name,
                "device_name": device.name,
                "sidechain_parameters": sidechain_info,
            }
            return result
        except Exception as e:
            self.log_message("Error getting sidechain routing: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_track_routing_info(self, track_index: int) -> Payload:
        """Get comprehensive routing information for a track"""
        try:
            track = get_track_by_index(self._song, track_index)

            is_return_track = track_index >= len(self._song.tracks)

            result: Payload = {"track_name": track.name, "is_return_track": is_return_track}

            if not is_return_track:
                # Regular track routing info
                result.update(
                    {
                        "monitoring_state": {0: "In", 1: "Auto", 2: "Off"}[
                            track.current_monitoring_state
                        ],
                        "input_type": track.input_routing_type.display_name,
                        "input_channel": track.input_routing_channel.display_name
                        if hasattr(track.input_routing_channel, "display_name")
                        else str(track.input_routing_channel),
                        "available_input_types": [
                            rt.display_name for rt in track.available_input_routing_types
                        ],
                        "available_input_channels": [
                            rc.display_name if hasattr(rc, "display_name") else str(rc)
                            for rc in track.available_input_routing_channels
                        ],
                        "has_audio_input": track.has_audio_input,
                        "has_midi_input": track.has_midi_input,
                        "arm": track.arm,
                    }
                )

                # Send levels to return tracks
                sends = []
                for send_index, send in enumerate(track.mixer_device.sends):
                    if send_index < len(self._song.return_tracks):
                        sends.append(
                            {
                                "send_index": send_index,
                                "return_track_name": self._song.return_tracks[send_index].name,
                                "level": send.value,
                            }
                        )
                result["sends"] = sends

            return result
        except Exception as e:
            self.log_message("Error getting track routing info: " + str(e))
            self.log_message(traceback.format_exc())
            raise
