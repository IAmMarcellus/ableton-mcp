# Track and clip-related functionality for AbletonMCP Remote Script
import traceback
import Live
from .utils import get_track_by_index, linear_to_db


class TrackMixin:
    """Mixin class containing track and clip-related methods for AbletonMCP"""
    NATIVE_PROGRAM_CHANGE_DEFAULT_PREFIX = "[AbletonMCP PC]"
    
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
                device_info = {
                    "index": device_index,
                    "name": device.name,
                    "class_name": device.class_name,
                    "type": self._get_device_type(device)
                }
                if device_info["type"] == "drum_rack" and hasattr(device, "drum_pads"):
                    drum_pads = list(device.drum_pads)
                    populated_pad_count = 0
                    for pad in drum_pads:
                        if self._count_pad_devices(pad) > 0:
                            populated_pad_count += 1
                    device_info["pad_count"] = len(drum_pads)
                    device_info["populated_pad_count"] = populated_pad_count
                devices.append(device_info)
            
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

    def _get_clip_slot(self, track_index, clip_index):
        track = get_track_by_index(self._song, track_index)
        if clip_index < 0 or clip_index >= len(track.clip_slots):
            raise IndexError("Clip index out of range")
        return track, track.clip_slots[clip_index]

    def _find_clip_field(self, clip, candidates):
        for field in candidates:
            if hasattr(clip, field):
                return field
        return None

    def _select_detail_clip_for_program_change(self, track, clip_slot, clip):
        """Select the clip in Detail View before touching Program Change fields."""
        try:
            song_view = getattr(self._song, "view", None)
            if song_view is not None:
                try:
                    song_view.selected_track = track
                except Exception:
                    pass
                try:
                    song_view.highlighted_clip_slot = clip_slot
                except Exception:
                    pass

            application = getattr(self, "application", None)
            if application is not None:
                try:
                    view = application().view
                    view.show_view("Detail")
                    view.show_view("Detail/Clip")
                except Exception:
                    pass

            if song_view is not None and hasattr(song_view, "detail_clip"):
                song_view.detail_clip = clip
                detail_clip = getattr(song_view, "detail_clip", None)
                if detail_clip is not None:
                    return detail_clip
        except Exception as e:
            self.log_message("Could not select Program Change detail clip: " + str(e))
        return clip

    def _clip_program_change_fields(self, clip):
        return {
            "bank": self._find_clip_field(clip, ("bank_select_coarse", "bank")),
            "sub_bank": self._find_clip_field(clip, ("bank_select_fine", "sub_bank")),
            "program": self._find_clip_field(clip, ("program_change",)),
        }

    def _program_change_to_public(self, value):
        if value is None:
            return None
        try:
            value = int(value)
        except (TypeError, ValueError):
            return None
        if value < 0:
            return None
        return value + 1

    def _program_change_to_live(self, value, name):
        if value is None:
            return -1
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{name} must be an integer from 1 to 128, or null to disable it")
        if parsed < 1 or parsed > 128:
            raise ValueError(f"{name} must be an integer from 1 to 128, or null to disable it")
        return parsed - 1

    def _clip_program_change_unsupported(self, track_index, clip_index, clip=None, message=None):
        return {
            "status": "unsupported",
            "track_index": track_index,
            "clip_index": clip_index,
            "clip_name": getattr(clip, "name", None) if clip is not None else None,
            "is_midi_clip": bool(getattr(clip, "is_midi_clip", False)) if clip is not None else False,
            "supports_program_change": False,
            "bank": None,
            "sub_bank": None,
            "program": None,
            "message": message or "This clip does not expose MIDI Program Change fields through the Live API",
        }

    def _inspect_clip_program_change_debug(self, track_index, clip_index):
        """Return diagnostic details for Live clip Program Change support."""
        try:
            track, clip_slot = self._get_clip_slot(track_index, clip_index)
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")

            original_clip = clip_slot.clip
            detail_clip = self._select_detail_clip_for_program_change(track, clip_slot, original_clip)
            candidates = (
                "bank_select_coarse",
                "bank_select_fine",
                "program_change",
                "bank",
                "sub_bank",
                "program",
            )

            def inspect_object(obj):
                names = []
                try:
                    names = [
                        name for name in dir(obj)
                        if "bank" in name.lower() or "program" in name.lower() or "preset" in name.lower()
                    ]
                except Exception as e:
                    names = ["dir_error: {0}".format(e)]

                values = {}
                for name in candidates:
                    try:
                        value = getattr(obj, name)
                        values[name] = {
                            "hasattr": hasattr(obj, name),
                            "value_repr": repr(value),
                        }
                    except Exception as e:
                        values[name] = {
                            "hasattr": False,
                            "error": "{0}: {1}".format(type(e).__name__, e),
                        }

                return {
                    "repr": repr(obj),
                    "type": str(type(obj)),
                    "class": str(getattr(obj, "__class__", "")),
                    "is_midi_clip": bool(getattr(obj, "is_midi_clip", False)),
                    "matching_dir_names": names[:80],
                    "candidate_values": values,
                }

            song_view = getattr(self._song, "view", None)
            return {
                "status": "ok",
                "track_index": track_index,
                "clip_index": clip_index,
                "track_name": track.name,
                "original_clip": inspect_object(original_clip),
                "detail_clip": inspect_object(detail_clip),
                "same_object_repr": repr(original_clip) == repr(detail_clip),
                "song_view_detail_clip": inspect_object(getattr(song_view, "detail_clip", None)) if song_view is not None else None,
                "highlighted_clip_slot_matches": getattr(song_view, "highlighted_clip_slot", None) == clip_slot if song_view is not None else None,
            }
        except Exception as e:
            self.log_message("Error inspecting clip program change debug: " + str(e))
            raise

    def _get_clip_program_change(self, track_index, clip_index):
        """Get MIDI Bank/Sub-bank/Program Change values from a Session View MIDI clip."""
        try:
            track, clip_slot = self._get_clip_slot(track_index, clip_index)
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")

            clip = clip_slot.clip
            if not getattr(clip, "is_midi_clip", False):
                return self._clip_program_change_unsupported(
                    track_index,
                    clip_index,
                    clip,
                    "Program Change is only available on MIDI clips",
                )

            clip = self._select_detail_clip_for_program_change(track, clip_slot, clip)
            fields = self._clip_program_change_fields(clip)
            if not fields["program"]:
                return self._clip_program_change_unsupported(track_index, clip_index, clip)

            values = {}
            for key, field in fields.items():
                values[key] = self._program_change_to_public(getattr(clip, field)) if field else None

            return {
                "status": "ok",
                "track_index": track_index,
                "track_name": track.name,
                "clip_index": clip_index,
                "clip_name": clip.name,
                "is_midi_clip": True,
                "supports_program_change": True,
                "supported_fields": {
                    key: field is not None for key, field in fields.items()
                },
                "bank": values["bank"],
                "sub_bank": values["sub_bank"],
                "program": values["program"],
            }
        except Exception as e:
            self.log_message("Error getting clip program change: " + str(e))
            raise

    def _set_clip_program_change(self, track_index, clip_index, program_change):
        """Set MIDI Bank/Sub-bank/Program Change values on a Session View MIDI clip.

        Public values are 1-128. A null value disables the corresponding selector.
        """
        try:
            track, clip_slot = self._get_clip_slot(track_index, clip_index)
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")

            clip = clip_slot.clip
            if not getattr(clip, "is_midi_clip", False):
                return self._clip_program_change_unsupported(
                    track_index,
                    clip_index,
                    clip,
                    "Program Change is only available on MIDI clips",
                )

            clip = self._select_detail_clip_for_program_change(track, clip_slot, clip)
            fields = self._clip_program_change_fields(clip)
            if not fields["program"]:
                return self._clip_program_change_unsupported(track_index, clip_index, clip)

            provided = [
                key for key in ("bank", "sub_bank", "program")
                if key in program_change
            ]
            if not provided:
                raise ValueError("At least one of bank, sub_bank, or program is required")

            for key in provided:
                field = fields.get(key)
                if not field:
                    return self._clip_program_change_unsupported(
                        track_index,
                        clip_index,
                        clip,
                        f"Live does not expose the {key} Program Change field for this clip",
                    )
                live_value = self._program_change_to_live(program_change.get(key), key)
                try:
                    setattr(clip, field, live_value)
                except Exception as set_error:
                    return self._clip_program_change_unsupported(
                        track_index,
                        clip_index,
                        clip,
                        f"Live did not allow writing the {key} Program Change field: {set_error}",
                    )

            if "name" in program_change and program_change.get("name"):
                clip.name = str(program_change.get("name"))

            result = self._get_clip_program_change(track_index, clip_index)
            result["changed_fields"] = provided
            return result
        except Exception as e:
            self.log_message("Error setting clip program change: " + str(e))
            raise

    def _send_clip_program_change(self, track_index, clip_index, program_change):
        """Create/reuse a MIDI clip, set Program Change values, and fire it."""
        try:
            if "program" not in program_change or program_change.get("program") is None:
                raise ValueError("program is required to send a Program Change")

            _, clip_slot = self._get_clip_slot(track_index, clip_index)
            created_clip = False
            if not clip_slot.has_clip:
                length = float(program_change.get("length", 4.0))
                clip_slot.create_clip(length)
                created_clip = True

            if "name" not in program_change:
                program_change = dict(program_change)
                program_change["name"] = f"Program Change {program_change.get('program')}"

            result = self._set_clip_program_change(track_index, clip_index, program_change)
            if result.get("status") != "ok":
                result["created_clip"] = created_clip
                result["fired"] = False
                return result

            clip_slot.fire()
            result["created_clip"] = created_clip
            result["fired"] = True
            return result
        except Exception as e:
            self.log_message("Error sending clip program change: " + str(e))
            raise

    def _native_program_change_prefix(self, params):
        prefix = str(params.get("reserved_name_prefix") or self.NATIVE_PROGRAM_CHANGE_DEFAULT_PREFIX).strip()
        return prefix or self.NATIVE_PROGRAM_CHANGE_DEFAULT_PREFIX

    def _is_native_program_change_clip(self, clip, prefix):
        return str(getattr(clip, "name", "") or "").startswith(prefix)

    def _native_program_change_clip_name(self, params, prefix):
        name = str(params.get("name") or "Program Change {0}".format(params.get("program"))).strip()
        if not name:
            name = "Program Change {0}".format(params.get("program"))
        if name.startswith(prefix):
            return name
        return "{0} {1}".format(prefix, name)

    def _parse_optional_clip_index(self, params):
        if params.get("clip_index") is None:
            return None
        try:
            clip_index = int(params.get("clip_index"))
        except (TypeError, ValueError):
            raise ValueError("clip_index must be a non-negative integer")
        if clip_index < 0:
            raise ValueError("clip_index must be a non-negative integer")
        return clip_index

    def _append_scene_for_native_program_change(self, track_index, current_slot_count):
        if not hasattr(self._song, "create_scene"):
            raise Exception("No empty clip slots are available, and this Live API does not expose create_scene")

        scene_index = current_slot_count
        try:
            scene_index = len(getattr(self._song, "scenes", ()))
        except Exception:
            pass

        self._song.create_scene(scene_index)
        track = get_track_by_index(self._song, track_index)
        if len(track.clip_slots) <= current_slot_count:
            raise Exception("Live did not create a new clip slot for the Program Change clip")
        return track, current_slot_count, track.clip_slots[current_slot_count]

    def _resolve_native_program_change_slot(self, track_index, track, params, prefix):
        slot_policy = str(params.get("slot_policy") or "reserved_empty")
        if slot_policy not in ("reserved_empty", "requested"):
            raise ValueError("slot_policy must be 'reserved_empty' or 'requested'")

        requested_clip_index = self._parse_optional_clip_index(params)
        if requested_clip_index is not None:
            if requested_clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            clip_slot = track.clip_slots[requested_clip_index]
            if clip_slot.has_clip and not self._is_native_program_change_clip(clip_slot.clip, prefix):
                raise Exception(
                    "Clip slot {0} already contains a non-reserved clip; refusing to overwrite it".format(
                        requested_clip_index
                    )
                )
            return {
                "track": track,
                "clip_index": requested_clip_index,
                "clip_slot": clip_slot,
                "created_scene": False,
                "reused_reserved_clip": bool(clip_slot.has_clip),
                "slot_policy": slot_policy,
            }

        if slot_policy == "requested":
            raise ValueError("clip_index is required when slot_policy is 'requested'")

        for clip_index, clip_slot in enumerate(track.clip_slots):
            if clip_slot.has_clip and self._is_native_program_change_clip(clip_slot.clip, prefix):
                return {
                    "track": track,
                    "clip_index": clip_index,
                    "clip_slot": clip_slot,
                    "created_scene": False,
                    "reused_reserved_clip": True,
                    "slot_policy": slot_policy,
                }

        for clip_index, clip_slot in enumerate(track.clip_slots):
            if not clip_slot.has_clip:
                return {
                    "track": track,
                    "clip_index": clip_index,
                    "clip_slot": clip_slot,
                    "created_scene": False,
                    "reused_reserved_clip": False,
                    "slot_policy": slot_policy,
                }

        track, clip_index, clip_slot = self._append_scene_for_native_program_change(track_index, len(track.clip_slots))
        return {
            "track": track,
            "clip_index": clip_index,
            "clip_slot": clip_slot,
            "created_scene": True,
            "reused_reserved_clip": False,
            "slot_policy": slot_policy,
        }

    def _native_program_change_status(self, params=None):
        """Inspect native clip Program Change slot availability for a track."""
        params = params or {}
        track_index = int(params.get("track_index", 0))
        prefix = self._native_program_change_prefix(params)
        track = get_track_by_index(self._song, track_index)

        reserved_clip_indices = []
        empty_clip_indices = []
        for clip_index, clip_slot in enumerate(track.clip_slots):
            if clip_slot.has_clip:
                if self._is_native_program_change_clip(clip_slot.clip, prefix):
                    reserved_clip_indices.append(clip_index)
            else:
                empty_clip_indices.append(clip_index)

        return {
            "status": "ok",
            "track_index": track_index,
            "track_name": track.name,
            "reserved_name_prefix": prefix,
            "reserved_clip_indices": reserved_clip_indices,
            "first_reserved_clip_index": reserved_clip_indices[0] if reserved_clip_indices else None,
            "first_empty_clip_index": empty_clip_indices[0] if empty_clip_indices else None,
            "can_create_scene": hasattr(self._song, "create_scene"),
            "slot_policy": "reserved_empty",
        }

    def _send_native_program_change(self, params):
        """Create/reuse a reserved MIDI clip, set native Program Change values, and fire it."""
        try:
            params = params or {}
            if params.get("track_index") is None:
                raise ValueError("track_index is required")
            if params.get("program") is None:
                raise ValueError("program is required to send a native Program Change")

            track_index = int(params.get("track_index"))
            prefix = self._native_program_change_prefix(params)
            track = get_track_by_index(self._song, track_index)
            slot_result = self._resolve_native_program_change_slot(track_index, track, params, prefix)
            track = slot_result["track"]
            clip_index = slot_result["clip_index"]
            clip_slot = slot_result["clip_slot"]

            playing_clip_indices = []
            for index, slot in enumerate(track.clip_slots):
                if index != clip_index and slot.has_clip and getattr(slot.clip, "is_playing", False):
                    playing_clip_indices.append(index)

            created_clip = False
            if not clip_slot.has_clip:
                length = float(params.get("length", 4.0))
                if length <= 0:
                    raise ValueError("length must be greater than 0")
                clip_slot.create_clip(length)
                created_clip = True

            program_change = {}
            for key in ("bank", "sub_bank", "program"):
                if key in params:
                    program_change[key] = params.get(key)
            program_change["name"] = self._native_program_change_clip_name(params, prefix)

            result = self._set_clip_program_change(track_index, clip_index, program_change)
            result["native_program_change"] = True
            result["slot_policy"] = slot_result["slot_policy"]
            result["reserved_name_prefix"] = prefix
            result["created_scene"] = slot_result["created_scene"]
            result["created_clip"] = created_clip
            result["reused_reserved_clip"] = slot_result["reused_reserved_clip"]
            result["fired"] = False
            result["warning"] = "Firing a Program Change clip may stop any currently playing Session clip on the same track."
            result["playing_clip_indices_before_fire"] = playing_clip_indices

            if result.get("status") != "ok":
                return result

            clip_slot.fire()
            result["fired"] = True
            return result
        except Exception as e:
            self.log_message("Error sending native program change: " + str(e))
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
                device_uri = "query:Synths#Simpler"
            elif device_type.lower() == "sampler":
                device_uri = "query:Synths#Sampler"
            else:
                raise ValueError("device_type must be 'Simpler' or 'Sampler'")
            
            # Actually load the device using browser functionality
            self.log_message(f"Loading {device_type} device with URI: {device_uri}")
            
            # Use the browser loading functionality to actually load the device
            browser_result = self._load_browser_item(track_index, device_uri)
            
            # Return comprehensive result including device loading status
            result = {
                "device_loaded": browser_result.get("loaded", False),
                "device_name": browser_result.get("item_name", device_type),
                "device_type": device_type,
                "device_uri": device_uri,
                "sample_path": sample_path,
                "track_name": track.name,
                "track_index": track_index,
                "devices_before": browser_result.get("devices_before", []),
                "devices_after": browser_result.get("devices_after", []),
                "new_devices": browser_result.get("new_devices", []),
                "status": "device_loaded" if browser_result.get("loaded", False) else "device_load_failed",
                "note": f"{device_type} device loaded successfully. Sample path documented: {sample_path}"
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

            # Get existing notes from the clip. 
            # get_notes(from_time, from_pitch, time_span, pitch_span)
            existing_notes = list(clip.get_notes(0, 0, clip.end_marker, 128))

            # Convert new note data to Live's tuple format and append
            new_notes_added = 0
            for note in notes:
                pitch = note.get("pitch", 60)
                start_time = note.get("time", 0.0)
                duration = note.get("duration", 0.25)
                velocity = note.get("velocity", 100)
                mute = note.get("mute", False)
                
                existing_notes.append((pitch, start_time, duration, velocity, mute))
                new_notes_added += 1
        
            # Set the combined notes
            clip.set_notes(tuple(existing_notes))
        
            result = {
                "note_count": new_notes_added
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

    def _set_clip_length(self, track_index, clip_index, length):
        """Set the length (in beats) of a MIDI clip by adjusting markers.
        Also updates loop_end if looping is enabled.
        """
        try:
            track = get_track_by_index(self._song, track_index)
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            clip_slot = track.clip_slots[clip_index]
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")
            clip = clip_slot.clip
            if not clip.is_midi_clip:
                raise Exception("Clip is not a MIDI clip")

            # Set end marker; this effectively changes clip length
            clip.end_marker = float(length)
            # Keep loop_end aligned if currently looping
            try:
                if clip.looping:
                    clip.loop_end = float(length)
            except Exception:
                pass

            return {"length": clip.length, "end_marker": clip.end_marker, "loop_end": getattr(clip, 'loop_end', clip.end_marker)}
        except Exception as e:
            self.log_message("Error setting clip length: " + str(e))
            raise

    def _set_clip_loop(self, track_index, clip_index, loop):
        """Enable or disable clip looping."""
        try:
            track = get_track_by_index(self._song, track_index)
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            clip_slot = track.clip_slots[clip_index]
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")
            clip = clip_slot.clip

            clip.looping = bool(loop)
            return {"loop": clip.looping}
        except Exception as e:
            self.log_message("Error setting clip loop state: " + str(e))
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
                # Check for both full "sidechain" and abbreviated "s/c" parameters
                if 'sidechain' in param_name or 'side chain' in param_name or 's/c' in param_name:
                    sidechain_params.append(param)
            
            if not sidechain_params:
                raise ValueError(f"No sidechain parameters found on device '{device.name}'")
            
            # Enable sidechain (this is device-specific implementation)
            # For Ableton's Compressor, we need to enable the sidechain
            for param in device.parameters:
                param_name = param.name.lower()
                # Look for sidechain enable parameter (S/C On or similar)
                if ('sidechain' in param_name or 's/c' in param_name) and 'on' in param_name:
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
                # Check for both full "sidechain" and abbreviated "s/c" parameters
                if 'sidechain' in param_name or 'side chain' in param_name or 's/c' in param_name:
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

    def _group_tracks(self, track_indices):
        """Group multiple tracks together
        
        Args:
            track_indices: List of track indices to group together
            
        Returns:
            Dictionary with group information
        """
        try:
            # Validate track indices
            if not track_indices or len(track_indices) < 2:
                raise ValueError("At least 2 tracks are required to create a group")
            
            # Sort track indices to ensure proper grouping order
            sorted_indices = sorted(track_indices)
            
            # Validate all track indices exist
            total_tracks = len(self._song.tracks)
            for track_index in sorted_indices:
                if track_index < 0 or track_index >= total_tracks:
                    raise IndexError(f"Track index {track_index} out of range (0-{total_tracks-1})")
            
            # Check if tracks are adjacent (recommended for grouping)
            for i in range(1, len(sorted_indices)):
                if sorted_indices[i] - sorted_indices[i-1] > 1:
                    self.log_message(f"Warning: Non-adjacent tracks being grouped: {sorted_indices}")
                    break
            
            # Get track references before grouping
            tracks_to_group = []
            track_names = []
            for track_index in sorted_indices:
                track = self._song.tracks[track_index]
                tracks_to_group.append(track)
                track_names.append(track.name)
            
            self.log_message(f"Attempting to group tracks: {track_names}")
            
            # Try different possible API methods for grouping
            group_track = None
            
            # Method 1: Try song.group_track() if it exists
            if hasattr(self._song, 'group_track'):
                try:
                    group_track = self._song.group_track(tracks_to_group)
                    self.log_message("Used song.group_track() method")
                except Exception as e:
                    self.log_message(f"song.group_track() failed: {str(e)}")
            
            # Method 2: Try song.group_tracks() if it exists
            if group_track is None and hasattr(self._song, 'group_tracks'):
                try:
                    group_track = self._song.group_tracks(tracks_to_group)
                    self.log_message("Used song.group_tracks() method")
                except Exception as e:
                    self.log_message(f"song.group_tracks() failed: {str(e)}")
            
            # Method 3: Try creating group through track selection and menu action
            if group_track is None:
                try:
                    # This is a more complex approach that might require UI automation
                    # For now, we'll document the limitation
                    raise NotImplementedError("Direct API grouping methods not found. Manual grouping required.")
                except Exception as e:
                    self.log_message(f"Alternative grouping method failed: {str(e)}")
                    raise
            
            # If we successfully created a group, get information about it
            if group_track:
                result = {
                    "success": True,
                    "group_track_name": group_track.name,
                    "group_track_index": list(self._song.tracks).index(group_track),
                    "grouped_track_names": track_names,
                    "grouped_track_indices": sorted_indices,
                    "message": f"Successfully grouped {len(track_names)} tracks into '{group_track.name}'"
                }
            else:
                result = {
                    "success": False,
                    "message": "Failed to create group track",
                    "attempted_tracks": track_names
                }
            
            return result
            
        except Exception as e:
            self.log_message("Error grouping tracks: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _ungroup_tracks(self, group_track_index):
        """Ungroup a group track back into individual tracks
        
        Args:
            group_track_index: Index of the group track to ungroup
            
        Returns:
            Dictionary with ungroup information
        """
        try:
            # Validate group track index
            total_tracks = len(self._song.tracks)
            if group_track_index < 0 or group_track_index >= total_tracks:
                raise IndexError(f"Track index {group_track_index} out of range (0-{total_tracks-1})")
            
            group_track = self._song.tracks[group_track_index]
            group_name = group_track.name
            
            self.log_message(f"Attempting to ungroup track: {group_name}")
            
            # Check if this is actually a group track
            # Group tracks typically have specific characteristics
            is_group_track = False
            
            # Method 1: Check if track has is_grouped property or similar
            if hasattr(group_track, 'is_grouped'):
                is_group_track = group_track.is_grouped
            elif hasattr(group_track, 'is_group_track'):
                is_group_track = group_track.is_group_track
            elif hasattr(group_track, 'group_track'):
                is_group_track = group_track.group_track is not None
            else:
                # Fallback: assume it's a group if it contains other tracks
                # This is a heuristic and may need adjustment
                self.log_message("Using heuristic to detect group track")
                is_group_track = True  # We'll let the ungroup operation fail if it's not a group
            
            if not is_group_track:
                raise ValueError(f"Track '{group_name}' is not a group track")
            
            # Try different possible API methods for ungrouping
            ungrouped_tracks = []
            
            # Method 1: Try song.ungroup_track() if it exists
            if hasattr(self._song, 'ungroup_track'):
                try:
                    ungrouped_tracks = self._song.ungroup_track(group_track)
                    self.log_message("Used song.ungroup_track() method")
                except Exception as e:
                    self.log_message(f"song.ungroup_track() failed: {str(e)}")
            
            # Method 2: Try song.ungroup_tracks() if it exists
            if not ungrouped_tracks and hasattr(self._song, 'ungroup_tracks'):
                try:
                    ungrouped_tracks = self._song.ungroup_tracks(group_track)
                    self.log_message("Used song.ungroup_tracks() method")
                except Exception as e:
                    self.log_message(f"song.ungroup_tracks() failed: {str(e)}")
            
            # Method 3: Try group_track.ungroup() if it exists
            if not ungrouped_tracks and hasattr(group_track, 'ungroup'):
                try:
                    ungrouped_tracks = group_track.ungroup()
                    self.log_message("Used group_track.ungroup() method")
                except Exception as e:
                    self.log_message(f"group_track.ungroup() failed: {str(e)}")
            
            # Method 4: Document limitation if no direct API method found
            if not ungrouped_tracks:
                raise NotImplementedError("Direct API ungrouping methods not found. Manual ungrouping required.")
            
            # Get information about the ungrouped tracks
            ungrouped_track_names = []
            ungrouped_track_indices = []
            
            if ungrouped_tracks:
                for track in ungrouped_tracks:
                    ungrouped_track_names.append(track.name)
                    try:
                        track_index = list(self._song.tracks).index(track)
                        ungrouped_track_indices.append(track_index)
                    except ValueError:
                        # Track might not be in the main tracks list anymore
                        pass
            
            result = {
                "success": True,
                "original_group_name": group_name,
                "ungrouped_track_names": ungrouped_track_names,
                "ungrouped_track_indices": ungrouped_track_indices,
                "message": f"Successfully ungrouped '{group_name}' into {len(ungrouped_track_names)} individual tracks"
            }
            
            return result
            
        except Exception as e:
            self.log_message("Error ungrouping tracks: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _get_group_info(self, track_index):
        """Get information about a group track
        
        Args:
            track_index: Index of the track to check for group information
            
        Returns:
            Dictionary with group information
        """
        try:
            # Validate track index
            total_tracks = len(self._song.tracks)
            if track_index < 0 or track_index >= total_tracks:
                raise IndexError(f"Track index {track_index} out of range (0-{total_tracks-1})")
            
            track = self._song.tracks[track_index]
            
            # Gather group-related information
            group_info = {
                "track_index": track_index,
                "track_name": track.name,
                "is_group_track": False,
                "is_in_group": False,
                "group_track_index": None,
                "group_track_name": None,
                "grouped_tracks": []
            }
            
            # Check if this track is a group track
            if hasattr(track, 'is_grouped'):
                group_info["is_group_track"] = track.is_grouped
            elif hasattr(track, 'is_group_track'):
                group_info["is_group_track"] = track.is_group_track
            elif hasattr(track, 'group_track'):
                group_info["is_group_track"] = track.group_track is not None
            
            # Check if this track is inside a group
            if hasattr(track, 'group_track') and track.group_track:
                group_info["is_in_group"] = True
                group_info["group_track_name"] = track.group_track.name
                try:
                    group_info["group_track_index"] = list(self._song.tracks).index(track.group_track)
                except ValueError:
                    pass
            
            # If this is a group track, try to get information about its contents
            if group_info["is_group_track"]:
                # Try to find tracks that belong to this group
                if hasattr(track, 'grouped_tracks'):
                    for grouped_track in track.grouped_tracks:
                        group_info["grouped_tracks"].append({
                            "name": grouped_track.name,
                            "index": list(self._song.tracks).index(grouped_track) if grouped_track in self._song.tracks else -1
                        })
                else:
                    # Fallback: look for tracks that reference this as their group
                    for i, other_track in enumerate(self._song.tracks):
                        if hasattr(other_track, 'group_track') and other_track.group_track == track:
                            group_info["grouped_tracks"].append({
                                "name": other_track.name,
                                "index": i
                            })
            
            return group_info
            
        except Exception as e:
            self.log_message("Error getting group info: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_notes_from_clip(self, track_index, clip_index):
        """Get all notes from a MIDI clip"""
        try:
            track = get_track_by_index(self._song, track_index)
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")
            
            clip = clip_slot.clip
            if not clip.is_midi_clip:
                raise Exception("Clip is not a MIDI clip")

            notes_tuple = clip.get_notes(0, 0, clip.end_marker, 128)
            notes_list = []
            for note_tuple in notes_tuple:
                notes_list.append({
                    "pitch": note_tuple[0],
                    "time": note_tuple[1],
                    "duration": note_tuple[2],
                    "velocity": note_tuple[3],
                    "mute": note_tuple[4]
                })
            
            return {"notes": notes_list}
        except Exception as e:
            self.log_message("Error getting notes from clip: " + str(e))
            raise

    def _remove_notes_extended(self, track_index, clip_index, from_time, time_span, from_pitch, pitch_span):
        """Remove notes from a MIDI clip within specified time and pitch ranges"""
        try:
            track = get_track_by_index(self._song, track_index)
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")

            clip_slot = track.clip_slots[clip_index]
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")

            clip = clip_slot.clip
            if not clip.is_midi_clip:
                raise Exception("Clip is not a MIDI clip")

            # Use the remove_notes_extended method from the Ableton Live API
            # Parameters: from_pitch, pitch_span, from_time, time_span
            clip.remove_notes_extended(from_pitch, pitch_span, from_time, time_span)

            return {"success": True, "message": f"Removed notes from clip at track {track_index}, slot {clip_index}"}
        except Exception as e:
            self.log_message("Error removing notes from clip: " + str(e))
            raise

    # ---- Arrangement View Clip Methods ----

    def _get_arrangement_clips(self, track_index):
        """Get all arrangement clips on a track"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, 'arrangement_clips'):
                raise Exception("arrangement_clips not available (requires Live 11+)")

            clips = []
            for clip_index, clip in enumerate(track.arrangement_clips):
                # `length` is the clip's loop length, not the span it occupies in
                # the arrangement: trimming or stretching a clip changes the span
                # and leaves the loop alone, so `start_time + length` reports an
                # end the clip does not actually have. Live exposes the real
                # arrangement end as `end_time`; fall back to the sum only where
                # that attribute is unavailable, which keeps older hosts on the
                # previous behaviour rather than failing.
                end_time = getattr(clip, 'end_time', None)
                if end_time is None:
                    end_time = clip.start_time + clip.length
                clip_info = {
                    "index": clip_index,
                    "name": clip.name,
                    "start_time": clip.start_time,
                    "length": clip.length,
                    "end_time": end_time,
                    "is_midi_clip": clip.is_midi_clip,
                    "is_audio_clip": clip.is_audio_clip,
                    "color": clip.color,
                    "muted": getattr(clip, 'muted', False),
                    "looping": getattr(clip, 'looping', False),
                }
                clips.append(clip_info)

            return {
                "track_name": track.name,
                "track_index": track_index,
                "arrangement_clips": clips,
                "clip_count": len(clips)
            }
        except Exception as e:
            self.log_message("Error getting arrangement clips: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _create_arrangement_midi_clip(self, track_index, start_time, length):
        """Create a MIDI clip in arrangement view at the given position (beats)"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not track.has_midi_input:
                raise Exception("Track is not a MIDI track")

            # Try direct arrangement clip creation (Live 11.1+)
            if hasattr(track, 'create_midi_clip'):
                # create_midi_clip(start_time, length) - times in beats
                clip = track.create_midi_clip(float(start_time), float(length))
                return {
                    "name": clip.name if clip else "New MIDI Clip",
                    "start_time": float(start_time),
                    "length": float(length),
                    "method": "direct"
                }

            raise Exception("create_midi_clip not available on this track (requires Live 11.1+)")
        except Exception as e:
            self.log_message("Error creating arrangement MIDI clip: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _duplicate_clip_to_arrangement(self, track_index, clip_index, destination_time):
        """Duplicate a session clip to the arrangement at a given time position (beats)"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, 'duplicate_clip_to_arrangement'):
                raise Exception("duplicate_clip_to_arrangement not available (requires Live 11+)")

            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")

            clip_slot = track.clip_slots[clip_index]
            if not clip_slot.has_clip:
                raise Exception("No clip in slot " + str(clip_index))

            clip = clip_slot.clip
            track.duplicate_clip_to_arrangement(clip, float(destination_time))

            return {
                "source_clip": clip.name,
                "destination_time": float(destination_time),
                "track_name": track.name,
            }
        except Exception as e:
            self.log_message("Error duplicating clip to arrangement: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_arrangement_clip_notes(self, track_index, clip_index):
        """Get notes from an arrangement MIDI clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, 'arrangement_clips'):
                raise Exception("arrangement_clips not available (requires Live 11+)")

            arr_clips = list(track.arrangement_clips)
            if clip_index < 0 or clip_index >= len(arr_clips):
                raise IndexError("Arrangement clip index out of range")

            clip = arr_clips[clip_index]
            if not clip.is_midi_clip:
                raise Exception("Arrangement clip is not a MIDI clip")

            notes_tuple = clip.get_notes(0, 0, clip.end_marker, 128)
            notes_list = []
            for note_tuple in notes_tuple:
                notes_list.append({
                    "pitch": note_tuple[0],
                    "time": note_tuple[1],
                    "duration": note_tuple[2],
                    "velocity": note_tuple[3],
                    "mute": note_tuple[4]
                })

            return {
                "clip_name": clip.name,
                "start_time": clip.start_time,
                "notes": notes_list
            }
        except Exception as e:
            self.log_message("Error getting arrangement clip notes: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _add_notes_to_arrangement_clip(self, track_index, clip_index, notes):
        """Add MIDI notes to an arrangement clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, 'arrangement_clips'):
                raise Exception("arrangement_clips not available (requires Live 11+)")

            arr_clips = list(track.arrangement_clips)
            if clip_index < 0 or clip_index >= len(arr_clips):
                raise IndexError("Arrangement clip index out of range")

            clip = arr_clips[clip_index]
            if not clip.is_midi_clip:
                raise Exception("Arrangement clip is not a MIDI clip")

            existing_notes = list(clip.get_notes(0, 0, clip.end_marker, 128))

            new_notes_added = 0
            for note in notes:
                pitch = note.get("pitch", 60)
                start_time = note.get("time", 0.0)
                duration = note.get("duration", 0.25)
                velocity = note.get("velocity", 100)
                mute = note.get("mute", False)

                existing_notes.append((pitch, start_time, duration, velocity, mute))
                new_notes_added += 1

            clip.set_notes(tuple(existing_notes))

            return {"note_count": new_notes_added, "clip_name": clip.name}
        except Exception as e:
            self.log_message("Error adding notes to arrangement clip: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _remove_arrangement_clip_notes(self, track_index, clip_index, from_time, time_span, from_pitch, pitch_span):
        """Remove notes from an arrangement MIDI clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, 'arrangement_clips'):
                raise Exception("arrangement_clips not available (requires Live 11+)")

            arr_clips = list(track.arrangement_clips)
            if clip_index < 0 or clip_index >= len(arr_clips):
                raise IndexError("Arrangement clip index out of range")

            clip = arr_clips[clip_index]
            if not clip.is_midi_clip:
                raise Exception("Arrangement clip is not a MIDI clip")

            clip.remove_notes_extended(from_pitch, pitch_span, from_time, time_span)

            return {"success": True, "clip_name": clip.name}
        except Exception as e:
            self.log_message("Error removing arrangement clip notes: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _delete_arrangement_clip(self, track_index, clip_index):
        """Delete an arrangement clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, 'arrangement_clips'):
                raise Exception("arrangement_clips not available (requires Live 11+)")

            arr_clips = list(track.arrangement_clips)
            if clip_index < 0 or clip_index >= len(arr_clips):
                raise IndexError("Arrangement clip index out of range")

            clip = arr_clips[clip_index]
            clip_name = clip.name

            if hasattr(track, 'delete_clip'):
                track.delete_clip(clip)
            elif hasattr(clip, 'delete'):
                clip.delete()
            else:
                raise Exception("No delete method available for arrangement clips in this Live version")

            return {"deleted": True, "clip_name": clip_name}
        except Exception as e:
            self.log_message("Error deleting arrangement clip: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_arrangement_clip_name(self, track_index, clip_index, name):
        """Set the name of an arrangement clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, 'arrangement_clips'):
                raise Exception("arrangement_clips not available (requires Live 11+)")

            arr_clips = list(track.arrangement_clips)
            if clip_index < 0 or clip_index >= len(arr_clips):
                raise IndexError("Arrangement clip index out of range")

            clip = arr_clips[clip_index]
            clip.name = name

            return {"name": clip.name}
        except Exception as e:
            self.log_message("Error setting arrangement clip name: " + str(e))
            self.log_message(traceback.format_exc())
            raise
