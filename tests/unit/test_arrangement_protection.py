"""Direct socket callers cannot overwrite occupied Arrangement spans."""

from types import SimpleNamespace as Obj
from unittest.mock import Mock

import pytest

from AbletonMCP_Remote_Script.commands.arrangement import ArrangementMixin
from AbletonMCP_Remote_Script.dispatch import process_command
from tests.helpers.live import FakeClip, FakeClipSlot, FakeSong, FakeTrack, run_scheduled


@pytest.fixture
def host():
    surface = ArrangementMixin()
    surface.log_message = Mock()
    surface.schedule_message = run_scheduled
    surface._production_instance = "test"
    track = FakeTrack(clip_slots=[FakeClipSlot(FakeClip())])
    track.has_midi_input = True
    track.arrangement_clips = [Obj(start_time=4, end_time=12, length=1)]
    track.create_midi_clip = Mock(return_value=None)
    track.duplicate_clip_to_arrangement = Mock()
    surface._song = FakeSong([track])
    return surface, track


def place(surface, start, length, duplicate):
    if duplicate:
        surface._song.tracks[0].clip_slots[0].clip.length = length
        name, params = "duplicate_clip_to_arrangement", {"destination_time": start}
    else:
        name, params = "create_arrangement_midi_clip", {"start_time": start, "length": length}
    return process_command(surface, {"type": name, "params": params})


@pytest.mark.parametrize("duplicate", [False, True])
@pytest.mark.parametrize(
    "start,length", [(0, 5), (0, 15), (11, 2), (6, 2), (4, 8), (4, 0), (4, float("nan")), (-1, 1)]
)
def test_intersections_and_invalid_spans_are_blocked(host, start, length, duplicate):
    surface, track = host
    assert place(surface, start, length, duplicate)["status"] == "error"
    track.create_midi_clip.assert_not_called()
    track.duplicate_clip_to_arrangement.assert_not_called()


@pytest.mark.parametrize("duplicate", [False, True])
@pytest.mark.parametrize("start", [0, 12])
def test_touching_edges_are_safe(host, start, duplicate):
    surface, _ = host
    info = process_command(surface, {"type": "get_script_info"})["result"]
    assert info["arrangement_no_overwrite"]
    assert place(surface, start, 4, duplicate)["status"] == "success"


@pytest.mark.parametrize(
    "clips", [None, [Obj(start_time=4, length=1)], [Obj(start_time=4, end_time=3)]]
)
def test_incomplete_occupancy_fails_closed(host, clips):
    surface, track = host
    track.arrangement_clips = clips
    assert place(surface, 20, 1, False)["status"] == "error"
    track.create_midi_clip.assert_not_called()


def test_unwarped_audio_length_is_not_a_beat_span(host):
    surface, track = host
    track.clip_slots[0].clip.is_midi_clip = False
    track.clip_slots[0].clip.warping = False
    assert place(surface, 20, 1, True)["status"] == "error"
    track.duplicate_clip_to_arrangement.assert_not_called()


@pytest.mark.parametrize("duplicate", [False, True])
def test_deletion_consent_never_allows_implicit_replacement(host, duplicate, monkeypatch, tmp_path):
    surface, track = host
    config = tmp_path / "policy.json"
    config.write_text('{"allow":{"delete":true},"saved_set_allow":{"delete":true}}')
    monkeypatch.setenv("ABLETON_MCP_SAFETY_CONFIG", str(config))
    info = process_command(surface, {"type": "get_script_info"})["result"]
    assert info["permissions"]["delete"] is True
    assert place(surface, 0, 15, duplicate)["status"] == "error"
    track.create_midi_clip.assert_not_called()
    track.duplicate_clip_to_arrangement.assert_not_called()
    track.arrangement_clips.clear()
    assert place(surface, 0, 15, duplicate)["status"] == "success"


def test_short_occupancy_read_cannot_authorize_placement(host):
    class IncompleteClips(list):
        def __len__(self):
            return super().__len__() + 1

    surface, track = host
    track.arrangement_clips = IncompleteClips()
    assert place(surface, 20, 4, False)["status"] == "error"
    track.create_midi_clip.assert_not_called()
