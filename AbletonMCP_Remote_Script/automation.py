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
    
    def _get_clip_envelope(self, track_index, clip_index, device_name, parameter_name, target_preference=None):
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

            # Hint Live to focus this clip slot and select related UI (some versions expose envelopes only when highlighted)
            try:
                if hasattr(self._song, 'view') and hasattr(self._song.view, 'highlighted_clip_slot'):
                    self._song.view.highlighted_clip_slot = clip_slot
                if hasattr(self._song.view, 'detail_clip'):
                    self._song.view.detail_clip = clip
                # Select the track and device/parameter as additional hints
                try:
                    if hasattr(self._song.view, 'selected_track'):
                        self._song.view.selected_track = track
                    device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
                    if device_name.lower() != 'mixer' and hasattr(self._song.view, 'selected_device'):
                        self._song.view.selected_device = device
                    if hasattr(self._song.view, 'selected_parameter'):
                        self._song.view.selected_parameter = parameter
                    # Clip UI hints
                    if hasattr(clip, 'view'):
                        if hasattr(clip.view, 'show_envelope'):
                            try:
                                clip.view.show_envelope()
                            except Exception:
                                pass
                        if hasattr(clip.view, 'select_parameter'):
                            try:
                                clip.view.select_parameter(parameter)
                            except Exception:
                                pass
                except Exception:
                    pass
            except Exception:
                pass
            
            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
            
            # Get envelope data if it exists. Optionally force automation vs modulation based on target_preference.
            envelope_data = []
            try:
                envelope = None
                pref = (target_preference or "").lower() if isinstance(target_preference, (str, bytes)) else None
                def try_automation():
                    env = None
                    if hasattr(clip, 'automation_envelope'):
                        try:
                            env = clip.automation_envelope(parameter)
                        except Exception:
                            env = None
                    return env
                def try_modulation():
                    env = None
                    if hasattr(clip, 'modulation_envelope'):
                        try:
                            # Select parameter in UI to hint Live to expose envelope
                            try:
                                if hasattr(self._song.view, 'selected_parameter'):
                                    self._song.view.selected_parameter = parameter
                            except Exception:
                                pass
                            env = clip.modulation_envelope(parameter)
                        except Exception:
                            env = None
                    return env
                if pref == 'automation':
                    envelope = try_automation()
                elif pref == 'modulation':
                    envelope = try_modulation()
                else:
                    # Default behavior: prefer automation first then fallback to modulation
                    envelope = try_automation()
                    if envelope is None:
                        envelope = try_modulation()
                try:
                    # Lightweight capability logging
                    env_type = type(envelope).__name__ if envelope is not None else 'None'
                    self.log_message(f"Clip envelope acquired type={env_type} has_add_point={hasattr(envelope,'add_point') if envelope else False}")
                except Exception:
                    pass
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
                            try:
                                for p in pts:
                                    envelope_data.append({"time": p.time, "value": p.value})
                            except Exception:
                                pass
                        # Try get_point_count()/get_point(i)
                        if not envelope_data:
                            try:
                                count = envelope.get_point_count()
                                for i in range(int(count)):
                                    pt = envelope.get_point(i)
                                    # Support tuple or object
                                    if isinstance(pt, tuple) and len(pt) >= 2:
                                        envelope_data.append({"time": pt[0], "value": pt[1]})
                                    else:
                                        envelope_data.append({"time": pt.time, "value": pt.value})
                            except Exception:
                                pass
                        # Try iter_points()
                        if not envelope_data and hasattr(envelope, 'iter_points'):
                            try:
                                for pt in envelope.iter_points():
                                    if isinstance(pt, tuple) and len(pt) >= 2:
                                        envelope_data.append({"time": pt[0], "value": pt[1]})
                                    else:
                                        envelope_data.append({"time": pt.time, "value": pt.value})
                            except Exception:
                                pass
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
    
    def _set_clip_envelope(self, track_index, clip_index, device_name, parameter_name, envelope_points, target_preference=None):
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

            # Hint Live to focus this clip slot prior to write and select UI
            try:
                if hasattr(self._song, 'view') and hasattr(self._song.view, 'highlighted_clip_slot'):
                    self._song.view.highlighted_clip_slot = clip_slot
                if hasattr(self._song.view, 'detail_clip'):
                    self._song.view.detail_clip = clip
                # Select the track, device, and parameter to encourage envelope availability
                try:
                    if hasattr(self._song.view, 'selected_track'):
                        self._song.view.selected_track = track
                    device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
                    if device_name.lower() != 'mixer' and hasattr(self._song.view, 'selected_device'):
                        self._song.view.selected_device = device
                    if hasattr(self._song.view, 'selected_parameter'):
                        self._song.view.selected_parameter = parameter
                    if hasattr(clip, 'view'):
                        if hasattr(clip.view, 'show_envelope'):
                            try:
                                clip.view.show_envelope()
                            except Exception:
                                pass
                        if hasattr(clip.view, 'select_parameter'):
                            try:
                                clip.view.select_parameter(parameter)
                            except Exception:
                                pass
                except Exception:
                    pass
            except Exception:
                pass
            
            # Find the device and parameter
            device, parameter = self._get_device_and_parameter(track, device_name, parameter_name)
            
            # Validate envelope points
            if not isinstance(envelope_points, list):
                raise ValueError("Envelope points must be a list")
            
            for point in envelope_points:
                if not isinstance(point, dict) or 'time' not in point or 'value' not in point:
                    raise ValueError("Each envelope point must be a dict with 'time' and 'value' keys")
                
            # Clamp values to parameter range
            for point in envelope_points:
                point['value'] = max(parameter.min, min(parameter.max, point['value']))
            
            # Sort points by time
            envelope_points.sort(key=lambda x: x['time'])

            # Short-circuit: programmatic insertion of clip envelope points is not officially supported without recording
            return {
                "track_name": track.name,
                "clip_name": clip.name,
                "device_name": device.name if hasattr(device, 'name') else "mixer",
                "parameter_name": parameter.name,
                "unsupported": True,
                "message": (
                    "Programmatic insertion of clip envelope breakpoints is not officially supported by the Live API. "
                    "Use a supported workflow: (1) real-time recording by setting parameter values during playback; "
                    "or (2) arrangement automation where applicable."
                ),
                "alternatives": {
                    "real_time_recording": [
                        "start automation recording",
                        "start playback",
                        "set device parameter values at scheduled times",
                        "stop automation recording"
                    ],
                    "arrangement": [
                        "use arrangement automation APIs to set points"
                    ]
                }
            }
            
            # (Unreached due to unsupported short-circuit) Create or update the envelope using robust handling of API differences.
            try:
                envelope = None
                pref = (target_preference or "").lower() if isinstance(target_preference, (str, bytes)) else None
                def try_automation():
                    env = None
                    if hasattr(clip, 'automation_envelope'):
                        try:
                            env = clip.automation_envelope(parameter)
                        except Exception:
                            env = None
                    return env
                def try_modulation():
                    env = None
                    if hasattr(clip, 'modulation_envelope'):
                        try:
                            # Select parameter in UI to hint Live to expose envelope
                            try:
                                if hasattr(self._song.view, 'selected_parameter'):
                                    self._song.view.selected_parameter = parameter
                            except Exception:
                                pass
                            env = clip.modulation_envelope(parameter)
                        except Exception:
                            env = None
                    return env
                if pref == 'automation':
                    envelope = try_automation()
                elif pref == 'modulation':
                    envelope = try_modulation()
                else:
                    envelope = try_automation()
                    if envelope is None:
                        envelope = try_modulation()
                try:
                    env_type = type(envelope).__name__ if envelope is not None else 'None'
                    self.log_message(f"Clip envelope (write) type={env_type} has_insert_step={hasattr(envelope,'insert_step') if envelope else False} has_add_point={hasattr(envelope,'add_point') if envelope else False}")
                except Exception:
                    pass
                if envelope is not None:
                    # Clear existing automation points
                    try:
                        if hasattr(envelope, 'clear_all'):
                            envelope.clear_all()
                        elif hasattr(envelope, 'clear'):
                            envelope.clear()
                    except Exception as clear_err:
                        self.log_message(f"Warning: Could not clear existing envelope: {clear_err}")
                    # Add new automation points (single loop)
                    clip_end = getattr(clip, 'length', None)
                    for idx, point in enumerate(envelope_points):
                        start_time = float(point['time'])
                        # Duration to next point or small epsilon or to clip end
                        if idx < len(envelope_points) - 1:
                            nxt = float(envelope_points[idx + 1]['time'])
                            duration = max(0.0, nxt - start_time)
                        elif isinstance(clip_end, (int, float)):
                            duration = max(0.0, float(clip_end) - start_time)
                        else:
                            duration = 0.01
                        if duration == 0.0:
                            duration = 0.01  # minimal step

                        value = point['value']

                        # Prefer add_point for clip modulation envelopes; then insert_point; then insert_step as fallback
                        inserted = False
                        if hasattr(envelope, 'add_point'):
                            try:
                                envelope.add_point(start_time, value)
                                inserted = True
                            except Exception as add_err:
                                self.log_message(f"add_point failed: {add_err}")

                        if not inserted and hasattr(envelope, 'insert_point'):
                            try:
                                envelope.insert_point(start_time, value)
                                inserted = True
                            except Exception as ins2_err:
                                self.log_message(f"insert_point failed: {ins2_err}")

                        if not inserted and hasattr(envelope, 'insert_step'):
                            try:
                                try:
                                    envelope.insert_step(start_time, duration, value)
                                    inserted = True
                                except TypeError:
                                    envelope.insert_step(start_time, value)
                                    inserted = True
                            except Exception as ins_err:
                                self.log_message(f"insert_step failed: {ins_err}")

                        # Additional fallback seen in some Live API variants
                        if not inserted and hasattr(envelope, 'create_point'):
                            try:
                                envelope.create_point(start_time, value)
                                inserted = True
                            except Exception as cp_err:
                                self.log_message(f"create_point failed: {cp_err}")

                    # Optionally sort/commit if API supports it
                    try:
                        if hasattr(envelope, 'commit'):
                            envelope.commit()
                    except Exception:
                        pass
            except Exception as envelope_error:
                # If envelope manipulation fails, log it but don't fail the entire operation
                self.log_message(f"Warning: Could not set envelope points: {str(envelope_error)}")
            
            # Re-read to confirm what actually persisted
            try:
                confirmed = self._get_clip_envelope(track_index, clip_index, device_name, parameter_name, target_preference)
            except Exception as confirm_err:
                confirmed = {
                    "track_name": track.name,
                    "clip_name": clip.name,
                    "device_name": device.name if hasattr(device, 'name') else "mixer",
                    "parameter_name": parameter.name,
                    "envelope_points": [],
                }
                self.log_message(f"Warning: Could not confirm clip envelope write: {confirm_err}")

            # If nothing came back, include a hint to check Live API expectations
            if not confirmed.get("envelope_points"):
                confirmed["note"] = "No points detected after write. Clip envelopes may require modulation_envelope on this Live version or clip selection."
            return confirmed
        except Exception as e:
            self.log_message("Error setting clip envelope: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _clear_clip_envelope(self, track_index, clip_index, device_name, parameter_name, target_preference=None):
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

            pref = (target_preference or "").lower() if isinstance(target_preference, (str, bytes)) else None

            def clear_env(env):
                try:
                    if env is None:
                        return False
                    if hasattr(env, 'clear_all'):
                        env.clear_all()
                        return True
                    if hasattr(env, 'clear'):
                        env.clear()
                        return True
                except Exception:
                    pass
                return False

            def get_auto_env():
                try:
                    return clip.automation_envelope(parameter) if hasattr(clip, 'automation_envelope') else None
                except Exception:
                    return None

            def get_mod_env():
                try:
                    return clip.modulation_envelope(parameter) if hasattr(clip, 'modulation_envelope') else None
                except Exception:
                    return None

            cleared = False
            if pref == 'automation':
                cleared = clear_env(get_auto_env()) or clear_env(get_mod_env())
            elif pref == 'modulation':
                cleared = clear_env(get_mod_env()) or clear_env(get_auto_env())
            else:
                # Default: try modulation first, then automation
                cleared = clear_env(get_mod_env()) or clear_env(get_auto_env())
            
            return {
                "track_name": track.name,
                "clip_name": clip.name,
                "device_name": device.name if hasattr(device, 'name') else "mixer",
                "parameter_name": parameter.name,
                "envelope_cleared": cleared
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
            
            # Get automation envelope from arrangement with robust parsing
            envelope_data = []
            try:
                envelope = None
                if hasattr(parameter, 'automation_envelope'):
                    envelope = parameter.automation_envelope
                if envelope is not None:
                    # Try len()/indexing first
                    try:
                        for i in range(len(envelope)):
                            point = envelope[i]
                            envelope_data.append({"time": point.time, "value": point.value})
                    except Exception:
                        # Try common collections
                        pts = getattr(envelope, 'points', None) or getattr(envelope, 'control_points', None)
                        if pts is not None:
                            try:
                                for p in pts:
                                    envelope_data.append({"time": p.time, "value": p.value})
                            except Exception:
                                pass
                        if not envelope_data:
                            try:
                                count = envelope.get_point_count()
                                for i in range(int(count)):
                                    pt = envelope.get_point(i)
                                    if isinstance(pt, tuple) and len(pt) >= 2:
                                        envelope_data.append({"time": pt[0], "value": pt[1]})
                                    else:
                                        envelope_data.append({"time": pt.time, "value": pt.value})
                            except Exception:
                                pass
                        if not envelope_data and hasattr(envelope, 'iter_points'):
                            try:
                                for pt in envelope.iter_points():
                                    if isinstance(pt, tuple) and len(pt) >= 2:
                                        envelope_data.append({"time": pt[0], "value": pt[1]})
                                    else:
                                        envelope_data.append({"time": pt.time, "value": pt.value})
                            except Exception:
                                pass
            except Exception:
                pass
            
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
            # Note: This may require automation mode to be enabled in some Live versions
            if hasattr(parameter, 'automation_envelope'):
                envelope = parameter.automation_envelope
                try:
                    if hasattr(envelope, 'clear_all'):
                        envelope.clear_all()
                    elif hasattr(envelope, 'clear'):
                        envelope.clear()
                except Exception as clear_err:
                    self.log_message(f"Warning: Could not clear arrangement envelope: {clear_err}")

                # Insert points with robust API handling
                # Derive simple duration between points for insert_step 3-arg variant
                for idx, point in enumerate(envelope_points):
                    start_time = float(point['time'])
                    if idx < len(envelope_points) - 1:
                        nxt = float(envelope_points[idx + 1]['time'])
                        duration = max(0.0, nxt - start_time)
                    else:
                        duration = 0.01
                    value = point['value']

                    inserted = False
                    try:
                        if hasattr(envelope, 'insert_step'):
                            try:
                                envelope.insert_step(start_time, duration, value)
                                inserted = True
                            except TypeError:
                                envelope.insert_step(start_time, value)
                                inserted = True
                    except Exception as ins_err:
                        self.log_message(f"arrangement insert_step failed, trying add_point: {ins_err}")

                    if not inserted and hasattr(envelope, 'add_point'):
                        try:
                            envelope.add_point(start_time, value)
                            inserted = True
                        except Exception as add_err:
                            self.log_message(f"arrangement add_point failed: {add_err}")

                    if not inserted and hasattr(envelope, 'insert_point'):
                        try:
                            envelope.insert_point(start_time, value)
                            inserted = True
                        except Exception as ins2_err:
                            self.log_message(f"arrangement insert_point failed: {ins2_err}")
            # Confirm by re-reading arrangement automation
            try:
                confirmed = self._get_arrangement_automation(track_index, device_name, parameter_name)
            except Exception as confirm_err:
                confirmed = {
                    "track_name": track.name,
                    "device_name": device.name if hasattr(device, 'name') else "mixer",
                    "parameter_name": parameter.name,
                    "envelope_points": [],
                }
                self.log_message(f"Warning: Could not confirm arrangement automation write: {confirm_err}")

            if not confirmed.get("envelope_points"):
                confirmed["note"] = "No arrangement points detected after write. Automation may require record-enabled automation or view focus in this Live version."

            confirmed["points_added"] = len(envelope_points)
            return confirmed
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
            # Additionally arm global automation and arrangement if available
            try:
                if hasattr(self._song, 'automation_arm'):
                    self._song.automation_arm = True
                if hasattr(self._song, 'arrangement_automation_record'):
                    self._song.arrangement_automation_record = True
            except Exception:
                pass
            
            # If specific track is provided, arm it for automation
            if track_index is not None:
                track = get_track_by_index(self._song, track_index)
                if hasattr(track, 'arm'):
                    track.arm = True
            
            return {
                "automation_recording": True,
                "session_automation_record": self._song.session_automation_record,
                "automation_arm": getattr(self._song, 'automation_arm', False),
                "arrangement_automation_record": getattr(self._song, 'arrangement_automation_record', False),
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
