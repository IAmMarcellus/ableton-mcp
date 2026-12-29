"""Live arrangement operations."""

import traceback
from typing import List

from ..host import LiveHost, Payload
from ..utils import get_track_by_index


class ArrangementMixin(LiveHost):
    def _get_arrangement_clips(self, track_index: int) -> Payload:
        """Get all arrangement clips on a track"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, "arrangement_clips"):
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
                end_time = getattr(clip, "end_time", None)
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
                    "muted": getattr(clip, "muted", False),
                    "looping": getattr(clip, "looping", False),
                }
                clips.append(clip_info)

            return {
                "track_name": track.name,
                "track_index": track_index,
                "arrangement_clips": clips,
                "clip_count": len(clips),
            }
        except Exception as e:
            self.log_message("Error getting arrangement clips: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _create_arrangement_midi_clip(
        self, track_index: int, start_time: float, length: float
    ) -> Payload:
        """Create a MIDI clip in arrangement view at the given position (beats)"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not track.has_midi_input:
                raise Exception("Track is not a MIDI track")

            # Try direct arrangement clip creation (Live 11.1+)
            if hasattr(track, "create_midi_clip"):
                # create_midi_clip(start_time, length) - times in beats
                clip = track.create_midi_clip(float(start_time), float(length))
                return {
                    "name": clip.name if clip else "New MIDI Clip",
                    "start_time": float(start_time),
                    "length": float(length),
                    "method": "direct",
                }

            raise Exception("create_midi_clip not available on this track (requires Live 11.1+)")
        except Exception as e:
            self.log_message("Error creating arrangement MIDI clip: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _duplicate_clip_to_arrangement(
        self, track_index: int, clip_index: int, destination_time: float
    ) -> Payload:
        """Duplicate a session clip to the arrangement at a given time position (beats)"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, "duplicate_clip_to_arrangement"):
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

    def _get_arrangement_clip_notes(self, track_index: int, clip_index: int) -> Payload:
        """Get notes from an arrangement MIDI clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, "arrangement_clips"):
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
                notes_list.append(
                    {
                        "pitch": note_tuple[0],
                        "time": note_tuple[1],
                        "duration": note_tuple[2],
                        "velocity": note_tuple[3],
                        "mute": note_tuple[4],
                    }
                )

            return {"clip_name": clip.name, "start_time": clip.start_time, "notes": notes_list}
        except Exception as e:
            self.log_message("Error getting arrangement clip notes: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _add_notes_to_arrangement_clip(
        self, track_index: int, clip_index: int, notes: List[Payload]
    ) -> Payload:
        """Add MIDI notes to an arrangement clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, "arrangement_clips"):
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

    def _remove_arrangement_clip_notes(
        self,
        track_index: int,
        clip_index: int,
        from_time: float,
        time_span: float,
        from_pitch: int,
        pitch_span: int,
    ) -> Payload:
        """Remove notes from an arrangement MIDI clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, "arrangement_clips"):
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

    def _delete_arrangement_clip(self, track_index: int, clip_index: int) -> Payload:
        """Delete an arrangement clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, "arrangement_clips"):
                raise Exception("arrangement_clips not available (requires Live 11+)")

            arr_clips = list(track.arrangement_clips)
            if clip_index < 0 or clip_index >= len(arr_clips):
                raise IndexError("Arrangement clip index out of range")

            clip = arr_clips[clip_index]
            clip_name = clip.name

            if hasattr(track, "delete_clip"):
                track.delete_clip(clip)
            elif hasattr(clip, "delete"):
                clip.delete()
            else:
                raise Exception(
                    "No delete method available for arrangement clips in this Live version"
                )

            return {"deleted": True, "clip_name": clip_name}
        except Exception as e:
            self.log_message("Error deleting arrangement clip: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_arrangement_clip_name(self, track_index: int, clip_index: int, name: str) -> Payload:
        """Set the name of an arrangement clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, "arrangement_clips"):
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
