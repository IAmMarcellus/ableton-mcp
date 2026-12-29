"""Exercise the actual Session and Arrangement handlers on small in-memory clips."""

from unittest.mock import Mock

import pytest

from AbletonMCP_Remote_Script.automation import AutomationMixin
from AbletonMCP_Remote_Script.track import TrackMixin
from tests.helpers.live import FakeClip, FakeClipSlot, FakeSong, FakeTrack


class Surface(TrackMixin, AutomationMixin):
    def __init__(self, clip):
        self.slot = FakeClipSlot(clip)
        self.track = FakeTrack(clip_slots=[self.slot])
        self.track.arrangement_clips = [clip]
        self._song = FakeSong([self.track])
        self.log_message = Mock()


@pytest.mark.parametrize("view", ["session", "arrangement"])
def test_note_reads_and_appends_preserve_existing_data(view):
    clip = FakeClip()
    clip.start_time = 4.0
    clip.end_marker = 3.5
    existing = (38, 1.0, 0.5, 54, True)
    clip.get_notes = Mock(return_value=(existing,))
    clip.set_notes = Mock()
    surface = Surface(clip)
    new = {"pitch": 44, "time": 0.5, "duration": 0.25, "velocity": 100}
    if view == "session":
        result = surface._get_notes_from_clip(0, 0)
        added = surface._add_notes_to_clip(0, 0, [new])
        assert added == {"note_count": 1}
    else:
        result = surface._get_arrangement_clip_notes(0, 0)
        assert result["clip_name"] == clip.name and result["start_time"] == clip.start_time
        added = surface._add_notes_to_arrangement_clip(0, 0, [new])
        assert added == {"note_count": 1, "clip_name": clip.name}
    assert result["notes"] == [
        {"pitch": 38, "time": 1.0, "duration": 0.5, "velocity": 54, "mute": True}
    ]
    clip.get_notes.assert_called_with(0, 0, 3.5, 128)
    clip.set_notes.assert_called_once_with((existing, (44, 0.5, 0.25, 100, False)))


@pytest.mark.parametrize("index", [-1, True, False, 1])
def test_slot_lookup_rejects_invalid_indices_before_firing(index):
    surface = Surface(FakeClip())
    with pytest.raises((IndexError, TypeError), match="Clip index"):
        surface._fire_clip(0, index)
    assert not surface.slot.fired


def test_disappearing_clip_prevents_fire_copy_and_automation():
    surface = Surface(None)
    surface.slot.has_clip = True
    surface.track.duplicate_clip_to_arrangement = Mock()
    surface._get_device_and_parameter = Mock()
    with pytest.raises(ValueError, match="No clip in slot"):
        surface._fire_clip(0, 0)
    with pytest.raises(ValueError, match="No clip in slot 0"):
        surface._duplicate_clip_to_arrangement(0, 0, 1.0)
    with pytest.raises(ValueError, match="No clip found at index 0"):
        surface._clear_clip_envelope(0, 0, "Mixer", "Volume")
    assert not surface.slot.fired
    surface.track.duplicate_clip_to_arrangement.assert_not_called()
    surface._get_device_and_parameter.assert_not_called()


def test_created_clip_can_be_named_and_looped():
    surface = Surface(None)
    assert surface._create_clip(0, 0, 3.5) == {"name": "Clip", "length": 3.5}
    assert surface._set_clip_name(0, 0, "Intro") == {"name": "Intro"}
    assert surface._set_clip_loop(0, 0, True) == {"loop": True}
    assert surface._set_clip_length(0, 0, 2.5)["loop_end"] == 2.5
    with pytest.raises(ValueError, match="already has a clip"):
        surface._create_clip(0, 0, 2.5)
