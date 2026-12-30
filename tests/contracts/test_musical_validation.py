"""Invalid musical inputs must fail before a command can change Live."""

import pytest

from ableton_mcp.tools.dispatch import invoke
from tests.helpers.operations import FakeClient

NOTE = {"pitch": 0, "velocity": 127, "start": 0, "length": 1}


@pytest.mark.parametrize("tool", ["notes_management", "arrangement_clip_management"])
@pytest.mark.parametrize(
    "bad",
    [
        {"start": True},
        {"length": True},
        {"start": 1e308},
        {"length": 1e308},
        {"mute": "false"},
    ],
)
def test_malformed_note_cannot_clear_a_clip(tool, bad):
    client = FakeClient()
    args = {"track_index": 0, "params": {"notes": [NOTE, {**NOTE, **bad}]}}
    if tool == "notes_management":
        args["clip_index"] = 0
    else:
        args["params"]["clip_index"] = 0
    result = invoke(tool, "replace_notes", args, client.connection)
    assert result.startswith("Error:"), result
    assert [call.name for call in client.calls] == ["get_session_info"]


@pytest.mark.parametrize(
    ("tool", "action", "params"),
    [
        ("clip_management", "create", {"length": 0}),
        ("clip_management", "set_length", {"length": -1}),
        ("clip_management", "send_program_change", {"program": 2, "length": float("inf")}),
        ("native_program_change", "send", {"program": 2, "length": float("nan")}),
        ("arrangement_clip_management", "create_midi_clip", {"length": 1e308}),
        ("session_control", "set_loop_range", {"start": 1, "length": 0}),
        ("session_control", "jump_by", {"bars": 1e308}),
        ("track_management", "set_pan", {"pan": True}),
        ("routing_management", "set_input_routing", {"input_type": "Ext. In", "input_channel": -1}),
    ],
)
def test_invalid_values_cannot_mutate_host(tool, action, params):
    client = FakeClient()
    arguments = {"params": params}
    if tool != "session_control":
        arguments["track_index"] = 0
    if tool == "clip_management":
        arguments["clip_index"] = 0
    result = invoke(tool, action, arguments, client.connection)
    assert result.startswith("Error:"), result
    assert all(call.name == "get_session_info" for call in client.calls)


def test_numeric_time_strings_cannot_report_failure_after_note_removal():
    client = FakeClient()
    params = {"from_time": "0.5", "time_span": 1.0}
    args = {"track_index": 0, "clip_index": 1, "params": params}
    result = invoke("notes_management", "remove_notes", args, client.connection)
    assert result.startswith("Removed notes"), result
    assert "0.5-1.5" in result
    assert client.calls[-1].params["time_span"] == 3.5


@pytest.mark.parametrize("params", [{"from_pitch": -1}, {"pitch_span": True}, {"pitch_span": -2}])
def test_invalid_pitch_range_cannot_remove_notes(params):
    client = FakeClient()
    args = {"track_index": 0, "clip_index": 1, "params": params}
    result = invoke("notes_management", "remove_notes", args, client.connection)
    assert result.startswith("Error:"), result
    assert [call.name for call in client.calls] == ["get_session_info"]


def test_empty_array_cannot_be_treated_as_empty_parameters_for_destructive_actions():
    client = FakeClient()
    args = {"track_index": 0, "clip_index": 1, "params": []}
    result = invoke("notes_management", "clear_notes", args, client.connection)
    assert result.startswith("Error:"), result
    assert client.calls == []
