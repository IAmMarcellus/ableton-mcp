"""Run public adapters through serialization, scheduling and the actual track mixin."""

import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from ableton_mcp.tools import track
from ableton_mcp.transport.protocol import decode_response, encode_command
from AbletonMCP_Remote_Script.dispatch import process_command
from AbletonMCP_Remote_Script.track import TrackMixin


class OfflineSurface(TrackMixin):
    def __init__(self, target):
        self._song = SimpleNamespace(tracks=[target], return_tracks=[])
        self.schedule_message = Mock(side_effect=lambda delay, task: task())
        self.log_message = Mock()

    def send_command(self, name, params):
        request = json.loads(encode_command(name, params))
        return decode_response(json.dumps(process_command(self, request)).encode())


@pytest.mark.parametrize(
    ("action", "field", "expected"),
    [
        ("disarm", "arm", False),
        ("mute", "mute", True),
        ("unmute", "mute", False),
        ("solo", "solo", True),
        ("unsolo", "solo", False),
        ("set_pan", "pan", -0.75),
    ],
)
def test_track_edits(monkeypatch, action, field, expected):
    target = SimpleNamespace(
        name="Lead",
        arm=True,
        can_be_armed=True,
        has_audio_input=False,
        has_midi_input=True,
        mixer_device=SimpleNamespace(
            panning=SimpleNamespace(value=0.0), volume=SimpleNamespace(value=0.55)
        ),
    )
    if field != "pan":
        setattr(target, field, not expected)
    surface = OfflineSurface(target)
    monkeypatch.setattr(track, "get_ableton_connection", lambda: nullcontext(surface))
    result = track.track_management(None, action, track_index=0, params={"pan": -0.75})
    assert not result.startswith("Error:"), result
    assert (
        target.mixer_device.panning.value if field == "pan" else getattr(target, field)
    ) == expected
    assert target.mixer_device.volume.value == 0.55
    surface.schedule_message.assert_called_once()
