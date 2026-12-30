"""Live tracks operations."""

import traceback
from typing import TYPE_CHECKING

from ..host import DeviceClient, LiveObject, Payload
from ..utils import get_track_by_index, linear_to_db, validate_index
from .session_clips import require_clip


class TracksMixin(DeviceClient):
    if TYPE_CHECKING:

        def _count_pad_devices(self, pad: LiveObject) -> int: ...

    def _get_track_info(self, track_index: int) -> Payload:
        """Get information about a track"""
        try:
            track = get_track_by_index(self._song, track_index)

            # Get clip slots
            clip_slots = []
            for slot_index, slot in enumerate(track.clip_slots):
                clip_info = None
                if slot.has_clip:
                    clip = require_clip(slot)
                    clip_info = {
                        "name": clip.name,
                        "length": clip.length,
                        "is_playing": clip.is_playing,
                        "is_recording": clip.is_recording,
                        "color": clip.color,
                    }

                clip_slots.append(
                    {"index": slot_index, "has_clip": slot.has_clip, "clip": clip_info}
                )

            # Get devices
            devices = []
            for device_index, device in enumerate(track.devices):
                device_info = {
                    "index": device_index,
                    "name": device.name,
                    "class_name": device.class_name,
                    "type": self._get_device_type(device),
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
                "is_return_track": is_return_track,
            }

            # Add arm property only for regular tracks (not return tracks)
            if not is_return_track:
                track_info["arm"] = track.arm if getattr(track, "can_be_armed", True) else False

            return track_info
        except Exception as e:
            self.log_message("Error getting track info: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _validate_insertion_index(self, index: int) -> None:
        validate_index(index, "Track insertion index", allow_append=True)
        if index > len(self._song.tracks):
            raise IndexError("Track insertion index out of range")

    def _create_midi_track(self, index: int, name: str = "") -> Payload:
        """Create a new MIDI track at the specified index"""
        try:
            self._validate_insertion_index(index)
            self._song.create_midi_track(index)

            # Get the new track
            new_track_index = len(self._song.tracks) - 1 if index == -1 else index
            new_track = self._song.tracks[new_track_index]

            if name:
                new_track.name = name
            result = {"index": new_track_index, "name": new_track.name}
            return result
        except Exception as e:
            self.log_message("Error creating MIDI track: " + str(e))
            raise

    def _create_audio_track(self, index: int, name: str = "") -> Payload:
        """Create a new audio track at the specified index"""
        try:
            self._validate_insertion_index(index)
            self._song.create_audio_track(index)

            # Get the new track
            new_track_index = len(self._song.tracks) - 1 if index == -1 else index
            new_track = self._song.tracks[new_track_index]

            if name:
                new_track.name = name
            result = {
                "index": new_track_index,
                "name": new_track.name,
                "has_audio_input": new_track.has_audio_input,
                "has_midi_input": new_track.has_midi_input,
            }
            return result
        except Exception as e:
            self.log_message("Error creating audio track: " + str(e))
            raise

    def _create_return_track(self, name: str = "") -> Payload:
        """Create a new return track"""
        try:
            # Create the return track
            self._song.create_return_track()

            # Get the new return track
            new_return_track_index = len(self._song.return_tracks) - 1
            new_return_track = self._song.return_tracks[new_return_track_index]

            if name:
                new_return_track.name = name
            result = {"index": new_return_track_index, "name": new_return_track.name}
            return result
        except Exception as e:
            self.log_message("Error creating return track: " + str(e))
            raise

    def _set_track_name(self, track_index: int, name: str) -> Payload:
        """Set the name of a track"""
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)

            # Set the name
            track.name = name

            result = {"name": track.name}
            return result
        except Exception as e:
            self.log_message("Error setting track name: " + str(e))
            raise

    def _set_track_volume(self, track_index: int, value: float) -> Payload:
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
                "volume_db": linear_to_db(track.mixer_device.volume.value),
            }
            return result
        except Exception as e:
            self.log_message("Error setting track volume: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _arm_track(self, track_index: int, arm_state: bool = True) -> Payload:
        """Arm or disarm a track for recording"""
        try:
            track = get_track_by_index(self._song, track_index)

            # Check if this is a return track (return tracks can't be armed)
            is_return_track = track_index >= len(self._song.tracks)
            if is_return_track:
                raise ValueError("Cannot arm return tracks for recording")

            if not hasattr(track, "arm") or not getattr(track, "can_be_armed", True):
                raise ValueError("Track does not support arming")
            # Set the arm state
            track.arm = arm_state

            result = {
                "track_name": track.name,
                "track_index": track_index,
                "armed": track.arm,
                "has_audio_input": track.has_audio_input,
                "has_midi_input": track.has_midi_input,
            }
            return result
        except Exception as e:
            self.log_message("Error arming track: " + str(e))
            raise

    def _set_track_mute(self, track_index: int, muted: bool) -> Payload:
        track = get_track_by_index(self._song, track_index)
        if not hasattr(track, "mute"):
            raise ValueError("Track does not support mute")
        track.mute = muted
        return {"track_index": track_index, "mute": track.mute}

    def _set_track_solo(self, track_index: int, solo: bool) -> Payload:
        track = get_track_by_index(self._song, track_index)
        if not hasattr(track, "solo"):
            raise ValueError("Track does not support solo")
        track.solo = solo
        return {"track_index": track_index, "solo": track.solo}

    def _set_track_pan(self, track_index: int, pan: float) -> Payload:
        if isinstance(pan, bool) or not isinstance(pan, (float, int)) or not -1 <= pan <= 1:
            raise ValueError("pan must be between -1 and 1")
        track = get_track_by_index(self._song, track_index)
        panning = getattr(getattr(track, "mixer_device", None), "panning", None)
        if (
            panning is None
            or not hasattr(panning, "value")
            or not getattr(panning, "is_enabled", True)
        ):
            raise ValueError("Track does not support panning")
        panning.value = pan
        return {"track_index": track_index, "pan": panning.value}
