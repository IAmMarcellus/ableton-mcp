"""Prove capture validation and cleanup with fake commands and no audio I/O."""

import json
from unittest.mock import Mock

import pytest

from ableton_mcp.operations import audio_capture
from ableton_mcp.tools.dispatch import invoke
from tests.helpers.operations import FakeClient


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("helper_ready_timeout_seconds", -1),
        ("file_timeout_seconds", -1),
        ("post_roll_seconds", -1),
        ("duration_beats", 0),
        ("duration_beats", float("nan")),
        ("tail_seconds", float("inf")),
        ("max_duration_seconds", "nan"),
    ],
)
def test_invalid_timing_cannot_prepare_or_start_capture(key, value, tmp_path, monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(audio_capture.time, "sleep", Mock())
    monkeypatch.setattr(
        audio_capture, "_wait_for_stable_file", Mock(return_value={"exists": False})
    )
    params = {key: value, "output_path": str(tmp_path / "capture.wav")}
    result = json.loads(
        invoke("audio_capture", "capture_master", {"params": params}, client.connection)
    )
    assert client.calls == []
    assert result["status"] == "error"
    assert key in result["message"]


@pytest.mark.parametrize("duration", [0, "invalid", float("nan"), float("inf"), 2])
def test_started_capture_finishes_once_even_if_wait_fails(duration, tmp_path, monkeypatch):
    client = FakeClient()
    client.replies["start_audio_capture"] = {"duration_seconds": duration}
    sleep = Mock(side_effect=OSError("wait interrupted"))
    monkeypatch.setattr(audio_capture.time, "sleep", sleep)
    params = {"output_path": str(tmp_path / "capture.wav")}
    result = json.loads(
        invoke("audio_capture", "capture_master", {"params": params}, client.connection)
    )
    assert result["status"] == "error"
    assert [call.name for call in client.calls] == [
        "prepare_audio_capture",
        "audio_capture_status",
        "start_audio_capture",
        "finish_audio_capture",
    ]
    assert client.calls[-1].params["capture_id"] == client.calls[0].params["capture_id"]
    assert sleep.call_count == (1 if duration == 2 else 0)
    assert not client.borrowed
