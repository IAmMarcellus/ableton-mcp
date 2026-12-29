"""Live session clips operations."""

from typing import List

from ..host import LIVE_API_ERRORS, LiveHost, Payload
from ..utils import get_track_by_index


class SessionClipsMixin(LiveHost):
    def _create_clip(self, track_index: int, clip_index: int, length: float) -> Payload:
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

            result = {"name": clip_slot.clip.name, "length": clip_slot.clip.length}
            return result
        except Exception as e:
            self.log_message("Error creating clip: " + str(e))
            raise

    def _add_notes_to_clip(
        self, track_index: int, clip_index: int, notes: List[Payload]
    ) -> Payload:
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

            result = {"note_count": new_notes_added}
            return result
        except Exception as e:
            self.log_message("Error adding notes to clip: " + str(e))
            raise

    def _set_clip_name(self, track_index: int, clip_index: int, name: str) -> Payload:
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

            result = {"name": clip_slot.clip.name}
            return result
        except Exception as e:
            self.log_message("Error setting clip name: " + str(e))
            raise

    def _set_clip_length(self, track_index: int, clip_index: int, length: float) -> Payload:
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
            except LIVE_API_ERRORS:
                pass

            return {
                "length": clip.length,
                "end_marker": clip.end_marker,
                "loop_end": getattr(clip, "loop_end", clip.end_marker),
            }
        except Exception as e:
            self.log_message("Error setting clip length: " + str(e))
            raise

    def _set_clip_loop(self, track_index: int, clip_index: int, loop: object) -> Payload:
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

    def _fire_clip(self, track_index: int, clip_index: int) -> Payload:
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

            result = {"fired": True}
            return result
        except Exception as e:
            self.log_message("Error firing clip: " + str(e))
            raise

    def _stop_clip(self, track_index: int, clip_index: int) -> Payload:
        """Stop a clip"""
        try:
            # Get the track using the helper function that handles return tracks
            track = get_track_by_index(self._song, track_index)

            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")

            clip_slot = track.clip_slots[clip_index]

            clip_slot.stop()

            result = {"stopped": True}
            return result
        except Exception as e:
            self.log_message("Error stopping clip: " + str(e))
            raise

    def _get_notes_from_clip(self, track_index: int, clip_index: int) -> Payload:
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
                notes_list.append(
                    {
                        "pitch": note_tuple[0],
                        "time": note_tuple[1],
                        "duration": note_tuple[2],
                        "velocity": note_tuple[3],
                        "mute": note_tuple[4],
                    }
                )

            return {"notes": notes_list}
        except Exception as e:
            self.log_message("Error getting notes from clip: " + str(e))
            raise

    def _remove_notes_extended(
        self,
        track_index: int,
        clip_index: int,
        from_time: float,
        time_span: float,
        from_pitch: int,
        pitch_span: int,
    ) -> Payload:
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

            return {
                "success": True,
                "message": f"Removed notes from clip at track {track_index}, slot {clip_index}",
            }
        except Exception as e:
            self.log_message("Error removing notes from clip: " + str(e))
            raise

    # ---- Arrangement View Clip Methods ----
