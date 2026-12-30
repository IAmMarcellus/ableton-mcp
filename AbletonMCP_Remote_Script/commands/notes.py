"""Read and write Live note tuples for both clip views, in beats."""

from typing import TYPE_CHECKING, List

from ..host import LiveHost, Payload
from ..production_midi import check_clip_type
from ..utils import get_track_by_index
from .arrangement import arrangement_clip_at
from .session_clips import require_clip, slot_at

if TYPE_CHECKING:
    from live_host import Clip


def _read_notes(clip: "Clip") -> List[Payload]:
    return [
        {"pitch": pitch, "time": start, "duration": duration, "velocity": velocity, "mute": mute}
        for pitch, start, duration, velocity, mute in clip.get_notes(0, 0, clip.end_marker, 128)
    ]


def _append_notes(clip: "Clip", notes: List[Payload]) -> int:
    check_clip_type(clip)
    combined = list(clip.get_notes(0, 0, clip.end_marker, 128))
    for note in notes:
        combined.append(
            (
                note.get("pitch", 60),
                note.get("time", 0.0),
                note.get("duration", 0.25),
                note.get("velocity", 100),
                note.get("mute", False),
            )
        )
    clip.set_notes(tuple(combined))
    return len(notes)


class NotesMixin(LiveHost):
    def _session_midi_clip(self, track_index: int, clip_index: int) -> "Clip":
        track = get_track_by_index(self._song, track_index)
        clip = require_clip(slot_at(track, clip_index))
        if not clip.is_midi_clip:
            raise ValueError("Clip is not a MIDI clip")
        return clip

    def _arrangement_midi_clip(self, track_index: int, clip_index: int) -> "Clip":
        track = get_track_by_index(self._song, track_index)
        clip = arrangement_clip_at(track, clip_index)
        if not clip.is_midi_clip:
            raise ValueError("Arrangement clip is not a MIDI clip")
        return clip

    def _get_notes_from_clip(self, track_index: int, clip_index: int) -> Payload:
        return {"notes": _read_notes(self._session_midi_clip(track_index, clip_index))}

    def _get_arrangement_clip_notes(self, track_index: int, clip_index: int) -> Payload:
        clip = self._arrangement_midi_clip(track_index, clip_index)
        return {"clip_name": clip.name, "start_time": clip.start_time, "notes": _read_notes(clip)}

    def _add_notes_to_clip(
        self, track_index: int, clip_index: int, notes: List[Payload]
    ) -> Payload:
        clip = self._session_midi_clip(track_index, clip_index)
        return {"note_count": _append_notes(clip, notes)}

    def _add_notes_to_arrangement_clip(
        self, track_index: int, clip_index: int, notes: List[Payload]
    ) -> Payload:
        clip = self._arrangement_midi_clip(track_index, clip_index)
        return {"note_count": _append_notes(clip, notes), "clip_name": clip.name}

    def _remove_notes_extended(
        self,
        track_index: int,
        clip_index: int,
        from_time: float,
        time_span: float,
        from_pitch: int,
        pitch_span: int,
    ) -> Payload:
        clip = self._session_midi_clip(track_index, clip_index)
        check_clip_type(clip)
        clip.remove_notes_extended(from_pitch, pitch_span, from_time, time_span)
        return {
            "success": True,
            "message": f"Removed notes from clip at track {track_index}, slot {clip_index}",
        }

    def _remove_arrangement_clip_notes(
        self,
        track_index: int,
        clip_index: int,
        from_time: float,
        time_span: float,
        from_pitch: int,
        pitch_span: int,
    ) -> Payload:
        clip = self._arrangement_midi_clip(track_index, clip_index)
        check_clip_type(clip)
        clip.remove_notes_extended(from_pitch, pitch_span, from_time, time_span)
        return {"success": True, "clip_name": clip.name}
