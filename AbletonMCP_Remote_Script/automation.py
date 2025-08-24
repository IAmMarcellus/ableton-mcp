# Automation-related functionality for AbletonMCP Remote Script
import traceback
from .utils import get_track_by_index


class AutomationMixin:
    """Mixin class containing automation-related methods for AbletonMCP"""
    
    def _get_mixer_parameter(self, mixer_device, parameter_name):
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
                send_index = ord(send_letter) - ord('A') if len(send_letter) == 1 and send_letter.isalpha() else 0
                if send_index < len(mixer_device.sends):
                    parameter = mixer_device.sends[send_index]
            except:
                pass
        
        if parameter is None:
            available_params = ["Volume", "Panning"] + [f"Send {chr(ord('A') + i)}" for i in range(len(mixer_device.sends))]
            raise ValueError(f"Mixer parameter '{parameter_name}' not found. Available: {', '.join(available_params)}")
        
        return parameter

    def _get_device_and_parameter(self, track, device_name, parameter_name):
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
                raise ValueError(f"Parameter '{parameter_name}' not found in device '{device_name}'")
        
        return device, parameter
    
    def _get_clip_envelope(self, track_index, clip_index, device_name, parameter_name):
        """Get automation envelope data for a parameter within a clip"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Check if clip exists
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            if not clip_slot.has_clip:
                raise ValueError(f"No clip found at index {clip_index}")
            
            clip = clip_slot.clip
            
            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
            
            # Get envelope data if it exists (support modulation vs automation and API variants)
            envelope_data = []
            try:
                envelope = None
                # Prefer clip modulation envelope for Session clip parameter control
                if hasattr(clip, 'modulation_envelope'):
                    try:
                        envelope = clip.modulation_envelope(parameter)
                    except Exception:
                        envelope = None
                if envelope is None and hasattr(clip, 'automation_envelope'):
                    envelope = clip.automation_envelope(parameter)
                if envelope is not None:
                    # Prefer len()/indexable style if available
                    try:
                        for i in range(len(envelope)):
                            point = envelope[i]
                            envelope_data.append({"time": point.time, "value": point.value})
                    except Exception:
                        # Fallback: some APIs expose a points list/iterable
                        pts = getattr(envelope, 'points', None) or getattr(envelope, 'control_points', None)
                        if pts is not None:
                            for p in pts:
                                envelope_data.append({"time": p.time, "value": p.value})
            except Exception:
                # If envelope doesn't exist or can't be accessed, just return empty data
                pass
            
            return {
                "track_name": track.name,
                "clip_name": clip.name,
                "device_name": device.name if hasattr(device, 'name') else "mixer",
                "parameter_name": parameter.name,
                "envelope_points": envelope_data,
                "parameter_min": parameter.min,
                "parameter_max": parameter.max,
                "current_value": parameter.value
            }
        except Exception as e:
            self.log_message("Error getting clip envelope: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _set_clip_envelope(self, track_index, clip_index, device_name, parameter_name, envelope_points):
        """Set automation envelope points for a parameter within a clip"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Check if clip exists
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            if not clip_slot.has_clip:
                raise ValueError(f"No clip found at index {clip_index}")
            
            clip = clip_slot.clip
            
            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
            
            # Validate envelope points
            if not isinstance(envelope_points, list):
                raise ValueError("Envelope points must be a list")
            
            for point in envelope_points:
                if not isinstance(point, dict) or 'time' not in point or 'value' not in point:
                    raise ValueError("Each envelope point must be a dict with 'time' and 'value' keys")
                
                # Clamp values to parameter range
                point['value'] = max(parameter.min, min(parameter.max, point['value']))
            
            # Sort points by time
            envelope_points.sort(key=lambda x: x['time'])
            
            # Create or update the envelope using robust handling of API differences
            try:
                envelope = None
                # Prefer modulation envelope for clip envelopes
                if hasattr(clip, 'modulation_envelope'):
                    try:
                        envelope = clip.modulation_envelope(parameter)
                    except Exception:
                        envelope = None
                if envelope is None and hasattr(clip, 'automation_envelope'):
                    envelope = clip.automation_envelope(parameter)
                if envelope is not None:
                    # Clear existing automation points
                    try:
                        if hasattr(envelope, 'clear_all'):
                            envelope.clear_all()
                        elif hasattr(envelope, 'clear'):
                            envelope.clear()
                    except Exception as clear_err:
                        self.log_message(f"Warning: Could not clear existing envelope: {clear_err}")

                    # Add new automation points
                    for idx, point in enumerate(envelope_points):
                        start_time = point['time']
                        # Duration to next point or small epsilon or to clip end
                        duration = 0.0
                        if idx < len(envelope_points) - 1:
                            nxt = envelope_points[idx + 1]['time']
                            duration = max(0.0, float(nxt) - float(start_time))
                        elif isinstance(clip.end_marker, (int, float)):
                            duration = max(0.0, float(clip.end_marker) - float(start_time))
                        if duration == 0.0:
                            duration = 0.01  # minimal step
                        # Determine clip end for duration calc
                        clip_end = getattr(clip, 'length', None)
                        # Add new automation points
                        for idx, point in enumerate(envelope_points):
                            start_time = point['time']
                            # Duration to next point or small epsilon or to clip end
                            duration = 0.0
                            if idx < len(envelope_points) - 1:
                                nxt = envelope_points[idx + 1]['time']
                                duration = max(0.0, float(nxt) - float(start_time))
                            elif isinstance(clip_end, (int, float)):
                                duration = max(0.0, float(clip_end) - float(start_time))
                            if duration == 0.0:
                                duration = 0.01  # minimal step

                            value = point['value']

                            # Try common variants: insert_step with 3 args, then 2 args, then add_point
                            inserted = False
                            try:
                                if hasattr(envelope, 'insert_step'):
                                    try:
                                        envelope.insert_step(start_time, duration, value)
                                        inserted = True
                                    except TypeError:
                                        # Some variants may accept only (time, value)
                                        envelope.insert_step(start_time, value)
                                        inserted = True
                            except Exception as ins_err:
                                # Fall through to add_point
                                self.log_message(f"insert_step failed, trying add_point: {ins_err}")

                            if not inserted and hasattr(envelope, 'add_point'):
                                try:
                                    envelope.add_point(start_time, value)
                                    inserted = True
                                except Exception as add_err:
                                    self.log_message(f"add_point failed: {add_err}")

                            if not inserted:
                                # As a last resort, try a generic point API if exposed
                                try:
                                    if hasattr(envelope, 'insert_point'):
                                        envelope.insert_point(start_time, value)
                                        inserted = True
                                except Exception as ins2_err:
                                    self.log_message(f"insert_point failed: {ins2_err}")

                        # Optionally sort/commit if API supports it
                        try:
                            if hasattr(envelope, 'commit'):
                                envelope.commit()
                        except Exception:
                            pass
            except Exception as envelope_error:
                # If envelope manipulation fails, log it but don't fail the entire operation
                self.log_message(f"Warning: Could not set envelope points: {str(envelope_error)}")
            
            return {
                "track_name": track.name,
                "clip_name": clip.name,
                "device_name": device.name if hasattr(device, 'name') else "mixer",
                "parameter_name": parameter.name,
                "points_added": len(envelope_points),
                "envelope_points": envelope_points
            }
        except Exception as e:
            self.log_message("Error setting clip envelope: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _clear_clip_envelope(self, track_index, clip_index, device_name, parameter_name):
        """Clear automation envelope for a parameter within a clip"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Check if clip exists
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            if not clip_slot.has_clip:
                raise ValueError(f"No clip found at index {clip_index}")
            
            clip = clip_slot.clip
            
            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
            
            # Clear the envelope
            try:
                if hasattr(clip, 'automation_envelope'):
                    envelope = clip.automation_envelope(parameter)
                    if envelope is not None:
                        envelope.clear_all()
            except:
                # If envelope doesn't exist, that's fine - nothing to clear
                pass
            
            return {
                "track_name": track.name,
                "clip_name": clip.name,
                "device_name": device.name if hasattr(device, 'name') else "mixer",
                "parameter_name": parameter.name,
                "envelope_cleared": True
            }
        except Exception as e:
            self.log_message("Error clearing clip envelope: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _get_arrangement_automation(self, track_index, device_name, parameter_name):
        """Get arrangement view automation data for a parameter"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
            
            # Get automation envelope from arrangement
            envelope_data = []
            if hasattr(parameter, 'automation_envelope'):
                envelope = parameter.automation_envelope
                
                # Extract envelope points
                for i in range(len(envelope)):
                    point = envelope[i]
                    envelope_data.append({
                        "time": point.time,
                        "value": point.value
                    })
            
            return {
                "track_name": track.name,
                "device_name": device.name if hasattr(device, 'name') else "mixer",
                "parameter_name": parameter.name,
                "envelope_points": envelope_data,
                "parameter_min": parameter.min,
                "parameter_max": parameter.max,
                "current_value": parameter.value,
                "is_automated": len(envelope_data) > 0
            }
        except Exception as e:
            self.log_message("Error getting arrangement automation: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _set_arrangement_automation(self, track_index, device_name, parameter_name, envelope_points):
        """Set arrangement view automation points for a parameter"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
            
            # Validate envelope points
            if not isinstance(envelope_points, list):
                raise ValueError("Envelope points must be a list")
            
            for point in envelope_points:
                if not isinstance(point, dict) or 'time' not in point or 'value' not in point:
                    raise ValueError("Each envelope point must be a dict with 'time' and 'value' keys")
                
                # Clamp values to parameter range
                point['value'] = max(parameter.min, min(parameter.max, point['value']))
            
            # Sort points by time
            envelope_points.sort(key=lambda x: x['time'])
            
            # Set automation in arrangement view
            # Note: This requires automation mode to be enabled
            if hasattr(parameter, 'automation_envelope'):
                envelope = parameter.automation_envelope
                envelope.clear_all()
                
                for point in envelope_points:
                    envelope.insert_step(point['time'], point['value'])
            
            return {
                "track_name": track.name,
                "device_name": device.name if hasattr(device, 'name') else "mixer",
                "parameter_name": parameter.name,
                "points_added": len(envelope_points),
                "envelope_points": envelope_points
            }
        except Exception as e:
            self.log_message("Error setting arrangement automation: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _clear_arrangement_automation(self, track_index, device_name, parameter_name):
        """Clear arrangement view automation for a parameter"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
            
            # Clear automation envelope
            if hasattr(parameter, 'automation_envelope'):
                envelope = parameter.automation_envelope
                envelope.clear_all()
            
            return {
                "track_name": track.name,
                "device_name": device.name if hasattr(device, 'name') else "mixer",
                "parameter_name": parameter.name,
                "automation_cleared": True
            }
        except Exception as e:
            self.log_message("Error clearing arrangement automation: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _start_automation_recording(self, track_index=None):
        """Start automation recording for all parameters or specific track"""
        try:
            # Enable session automation recording
            self._song.session_automation_record = True
            
            # If specific track is provided, arm it for automation
            if track_index is not None:
                track = get_track_by_index(self._song, track_index)
                if hasattr(track, 'arm'):
                    track.arm = True
            
            return {
                "automation_recording": True,
                "session_automation_record": self._song.session_automation_record,
                "track_armed": track_index is not None
            }
        except Exception as e:
            self.log_message("Error starting automation recording: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _stop_automation_recording(self):
        """Stop automation recording"""
        try:
            # Disable session automation recording
            self._song.session_automation_record = False
            
            return {
                "automation_recording": False,
                "session_automation_record": self._song.session_automation_record
            }
        except Exception as e:
            self.log_message("Error stopping automation recording: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _get_automation_recording_status(self):
        """Get current automation recording status"""
        try:
            return {
                "session_automation_record": self._song.session_automation_record,
                "arrangement_automation_record": getattr(self._song, 'arrangement_automation_record', False),
                "automation_arm": getattr(self._song, 'automation_arm', False)
            }
        except Exception as e:
            self.log_message("Error getting automation recording status: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _draw_automation_curve(self, track_index, device_name, parameter_name, start_time, end_time, start_value, end_value, curve_type="linear", num_points=10):
        """Draw a smooth automation curve between two points"""
        try:
            import math
            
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
                    value = start_value + (end_value - start_value) * (t ** 2)
                elif curve_type == "logarithmic":
                    value = start_value + (end_value - start_value) * math.sqrt(t)
                elif curve_type == "sine":
                    # Sine curve from 0 to π/2
                    value = start_value + (end_value - start_value) * math.sin(t * math.pi / 2)
                else:
                    # Default to linear
                    value = start_value + (end_value - start_value) * t
                
                envelope_points.append({
                    "time": time,
                    "value": value
                })
            
            # Apply the curve using arrangement automation
            result = self._set_arrangement_automation(track_index, device_name, parameter_name, envelope_points)
            result.update({
                "curve_type": curve_type,
                "start_time": start_time,
                "end_time": end_time,
                "start_value": start_value,
                "end_value": end_value,
                "num_points": num_points
            })
            
            return result
        except Exception as e:
            self.log_message("Error drawing automation curve: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _add_automation_points(self, track_index, device_name, parameter_name, points, target="arrangement"):
        """Add individual automation points to existing automation"""
        try:
            track = get_track_by_index(self._song, track_index)
            
            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
            
            # Validate points
            if not isinstance(points, list):
                raise ValueError("Points must be a list")
            
            valid_points = []
            for point in points:
                if not isinstance(point, dict) or 'time' not in point or 'value' not in point:
                    continue
                
                # Clamp value to parameter range
                clamped_value = max(parameter.min, min(parameter.max, point['value']))
                valid_points.append({
                    "time": point['time'],
                    "value": clamped_value
                })
            
            if not valid_points:
                raise ValueError("No valid points provided")
            
            # Get existing automation and merge with new points
            if target == "arrangement":
                existing = self._get_arrangement_automation(track_index, device_name, parameter_name)
                all_points = existing['envelope_points'] + valid_points
                all_points.sort(key=lambda x: x['time'])
                result = self._set_arrangement_automation(track_index, device_name, parameter_name, all_points)
            else:
                raise ValueError("Clip automation point addition not yet implemented")
            
            result.update({
                "points_added": len(valid_points),
                "new_points": valid_points,
                "target": target
            })
            
            return result
        except Exception as e:
            self.log_message("Error adding automation points: " + str(e))
            self.log_message(traceback.format_exc())
            raise
