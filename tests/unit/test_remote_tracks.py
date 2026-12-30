"""Exercise track commands against regular and return track stand-ins."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock

import pytest

from AbletonMCP_Remote_Script.dispatch import process_command
from AbletonMCP_Remote_Script.track import TrackMixin
from tests.helpers.live import run_scheduled

if TYPE_CHECKING:
    from AbletonMCP_Remote_Script.control_surface import AbletonMCP


def _track() -> SimpleNamespace:
    return SimpleNamespace(
        name="Lead",
        arm=True,
        can_be_armed=True,
        has_audio_input=False,
        has_midi_input=True,
        solo=False,
        mute=False,
        mixer_device=SimpleNamespace(panning=SimpleNamespace(value=0.0)),
    )


class Surface(TrackMixin):
    def __init__(self) -> None:
        self._song = SimpleNamespace(tracks=[_track()], return_tracks=[_track()])
        self.schedule_message = Mock(side_effect=run_scheduled)
        self.log_message = Mock()

    def send(self, command: str, track_index: int = 0, **params: object) -> dict[str, Any]:
        return process_command(
            cast("AbletonMCP", self),
            {"type": command, "params": {"track_index": track_index, **params}},
        )


def test_reading_clip_program_change_schedules_the_detail_view_selection() -> None:
    surface = Surface()
    track = surface._song.tracks[0]
    clip = SimpleNamespace(name="Lead", is_midi_clip=True, program_change=0)
    slot = SimpleNamespace(has_clip=True, clip=clip)
    track.clip_slots = [slot]
    view = SimpleNamespace(selected_track=None, highlighted_clip_slot=None, detail_clip=None)
    surface._song.view = view
    selections = []

    def schedule(delay: int, task: Callable[[], None]) -> None:
        selections.append(vars(view).copy())
        run_scheduled(delay, task)
        selections.append(vars(view).copy())

    surface.schedule_message.side_effect = schedule
    response = surface.send("get_clip_program_change", clip_index=0)
    surface.schedule_message.assert_called_once()
    assert selections == [
        {"selected_track": None, "highlighted_clip_slot": None, "detail_clip": None},
        {"selected_track": track, "highlighted_clip_slot": slot, "detail_clip": clip},
    ]
    assert response["status"] == "success"
    assert response["result"]["program"] == 1


@pytest.mark.parametrize(
    ("command", "field", "expected"),
    [
        ("disarm_track", "arm", False),
        ("mute_track", "mute", True),
        ("unmute_track", "mute", False),
        ("solo_track", "solo", True),
        ("unsolo_track", "solo", False),
    ],
)
def test_flags_use_live_thread_and_read_back(command: str, field: str, expected: bool) -> None:
    surface = Surface()
    track = surface._song.tracks[0]
    setattr(track, field, not expected)
    result = surface.send(command)
    surface.schedule_message.assert_called_once()
    assert result["status"] == "success"
    assert getattr(track, field) is expected
    assert result["result"]["armed" if field == "arm" else field] is expected


@pytest.mark.parametrize("pan", [-1.0, 0.25, 1.0])
def test_pan_applies_to_return_track_without_touching_regular_track(pan: float) -> None:
    surface = Surface()
    response = surface.send("set_track_pan", 1, pan=pan)
    surface.schedule_message.assert_called_once()
    assert response == {"status": "success", "result": {"track_index": 1, "pan": pan}}
    assert surface._song.return_tracks[0].mixer_device.panning.value == pan
    assert surface._song.tracks[0].mixer_device.panning.value == 0


@pytest.mark.parametrize("pan", [-1.01, 1.01, "0.4", True, None, float("nan")])
def test_invalid_pan_is_rejected_before_writing(pan: object) -> None:
    surface = Surface()
    assert surface.send("set_track_pan", pan=pan)["status"] == "error"
    assert surface._song.tracks[0].mixer_device.panning.value == 0


@pytest.mark.parametrize("index", [-1, 2, False, True])
def test_out_of_range_index_cannot_mutate_other_tracks(index: int) -> None:
    surface = Surface()
    assert surface.send("mute_track", index)["status"] == "error"
    assert not surface._song.tracks[0].mute
    assert not surface._song.return_tracks[0].mute


def test_unsupported_controls_are_rejected() -> None:
    surface = Surface()
    track = surface._song.tracks[0]
    track.can_be_armed = False
    track.mixer_device.panning.is_enabled = False
    del track.solo
    del track.mute
    for command in ("disarm_track", "mute_track", "solo_track", "set_track_pan"):
        assert surface.send(command, pan=1)["status"] == "error"
    assert track.arm
    assert track.mixer_device.panning.value == 0
    assert surface.send("disarm_track", 1)["status"] == "error"
    assert surface._song.return_tracks[0].arm


@pytest.mark.parametrize("index", [-1, False, -0.5])
def test_invalid_input_channel_cannot_change_routing(index):
    surface = Surface()
    track = surface._song.tracks[0]
    original = SimpleNamespace(display_name="No Input")
    track.input_routing_type = original
    track.available_input_routing_types = [SimpleNamespace(display_name="Ext. In")]
    track.input_routing_channel = original
    track.available_input_routing_channels = [SimpleNamespace(display_name="1")]
    result = surface.send("set_track_input_routing", input_type="Ext. In", input_channel=index)
    assert result["status"] == "error"
    assert track.input_routing_type is original
    assert track.input_routing_channel is original


@pytest.mark.parametrize("kind", ["midi", "audio"])
@pytest.mark.parametrize("index", [-2, False, 2])
def test_creation_reserves_negative_one_as_the_only_append_sentinel(kind, index):
    surface = Surface()
    command = f"create_{kind}_track"
    create = Mock()
    setattr(surface._song, command, create)
    assert surface.send(command, index=index)["status"] == "error"
    create.assert_not_called()
