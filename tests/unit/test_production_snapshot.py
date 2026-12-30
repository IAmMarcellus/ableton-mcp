"""Bounded, read-only snapshots distinguish unknown data from a verified empty view."""

from types import SimpleNamespace as Obj

import pytest

from AbletonMCP_Remote_Script.production_mixer import get_mixer_state
from AbletonMCP_Remote_Script.production_read import get_session_snapshot


def host(*tracks):
    song = Obj(
        tracks=tracks,
        return_tracks=[Obj(name="Verb"), Obj(name="Delay")],
        master_track=Obj(name="Master"),
        scenes=[],
        cue_points=[],
    )
    return Obj(_song=song, _production_instance="snap")


def snapshot(surface, **params):
    steps = get_session_snapshot(surface, params)
    for _ in range(260):
        try:
            assert next(steps) is None
        except StopIteration as completed:
            return completed.value
    pytest.fail("unbounded snapshot")


def test_return_track_addresses_use_full_regular_track_count_on_every_page():
    surface = host(*(Obj() for _ in range(7)))
    result = snapshot(surface, offset=1, limit=1)
    assert result["return_track_count"] == 2
    track = result["return_tracks"][0]
    assert track["track_type"] == "return"
    assert track["track_index"] == 1
    assert track["global_track_index"] == 8
    assert result["tracks"][0]["global_track_index"] == 1
    assert "global_track_index" not in result["master_track"]
    for address in [{"track_index": 1, "track_type": "return"}, {"track_index": 8}]:
        assert get_mixer_state(surface, address)["target_id"] == track["target_id"]


@pytest.mark.parametrize("muted", [True, False, None])
def test_muted_is_preserved_without_fabricating_unavailable_values(muted):
    clip = Obj(name="Verse", start_time=0)
    if muted is not None:
        clip.muted = muted
    track = Obj(clip_slots=[Obj(has_clip=True, clip=clip)], arrangement_clips=[clip])
    result = snapshot(host(track))
    item = result["tracks"][0]
    assert item["clip_slots"][0]["clip"]["muted"] is muted
    assert item["arrangement_clips"][0]["muted"] is muted
    assert not item["clip_slots_truncated"]
    assert not item["arrangement_clips_truncated"]


def test_slot_budget_marks_later_tracks_incomplete_even_if_no_slots_were_returned():
    tracks = [
        Obj(clip_slots=[Obj(has_clip=False) for _ in range(128)], arrangement_clips=[])
        for _ in range(7)
    ]
    result = snapshot(host(*tracks))
    assert result["truncated"] is True
    assert not result["tracks"][5]["clip_slots_truncated"]
    last = result["tracks"][-1]
    assert last["clip_slots"] == []
    assert last["clip_slot_count"] == 128
    assert last["clip_slots_truncated"]
    assert last["arrangement_clip_count"] == 0
    assert not last["arrangement_clips_truncated"]


def test_broken_slots_and_missing_views_are_unknown():
    track = Obj(clip_slots=[Obj(), Obj(has_clip=False)], arrangement_clips=[Obj()])
    result = snapshot(host(track, Obj()))
    first, second = result["tracks"]
    assert first["clip_slots"][0]["unavailable"]
    assert first["clip_slots"][1]["clip"] is None
    assert first["clip_slots_truncated"]
    assert first["arrangement_clips_truncated"]
    assert second["clip_slot_count"] is None
    assert second["clip_slots_truncated"]
    assert second["arrangement_clip_count"] is None
    assert second["arrangement_clips_truncated"]
