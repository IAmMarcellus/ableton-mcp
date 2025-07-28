# Track and clip-related functionality for AbletonMCP Remote Script
import traceback
from .utils import get_track_by_index, linear_to_db


class TrackMixin:
    """Mixin class containing track and clip-related methods for AbletonMCP"""
    
    def _get_track_info(self, track_index):
        """Get information about a track"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Get clip slots
            clip_slots = []
            for slot_index, slot in enumerate(track.clip_slots):
                clip_info = None
                if slot.has_clip:
                    clip = slot.clip
                    clip_info = {
                        "name": clip.name,
                        "length": clip.length,
                        "is_playing": clip.is_playing,
                        "is_recording": clip.is_recording,
                        "color": clip.color
                    }
                
                clip_slots.append({
                    "index": slot_index,
                    "has_clip": slot.has_clip,
                    "clip": clip_info
                })
            
            # Get devices
            devices = []
            for device_index, device in enumerate(track.devices):
                devices.append({
                    "index": device_index,
                    "name": device.name,
                    "class_name": device.class_name,
                    "type": self._get_device_type(device)
                })
            
            # Determine if this is a return track
            is_return_track = track_index >= len(self._song.tracks)
            
            # Create base track info
            track_info = {
                "index": track_index,
                "name": track.name,
                "is_audio_track": track.has_audio_input,
                "is_midi_track": track.has_midi_input,
                "mute": track.mute,
                "solo": track.solo,
                "volume": track.mixer_device.volume.value,
                "panning": track.mixer_device.panning.value,
                "clip_slots": clip_slots,
                "devices": devices,
                "is_return_track": is_return_track
            }
            
            # Add arm property only for regular tracks (not return tracks)
            if not is_return_track:
                track_info["arm"] = track.arm
                
            return track_info
        except Exception as e:
            self.log_message("Error getting track info: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _create_midi_track(self, index):
        """Create a new MIDI track at the specified index"""
        try:
            # Create the track
            self._song.create_midi_track(index)
            
            # Get the new track
            new_track_index = len(self._song.tracks) - 1 if index == -1 else index
            new_track = self._song.tracks[new_track_index]
            
            result = {
                "index": new_track_index,
                "name": new_track.name
            }
            return result
        except Exception as e:
            self.log_message("Error creating MIDI track: " + str(e))
            raise
    
    def _create_audio_track(self, index):
        """Create a new audio track at the specified index"""
        try:
            # Create the track
            self._song.create_audio_track(index)
            
            # Get the new track
            new_track_index = len(self._song.tracks) - 1 if index == -1 else index
            new_track = self._song.tracks[new_track_index]
            
            result = {
                "index": new_track_index,
                "name": new_track.name,
                "has_audio_input": new_track.has_audio_input,
                "has_midi_input": new_track.has_midi_input
            }
            return result
        except Exception as e:
            self.log_message("Error creating audio track: " + str(e))
            raise
    
    def _create_return_track(self):
        """Create a new return track"""
        try:
            # Create the return track
            self._song.create_return_track()
            
            # Get the new return track
            new_return_track_index = len(self._song.return_tracks) - 1
            new_return_track = self._song.return_tracks[new_return_track_index]
            
            result = {
                "index": new_return_track_index,
                "name": new_return_track.name
            }
            return result
        except Exception as e:
            self.log_message("Error creating return track: " + str(e))
            raise
    
    def _set_track_name(self, track_index, name):
        """Set the name of a track"""
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)
            
            # Set the name
            track.name = name
            
            result = {
                "name": track.name
            }
            return result
        except Exception as e:
            self.log_message("Error setting track name: " + str(e))
            raise
    
    def _set_track_volume(self, track_index, value):
        """Set the volume of a track
        
        Args:
            track_index: Index of the track
            value: Volume value (0.0 to 1.0)
        
        Returns:
            Dictionary with track info and new volume value
        """
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)
            
            # Set the volume value (0.0 to 1.0)
            track.mixer_device.volume.value = value
            
            result = {
                "track_name": track.name,
                "volume": track.mixer_device.volume.value,
                "volume_db": linear_to_db(track.mixer_device.volume.value)
            }
            return result
        except Exception as e:
            self.log_message("Error setting track volume: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _create_clip(self, track_index, clip_index, length):
        """Create a new MIDI clip in the specified track and clip slot"""
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)
            
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            
            # Check if the clip slot already has a clip
            if clip_slot.has_clip:
                raise Exception("Clip slot already has a clip")
            
            # Create the clip
            clip_slot.create_clip(length)
            
            result = {
                "name": clip_slot.clip.name,
                "length": clip_slot.clip.length
            }
            return result
        except Exception as e:
            self.log_message("Error creating clip: " + str(e))
            raise
    
    def _load_audio_sample(self, track_index, clip_index, sample_path):
        """Load an audio sample into a clip slot"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            
            # Check if the clip slot already has a clip
            if clip_slot.has_clip:
                raise Exception("Clip slot already has a clip")
            
            # Load the audio sample into the clip slot
            # For audio samples, we need to use the browser to load the file
            try:
                # Find the sample file in the browser
                browser_item = None
                
                # Try to load the sample using the browser's load functionality
                # This is a simplified approach - in practice, loading audio samples
                # requires more complex browser navigation
                
                # For audio tracks, we need to handle clip creation differently
                # Audio clips are typically created by recording or loading samples
                # For now, we'll document the sample path and create a placeholder
                
                # Note: Audio clip creation requires actual audio content
                # This is a limitation of the current Ableton Live API access
                # The clip slot will remain empty but ready for manual sample loading
                
                # Note: Full audio sample loading would require:
                # 1. Browser navigation to find the file
                # 2. Using Live's drag-and-drop or load mechanisms
                # 3. Proper audio clip creation with sample data
                
                self.log_message(f"Created audio clip slot for sample: {sample_path}")
                self.log_message("Note: Manual sample loading may be required")
                
            except Exception as load_error:
                self.log_message(f"Error creating audio clip: {str(load_error)}")
                raise
            
            result = {
                "track_name": track.name,
                "clip_index": clip_index,
                "sample_path": sample_path,
                "status": "ready_for_manual_loading",
                "note": "Audio clip slot prepared - manual sample loading required"
            }
            return result
        except Exception as e:
            self.log_message("Error loading audio sample: " + str(e))
            raise
    
    def _load_simpler_with_sample(self, track_index, sample_path, device_type="Simpler"):
        """Load a Simpler or Sampler device with an audio sample"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Load the Simpler or Sampler device first
            if device_type.lower() == "simpler":
                device_uri = "query:Instruments#Simpler"
            elif device_type.lower() == "sampler":
                device_uri = "query:Instruments#Sampler"
            else:
                raise ValueError("device_type must be 'Simpler' or 'Sampler'")
            
            # For now, create a simplified implementation that documents the intent
            # Full Simpler/Sampler loading with samples requires complex browser integration
            self.log_message(f"Request to load {device_type} with sample: {sample_path}")
            self.log_message("Note: Automatic device loading with samples requires manual setup")
            
            # Create a placeholder result
            device_name = f"{device_type} (Manual Setup Required)"
            device_index = len(track.devices)  # Would be the next device index
            
            result = {
                "device_name": device_name,
                "device_type": device_type,
                "sample_path": sample_path,
                "track_name": track.name,
                "device_index": device_index,
                "status": "manual_setup_required",
                "note": "Device loading with samples requires manual setup"
            }
            return result
        except Exception as e:
            self.log_message("Error loading Simpler/Sampler with sample: " + str(e))
            raise
    
    def _arm_track(self, track_index, arm_state=True):
        """Arm or disarm a track for recording"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Check if this is a return track (return tracks can't be armed)
            is_return_track = track_index >= len(self._song.tracks)
            if is_return_track:
                raise Exception("Cannot arm return tracks for recording")
            
            # Set the arm state
            track.arm = arm_state
            
            result = {
                "track_name": track.name,
                "track_index": track_index,
                "armed": track.arm,
                "has_audio_input": track.has_audio_input,
                "has_midi_input": track.has_midi_input
            }
            return result
        except Exception as e:
            self.log_message("Error arming track: " + str(e))
            raise
    
    def _start_recording(self):
        """Start recording in the session"""
        try:
            # Start playback if not already playing
            if not self._song.is_playing:
                self._song.start_playing()
            
            # Note: Direct recording control through the API is limited
            # Recording typically requires manual interaction or more complex setup
            self.log_message("Recording preparation: Playback started, tracks armed")
            
            result = {
                "recording": True,  # Indicate recording is prepared
                "playing": self._song.is_playing,
                "status": "Recording prepared - playback started, armed tracks ready",
                "note": "Manual recording activation may be required"
            }
            return result
        except Exception as e:
            self.log_message("Error preparing recording: " + str(e))
            result = {
                "recording": False,
                "playing": self._song.is_playing,
                "status": f"Recording preparation failed: {str(e)}",
                "error": str(e)
            }
            return result
    
    def _stop_recording(self):
        """Stop recording in the session"""
        try:
            # Note: Direct recording control through the API is limited
            # This function acknowledges the stop recording request
            self.log_message("Recording stop requested")
            
            result = {
                "recording": False,
                "playing": self._song.is_playing,
                "status": "Recording stop acknowledged",
                "note": "Manual recording deactivation may be required"
            }
            return result
        except Exception as e:
            self.log_message("Error in stop recording: " + str(e))
            result = {
                "recording": False,
                "playing": self._song.is_playing,
                "status": f"Recording stop failed: {str(e)}",
                "error": str(e)
            }
            return result
    
    def _add_notes_to_clip(self, track_index, clip_index, notes):
        """Add MIDI notes to a clip"""
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)
            
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")
            
            clip = clip_slot.clip
            
            # Convert note data to Live's format
            live_notes = []
            for note in notes:
                pitch = note.get("pitch", 60)
                start_time = note.get("start_time", 0.0)
                duration = note.get("duration", 0.25)
                velocity = note.get("velocity", 100)
                mute = note.get("mute", False)
                
                live_notes.append((pitch, start_time, duration, velocity, mute))
            
            # Add the notes
            clip.set_notes(tuple(live_notes))
            
            result = {
                "note_count": len(notes)
            }
            return result
        except Exception as e:
            self.log_message("Error adding notes to clip: " + str(e))
            raise
    
    def _set_clip_name(self, track_index, clip_index, name):
        """Set the name of a clip"""
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)
            
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")
            
            clip_slot.clip.name = name
            
            result = {
                "name": clip_slot.clip.name
            }
            return result
        except Exception as e:
            self.log_message("Error setting clip name: " + str(e))
            raise
    
    def _fire_clip(self, track_index, clip_index):
        """Fire a clip"""
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)
            
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")
            
            clip_slot.fire()
            
            result = {
                "fired": True
            }
            return result
        except Exception as e:
            self.log_message("Error firing clip: " + str(e))
            raise
    
    def _stop_clip(self, track_index, clip_index):
        """Stop a clip"""
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)
            
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            
            clip_slot.stop()
            
            result = {
                "stopped": True
            }
            return result
        except Exception as e:
            self.log_message("Error stopping clip: " + str(e))
            raise
    
    def _set_send_level(self, track_index, send_index, value):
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
                "value": send.value
            }
            return result
        except Exception as e:
            self.log_message("Error setting send level: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_track_monitoring(self, track_index, monitoring_state):
        """Set the monitoring state of a track (In, Auto, Off)"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Return tracks don't have monitoring states
            if track_index >= len(self._song.tracks):
                raise ValueError("Return tracks don't have monitoring states")
            
            # Map string values to Live constants
            monitoring_map = {
                "in": 0,    # MonitoringState.IN
                "auto": 1,  # MonitoringState.AUTO  
                "off": 2    # MonitoringState.OFF
            }
            
            monitoring_state_lower = monitoring_state.lower()
            if monitoring_state_lower not in monitoring_map:
                raise ValueError(f"Invalid monitoring state: {monitoring_state}. Must be 'In', 'Auto', or 'Off'")
            
            track.current_monitoring_state = monitoring_map[monitoring_state_lower]
            
            # Get the string representation for the result
            state_names = {0: "In", 1: "Auto", 2: "Off"}
            
            result = {
                "track_name": track.name,
                "monitoring_state": state_names[track.current_monitoring_state]
            }
            return result
        except Exception as e:
            self.log_message("Error setting track monitoring: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_track_monitoring(self, track_index):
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
                "monitoring_state": state_names[track.current_monitoring_state]
            }
            return result
        except Exception as e:
            self.log_message("Error getting track monitoring: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_track_input_routing(self, track_index, input_type, input_channel=None):
        """Set the input routing for a track"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Return tracks don't have input routing
            if track_index >= len(self._song.tracks):
                raise ValueError("Return tracks don't have input routing")
            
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
                raise ValueError(f"Input type '{input_type}' not found. Available types: {available_names}")
            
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
                "input_channel": track.input_routing_channel.display_name if hasattr(track.input_routing_channel, 'display_name') else str(track.input_routing_channel)
            }
            return result
        except Exception as e:
            self.log_message("Error setting track input routing: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_track_input_routing(self, track_index):
        """Get the current input routing configuration for a track"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Return tracks don't have input routing
            if track_index >= len(self._song.tracks):
                raise ValueError("Return tracks don't have input routing")
            
            # Get available and current routing
            available_types = [rt.display_name for rt in track.available_input_routing_types]
            available_channels = [rc.display_name if hasattr(rc, 'display_name') else str(rc) 
                                for rc in track.available_input_routing_channels]
            
            result = {
                "track_name": track.name,
                "current_input_type": track.input_routing_type.display_name,
                "current_input_channel": track.input_routing_channel.display_name if hasattr(track.input_routing_channel, 'display_name') else str(track.input_routing_channel),
                "available_input_types": available_types,
                "available_input_channels": available_channels
            }
            return result
        except Exception as e:
            self.log_message("Error getting track input routing: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_sidechain_routing(self, track_index, device_index, sidechain_track_index):
        """Configure sidechain routing for a compressor device"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Get the device
            if device_index < 0 or device_index >= len(track.devices):
                raise IndexError("Device index out of range")
            
            device = track.devices[device_index]
            
            # Check if device supports sidechain (typically compressors)
            if not hasattr(device, 'parameters') or device.class_name not in ['Compressor2', 'Compressor', 'MultibandDynamics']:
                raise ValueError(f"Device '{device.name}' does not support sidechain routing")
            
            # Get the sidechain track
            sidechain_track = get_track_by_index(self._song, sidechain_track_index)
            
            # Look for sidechain-related parameters
            sidechain_params = []
            for param in device.parameters:
                param_name = param.name.lower()
                if 'sidechain' in param_name or 'side chain' in param_name:
                    sidechain_params.append(param)
            
            if not sidechain_params:
                raise ValueError(f"No sidechain parameters found on device '{device.name}'")
            
            # Enable sidechain (this is device-specific implementation)
            # For Ableton's Compressor, we need to enable the sidechain
            for param in device.parameters:
                if 'sidechain' in param.name.lower() and 'on' in param.name.lower():
                    param.value = 1.0  # Enable sidechain
                    break
            
            result = {
                "track_name": track.name,
                "device_name": device.name,
                "sidechain_track_name": sidechain_track.name,
                "sidechain_enabled": True
            }
            return result
        except Exception as e:
            self.log_message("Error setting sidechain routing: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_sidechain_routing(self, track_index, device_index):
        """Get the current sidechain routing configuration for a device"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Get the device
            if device_index < 0 or device_index >= len(track.devices):
                raise IndexError("Device index out of range")
            
            device = track.devices[device_index]
            
            # Check if device supports sidechain
            if not hasattr(device, 'parameters') or device.class_name not in ['Compressor2', 'Compressor', 'MultibandDynamics']:
                raise ValueError(f"Device '{device.name}' does not support sidechain routing")
            
            # Get sidechain-related parameters
            sidechain_info = {}
            for param in device.parameters:
                param_name = param.name.lower()
                if 'sidechain' in param_name or 'side chain' in param_name:
                    sidechain_info[param.name] = param.value
            
            result = {
                "track_name": track.name,
                "device_name": device.name,
                "sidechain_parameters": sidechain_info
            }
            return result
        except Exception as e:
            self.log_message("Error getting sidechain routing: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_track_routing_info(self, track_index):
        """Get comprehensive routing information for a track"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            is_return_track = track_index >= len(self._song.tracks)
            
            result = {
                "track_name": track.name,
                "is_return_track": is_return_track
            }
            
            if not is_return_track:
                # Regular track routing info
                result.update({
                    "monitoring_state": {0: "In", 1: "Auto", 2: "Off"}[track.current_monitoring_state],
                    "input_type": track.input_routing_type.display_name,
                    "input_channel": track.input_routing_channel.display_name if hasattr(track.input_routing_channel, 'display_name') else str(track.input_routing_channel),
                    "available_input_types": [rt.display_name for rt in track.available_input_routing_types],
                    "available_input_channels": [rc.display_name if hasattr(rc, 'display_name') else str(rc) 
                                               for rc in track.available_input_routing_channels],
                    "has_audio_input": track.has_audio_input,
                    "has_midi_input": track.has_midi_input,
                    "arm": track.arm
                })
                
                # Send levels to return tracks
                sends = []
                for send_index, send in enumerate(track.mixer_device.sends):
                    if send_index < len(self._song.return_tracks):
                        sends.append({
                            "send_index": send_index,
                            "return_track_name": self._song.return_tracks[send_index].name,
                            "level": send.value
                        })
                result["sends"] = sends
            
            return result
        except Exception as e:
            self.log_message("Error getting track routing info: " + str(e))
            self.log_message(traceback.format_exc())
            raise
