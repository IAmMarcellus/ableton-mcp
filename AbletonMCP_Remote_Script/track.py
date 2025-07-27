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
