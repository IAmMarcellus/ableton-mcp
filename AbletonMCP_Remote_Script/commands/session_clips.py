"""Session slot lookup and clip edits shared by the Live handlers."""

from typing import TYPE_CHECKING

from ..host import LIVE_API_ERRORS, LiveHost, Payload
from ..utils import get_track_by_index, validate_index

if TYPE_CHECKING:
    from live_host import Clip, ClipSlot, Track


def slot_at(track: "Track", index: int) -> "ClipSlot":
    validate_index(index, "Clip index")
    if index >= len(track.clip_slots):
        raise IndexError("Clip index out of range")
    return track.clip_slots[index]


def require_clip(slot: "ClipSlot", message: str = "No clip in slot") -> "Clip":
    """Live may invalidate the clip reference between checking a slot and reading it."""
    clip = slot.clip if slot.has_clip else None
    if clip is None:
        raise ValueError(message)
    return clip


class SessionClipsMixin(LiveHost):
    def _session_slot(self, track_index: int, clip_index: int) -> "ClipSlot":
        return slot_at(get_track_by_index(self._song, track_index), clip_index)

    def _create_clip(self, track_index: int, clip_index: int, length: float) -> Payload:
        slot = self._session_slot(track_index, clip_index)
        if slot.has_clip:
            raise ValueError("Clip slot already has a clip")
        slot.create_clip(length)
        clip = require_clip(slot)
        return {"name": clip.name, "length": clip.length}

    def _set_clip_name(self, track_index: int, clip_index: int, name: str) -> Payload:
        clip = require_clip(self._session_slot(track_index, clip_index))
        clip.name = name
        return {"name": clip.name}

    def _set_clip_length(self, track_index: int, clip_index: int, length: float) -> Payload:
        """Live's end marker and loop end are measured in beats."""
        clip = require_clip(self._session_slot(track_index, clip_index))
        if not clip.is_midi_clip:
            raise ValueError("Clip is not a MIDI clip")
        clip.end_marker = float(length)
        try:
            if clip.looping:
                clip.loop_end = float(length)
        except LIVE_API_ERRORS:
            # Some host versions expose loop end as a read-only property.
            pass
        return {
            "length": clip.length,
            "end_marker": clip.end_marker,
            "loop_end": getattr(clip, "loop_end", clip.end_marker),
        }

    def _set_clip_loop(self, track_index: int, clip_index: int, loop: object) -> Payload:
        clip = require_clip(self._session_slot(track_index, clip_index))
        clip.looping = bool(loop)
        return {"loop": clip.looping}

    def _fire_clip(self, track_index: int, clip_index: int) -> Payload:
        slot = self._session_slot(track_index, clip_index)
        require_clip(slot)
        slot.fire()
        return {"fired": True}

    def _stop_clip(self, track_index: int, clip_index: int) -> Payload:
        self._session_slot(track_index, clip_index).stop()
        return {"stopped": True}
