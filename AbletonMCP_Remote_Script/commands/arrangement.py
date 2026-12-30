"""Live arrangement operations."""

import traceback
from typing import TYPE_CHECKING

from ..host import LiveHost, Payload
from ..utils import get_track_by_index, validate_index
from .session_clips import require_clip, slot_at

if TYPE_CHECKING:
    from live_host import Clip, Track


def arrangement_clip_at(track: "Track", index: int) -> "Clip":
    if not hasattr(track, "arrangement_clips"):
        raise RuntimeError("arrangement_clips not available (requires Live 11+)")
    validate_index(index, "Arrangement clip index")
    clips = track.arrangement_clips
    if index >= len(clips):
        raise IndexError("Arrangement clip index out of range")
    return clips[index]


class ArrangementMixin(LiveHost):
    def _get_arrangement_clips(self, track_index: int) -> Payload:
        """Get all arrangement clips on a track"""
        try:
            track = get_track_by_index(self._song, track_index)

            if not hasattr(track, "arrangement_clips"):
                raise RuntimeError("arrangement_clips not available (requires Live 11+)")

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
                raise ValueError("Track is not a MIDI track")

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

            raise RuntimeError("create_midi_clip not available on this track (requires Live 11.1+)")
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
                raise RuntimeError(
                    "duplicate_clip_to_arrangement not available (requires Live 11+)"
                )

            clip = require_clip(slot_at(track, clip_index), f"No clip in slot {clip_index}")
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

    def _delete_arrangement_clip(self, track_index: int, clip_index: int) -> Payload:
        """Delete an arrangement clip"""
        try:
            track = get_track_by_index(self._song, track_index)

            clip = arrangement_clip_at(track, clip_index)
            clip_name = clip.name

            if hasattr(track, "delete_clip"):
                track.delete_clip(clip)
            elif hasattr(clip, "delete"):
                clip.delete()
            else:
                raise RuntimeError(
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

            clip = arrangement_clip_at(track, clip_index)
            clip.name = name

            return {"name": clip.name}
        except Exception as e:
            self.log_message("Error setting arrangement clip name: " + str(e))
            self.log_message(traceback.format_exc())
            raise
