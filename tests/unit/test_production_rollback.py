"""Regression tests for host-dependent insertion positions and route channel resets."""

from types import SimpleNamespace as Obj
from unittest.mock import Mock

import pytest

from AbletonMCP_Remote_Script.production_core import EditError, token
from AbletonMCP_Remote_Script.production_mixer import set_track_routing
from AbletonMCP_Remote_Script.production_structure import edit_structure
from AbletonMCP_Remote_Script.scheduling import MainThreadQueue, SchedulingError


def cancel_after_first_tick(op, before_shutdown):
    """A deferred request submitted by the owner is cancelled after its first tick."""
    queue = MainThreadQueue(Mock())
    try:
        with pytest.raises(SchedulingError, match="outcome unknown"):
            queue.submit(op, 2, exclusive=True)
        before_shutdown()
    finally:
        queue.shutdown()


@pytest.mark.parametrize("scene", [False, True])
@pytest.mark.parametrize("duplicate", [False, True])
def test_never_edit_or_claim_an_existing_item_if_live_inserts_elsewhere(scene, duplicate):
    first, second, new = Obj(name="One"), Obj(name="Two"), Obj(name="New")
    items = [first, second]
    kind = "scene" if scene else "track"
    song = Obj(**{kind + "s": items})
    s = Obj(_song=song, _production_instance="test")
    delete = Mock(side_effect=items.pop)
    setattr(song, "delete_" + kind, delete)
    if duplicate:
        action = "duplicate_" + kind
        setattr(song, action, lambda _: items.append(new))
        params = {kind + "_index": 0, "scene_id" if scene else "target_id": token(s, first)}
    else:
        action = "create_" + kind
        setattr(song, "create_scene" if scene else "create_midi_track", lambda _: items.append(new))
        params = {"index": 1, "name": "Do not rename"}
    with pytest.raises(EditError) as error:
        list(edit_structure(s, {"action": action, **params}))
    assert error.value.details["rollback_complete"] is False
    assert [o.name for o in items] == ["One", "Two", "New"]
    delete.assert_not_called()


@pytest.mark.parametrize("duplicate", [False, True])
@pytest.mark.parametrize("replaced", [False, True])
def test_queue_cancellation_only_removes_an_identified_insertion(duplicate, replaced):
    original, new = Obj(name="One"), Obj(name="New")
    tracks = [original]
    song = Obj(tracks=tracks, delete_track=Mock(side_effect=tracks.pop))
    surface = Obj(_song=song, _production_instance="test")
    if duplicate:
        song.duplicate_track = lambda _: tracks.append(new)
        params = {
            "action": "duplicate_track",
            "track_index": 0,
            "target_id": token(surface, original),
        }
    else:
        song.create_midi_track = lambda _: tracks.append(new)
        params = {"action": "create_track"}

    def before_shutdown():
        assert tracks[1] is new
        if replaced:
            tracks[1] = Obj(name="New")

    cancel_after_first_tick(edit_structure(surface, params), before_shutdown)
    if replaced:
        song.delete_track.assert_not_called()
    else:
        song.delete_track.assert_called_once_with(1)
        assert tracks == [original]


class RouteTrack:
    """Changing routing type implicitly selects a default channel, even on rollback."""

    def __init__(self):
        self.available_input_routing_types = [Obj(display_name=n) for n in ("A", "B")]
        self.input_routing_type = self.available_input_routing_types[0]
        self.original_channel = Obj(display_name="3/4")
        self.input_routing_channel = self.original_channel

    @property
    def input_routing_type(self):
        return self._type

    @input_routing_type.setter
    def input_routing_type(self, value):
        self._type = value
        self.input_routing_channel = Obj(display_name="1/2")


def route_to_b(track):
    s = Obj(_song=Obj(tracks=[track]), _production_instance="test")
    return set_track_routing(s, {"track_index": 0, "target_id": token(s, track), "input_type": "B"})


@pytest.mark.parametrize("channel_sticks", [False, True])
def test_failed_routing_change_restores_and_verifies_both_type_and_channel(channel_sticks):
    track = RouteTrack()
    op = route_to_b(track)
    next(op)
    assert track.input_routing_type.display_name == "B"
    track.input_routing_type = track.available_input_routing_types[0]
    next(op)
    assert track.input_routing_channel is track.original_channel
    if not channel_sticks:
        track.input_routing_channel = Obj(display_name="1/2")
    with pytest.raises(EditError) as error:
        next(op)
    assert error.value.details["rollback_complete"] is channel_sticks
    assert track.input_routing_type.display_name == "A"


def test_cancelled_routing_change_restores_type_then_dependent_channel():
    track = RouteTrack()

    def before_shutdown():
        assert track.input_routing_type.display_name == "B"
        assert track.input_routing_channel.display_name == "1/2"

    cancel_after_first_tick(route_to_b(track), before_shutdown)
    assert track.input_routing_type.display_name == "A"
    assert track.input_routing_channel is track.original_channel


class IgnoredName:
    def __init__(self, time):
        self.time = time

    @property
    def name(self):
        return ""

    @name.setter
    def name(self, value):
        pass


@pytest.mark.parametrize("cancel", [True, False])
@pytest.mark.parametrize("replace", [True, False])
def test_created_locator_cleanup_checks_identity(cancel, replace):
    from AbletonMCP_Remote_Script.production_structure import create_locator

    song = Obj(current_song_time=1.0, cue_points=[], is_playing=False)
    surface = Obj(_song=song, _production_instance="test")

    def toggle():
        if song.cue_points:
            assert song.cue_points[0].time == song.current_song_time
            song.cue_points.clear()
        else:
            song.cue_points.append(IgnoredName(song.current_song_time))

    song.set_or_delete_cue = toggle
    steps = create_locator(surface, {"time": 4, "name": "Chorus"})
    next(steps)
    next(steps)
    assert len(song.cue_points) == 1
    if replace:
        song.cue_points[0] = IgnoredName(4)
    if cancel:
        steps.close()
    else:
        with pytest.raises(EditError) as error:
            list(steps)
        assert error.value.details["rollback_complete"] is (not replace)
    assert len(song.cue_points) == int(replace)
    assert song.current_song_time == 1
