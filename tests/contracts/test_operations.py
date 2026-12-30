"""Exercise the complete v1 catalog through the registered adapters without connecting to Live."""

import json
import math
from copy import deepcopy
from importlib import import_module
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from ableton_mcp.operations import audio_capture
from ableton_mcp.server.registration import TOOLS
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.protocol import ConnectionLost
from tests.helpers.operations import WIRE_NOTE, Command, FakeClient

ADAPTERS = {adapter.__name__: adapter for adapter in TOOLS}
TRACK = {"track_index": 2}
CLIP = {**TRACK, "clip_index": 1}
DEVICE = {**TRACK, "device_index": 3}
RACK = {**TRACK, "rack_device_index": 4}
RACK_URI = "query:Drums#Drum%20Rack"
SESSION = Command("get_session_info", {})
DESCRIBE = Command("get_device_parameters", DEVICE)
NOTE = {"pitch": 60, "start": 0.5, "length": 0.25, "velocity": 90, "mute": True}
REMOVE = {"from_time": 0.5, "time_span": 2, "from_pitch": 45, "pitch_span": 12}
WIRE_REMOVE = {**CLIP, **REMOVE, "from_time": 1.75, "time_span": 7}
CLEAR = {**CLIP, "from_time": 0, "time_span": 1e9, "from_pitch": 0, "pitch_span": 128}
PROGRAM = {"bank": 5, "sub_bank": None, "program": 128}
PAD_EDITS = {"operations": [{"type": "clear", "note": 36}]}
ENVELOPE = {"device_name": "Reverb", "parameter_name": "Dry/Wet"}
POINTS = [{"time": 0, "value": 0.25}, {"time": 2, "value": 0.75}]
CURVE = {**ENVELOPE, "start_time": 0, "end_time": 4, "start_value": 0, "end_value": 1}


class Example(NamedTuple):
    arguments: dict[str, Any]
    commands: tuple[Command, ...]
    result: str | dict[str, Any] | None


def example(
    *commands: Command, result: str | dict[str, Any] | None = None, **arguments: Any
) -> Example:
    """Keep tool inputs separate from expected wire payloads, including omitted arguments."""
    return Example(arguments, commands, result)


def write(parameter: str, value: object) -> Command:
    return Command("set_device_parameter", {**DEVICE, "parameter_name": parameter, "value": value})


# Each example is a v1 call and the exact sequence it should put on the wire.
CASES = {
    "session_control": {
        "get_info": example(SESSION, result={"signature_numerator": 7}),
        "set_tempo": example(Command("set_tempo", {"tempo": 103}), params={"tempo": 103}),
        "start_playback": example(Command("start_playback", {})),
        "stop_playback": example(Command("stop_playback", {})),
        "continue_playing": example(Command("continue_playing", {})),
        "set_playhead": example(SESSION, Command("set_song_time", {"time": 7}), params={"time": 2}),
        "jump_by": example(SESSION, Command("jump_by", {"beats": -1.75}), params={"bars": -0.5}),
        "get_cue_points": example(
            Command("get_cue_points", {}),
            SESSION,
            result={"cue_points": [{"time": 7, "time_bars": 2}]},
        ),
        "jump_to_cue_point": example(
            Command("jump_to_cue_point", {"index": 0}), params={"index": 0}
        ),
        "set_loop_range": example(
            SESSION,
            Command("set_loop_range", {"start": 7, "length": 3.5}),
            params={"start": 2, "length": 1},
        ),
        "set_loop_enabled": example(
            Command("set_loop_enabled", {"enabled": False}), params={"enabled": False}
        ),
    },
    "track_management": {
        "get_info": example(Command("get_track_info", TRACK), **TRACK, result={"name": "Keys"}),
        "arm": example(Command("arm_track", TRACK), **TRACK),
        "disarm": example(Command("disarm_track", TRACK), **TRACK),
        "mute": example(Command("mute_track", TRACK), **TRACK),
        "unmute": example(Command("unmute_track", TRACK), **TRACK),
        "solo": example(Command("solo_track", TRACK), **TRACK),
        "unsolo": example(Command("unsolo_track", TRACK), **TRACK),
        "ungroup": example(Command("ungroup_tracks", {"group_track_index": 2}), **TRACK),
        "get_group_info": example(Command("get_group_info", TRACK), **TRACK),
        "set_name": example(
            Command("set_track_name", {**TRACK, "name": "Keys"}), **TRACK, params={"name": "Keys"}
        ),
        "set_volume": example(
            Command("set_track_volume", {**TRACK, "value": 0.7}), **TRACK, params={"volume": 0.7}
        ),
        "set_pan": example(
            Command("set_track_pan", {**TRACK, "pan": -0.8}), **TRACK, params={"pan": -0.8}
        ),
        "group": example(
            Command("group_tracks", {"track_indices": [0, 2]}), params={"track_indices": [0, 2]}
        ),
    },
    "track_creation": {
        kind: example(
            Command(f"create_{kind}_track", {"name": "Keys"}), name="Keys", result="Created track"
        )
        for kind in ("midi", "audio", "return")
    },
    "browser_navigation": {
        "get_tree": example(
            Command("get_browser_tree", {"category_type": "all"}, 60), result="Drums"
        ),
        "get_items_at_path": example(
            Command("get_browser_items_at_path", {"path": "Drums"}, 60), params={"path": "Drums"}
        ),
    },
    "browser_loading": {
        "load_instrument_or_effect": example(
            Command("load_browser_item", {**TRACK, "item_uri": RACK_URI}, 60),
            params={**TRACK, "uri": RACK_URI},
            result="Drum Rack",
        ),
        "ensure_playable_instrument": example(
            Command("get_track_info", TRACK),
            params={**TRACK, "role": "melodic", "note_pitches": [60]},
            result={"playable": True, "loaded": False, "action": "already_playable"},
        ),
    },
    "drum_rack_management": {
        "create": example(
            Command(
                "drum_rack_management",
                {**TRACK, "action": "create", "rack_uri": RACK_URI, "pads": [], "name": "Kit"},
            ),
            **TRACK,
            params={"pads": [], "name": "Kit"},
        ),
        "update_pads": example(
            Command("drum_rack_management", {**RACK, "action": "update_pads", **PAD_EDITS}),
            **RACK,
            params=PAD_EDITS,
        ),
        "inspect": example(
            Command(
                "drum_rack_management",
                {**RACK, "action": "inspect", "include_empty": False, "notes": [36, 38]},
            ),
            **RACK,
            params={"notes": [36, 38]},
        ),
    },
    "clip_management": {
        "get_info": example(
            Command("get_track_info", TRACK),
            **CLIP,
            result={"clip_slot": {"has_clip": True, "name": "Intro"}},
        ),
        "create": example(
            SESSION, Command("create_clip", {**CLIP, "length": 7}), **CLIP, params={"length": 2}
        ),
        "fire": example(Command("fire_clip", CLIP), **CLIP),
        "stop": example(Command("stop_clip", CLIP), **CLIP),
        "set_name": example(
            Command("set_clip_name", {**CLIP, "name": "Intro"}), **CLIP, params={"name": "Intro"}
        ),
        "set_length": example(
            SESSION,
            Command("set_clip_length", {**CLIP, "length": 1.75}),
            **CLIP,
            params={"length": 0.5},
        ),
        "set_loop": example(
            Command("set_clip_loop", {**CLIP, "loop": False}), **CLIP, params={"loop": False}
        ),
        "get_program_change": example(Command("get_clip_program_change", CLIP), **CLIP),
        "set_program_change": example(
            Command("set_clip_program_change", {**CLIP, **PROGRAM}), **CLIP, params=PROGRAM
        ),
        "send_program_change": example(
            SESSION,
            Command("send_clip_program_change", {**CLIP, **PROGRAM, "length": 3.5}),
            **CLIP,
            params=PROGRAM,
        ),
    },
    "native_program_change": {
        "status": example(Command("native_program_change_status", TRACK, 10), **TRACK),
        "send": example(
            SESSION,
            Command(
                "send_native_program_change",
                {**CLIP, **PROGRAM, "slot_policy": "requested", "length": 7},
                15,
            ),
            **TRACK,
            params={**PROGRAM, "clip_index": 1, "slot_policy": "requested", "length": 2},
        ),
    },
    "notes_management": {
        "get_notes": example(SESSION, Command("get_notes", CLIP), **CLIP, result={"notes": [NOTE]}),
        "add_notes": example(
            SESSION,
            Command("add_notes_to_clip", {**CLIP, "notes": [WIRE_NOTE]}),
            **CLIP,
            params={"notes": [NOTE]},
        ),
        "remove_notes": example(
            SESSION, Command("remove_notes_extended", WIRE_REMOVE), **CLIP, params=REMOVE
        ),
        "clear_notes": example(SESSION, Command("remove_notes_extended", CLEAR), **CLIP),
        "replace_notes": example(
            SESSION,
            Command("remove_notes_extended", CLEAR),
            Command("add_notes_to_clip", {**CLIP, "notes": [WIRE_NOTE]}),
            **CLIP,
            params={"notes": [NOTE]},
        ),
    },
    "arrangement_clip_management": {
        "list_clips": example(
            SESSION,
            Command("get_arrangement_clips", TRACK),
            **TRACK,
            result={
                "arrangement_clips": [
                    {
                        "start_time": 7,
                        "end_time": 10.5,
                        "length": 3.5,
                        "start_time_bars": 2,
                        "end_time_bars": 3,
                        "length_bars": 1,
                    }
                ]
            },
        ),
        "create_midi_clip": example(
            SESSION,
            Command("create_arrangement_midi_clip", {**TRACK, "start_time": 7, "length": 3.5}),
            **TRACK,
            params={"start_time": 2, "length": 1},
        ),
        "duplicate_to_arrangement": example(
            SESSION,
            Command("duplicate_clip_to_arrangement", {**CLIP, "destination_time": 1.75}),
            **TRACK,
            params={"clip_index": 1, "destination_time": 0.5},
        ),
        "get_notes": example(
            SESSION,
            Command("get_arrangement_clip_notes", CLIP),
            **TRACK,
            params={"clip_index": 1},
            result={"notes": [NOTE], "start_time_bars": 2},
        ),
        "add_notes": example(
            SESSION,
            Command("add_notes_to_arrangement_clip", {**CLIP, "notes": [WIRE_NOTE]}),
            **TRACK,
            params={"clip_index": 1, "notes": [NOTE]},
        ),
        "remove_notes": example(
            SESSION,
            Command("remove_arrangement_clip_notes", WIRE_REMOVE),
            **TRACK,
            params={"clip_index": 1, **REMOVE},
        ),
        "clear_notes": example(
            SESSION,
            Command("remove_arrangement_clip_notes", CLEAR),
            **TRACK,
            params={"clip_index": 1},
        ),
        "replace_notes": example(
            SESSION,
            Command("remove_arrangement_clip_notes", CLEAR),
            Command("add_notes_to_arrangement_clip", {**CLIP, "notes": [WIRE_NOTE]}),
            **TRACK,
            params={"clip_index": 1, "notes": [NOTE]},
        ),
        "delete_clip": example(
            SESSION, Command("delete_arrangement_clip", CLIP), **TRACK, params={"clip_index": 1}
        ),
        "set_name": example(
            SESSION,
            Command("set_arrangement_clip_name", {**CLIP, "name": "Verse"}),
            **TRACK,
            params={"clip_index": 1, "name": "Verse"},
        ),
    },
    "routing_management": {
        "get_sends": example(
            Command("get_track_routing_info", TRACK),
            **TRACK,
            result={
                "num_sends": 1,
                "track_name": "Keys",
                "sends": [{"send_index": 0, "return_track_name": "A", "level": 0.2}],
            },
        ),
        "set_send": example(
            Command("set_send_level", {**TRACK, "send_index": 0, "value": 0.2}),
            **TRACK,
            params={"send_index": 0, "level": 0.2},
        ),
        "get_routing_info": example(Command("get_track_routing_info", TRACK), **TRACK),
        "get_input_routing": example(Command("get_track_input_routing", TRACK), **TRACK),
        "set_input_routing": example(
            Command(
                "set_track_input_routing", {**TRACK, "input_type": "Ext. In", "input_channel": 1}
            ),
            **TRACK,
            params={"input_type": "Ext. In", "input_channel": 1},
        ),
        "set_sidechain": example(
            Command("set_sidechain_routing", {**DEVICE, "sidechain_track_index": 0}),
            **TRACK,
            params={"device_index": 3, "sidechain_track_index": 0},
        ),
        "get_sidechain": example(
            Command("get_sidechain_routing", DEVICE), **TRACK, params={"device_index": 3}
        ),
    },
    "recording_control": {
        "start": example(Command("start_recording", {})),
        "stop": example(Command("stop_recording", {})),
    },
    "device_parameters": {
        "get": example(DESCRIBE, **DEVICE, result={"device_name": "EQ Eight"}),
        "set": example(
            Command(
                "set_device_parameter",
                {**DEVICE, "parameter_name": None, "parameter_index": 0, "value": -6},
            ),
            **DEVICE,
            params={"parameter_index": 0, "value": -6},
            result="to -6",
        ),
        "get_plugin_presets": example(Command("get_plugin_presets", DEVICE), **DEVICE),
        "select_plugin_preset": example(
            Command(
                "select_plugin_preset", {**DEVICE, "preset_name": "Bass", "preset_index": None}
            ),
            **DEVICE,
            params={"preset_name": "Bass"},
        ),
        "get_common": example(DESCRIBE, **DEVICE, result={"total_parameters": 2}),
        "set_by_type": example(
            DESCRIBE,
            write("1 Gain A", 0.85),
            **DEVICE,
            params={"parameter_type": "gain", "value": 0.85},
        ),
        "search": example(
            DESCRIBE,
            **DEVICE,
            params={"search_term": "GAIN"},
            result={"matching_parameters": [{"name": "1 Gain A", "value": 0.5}]},
        ),
        "get_suggestions": example(DESCRIBE, **DEVICE, result='"suggestions"'),
        "set_macro": example(
            write("Macro 8", 0.15), **DEVICE, params={"macro_number": 8, "value": 0.15}
        ),
        "set_musical": example(
            DESCRIBE,
            write("1 Gain A", 0.3),
            **DEVICE,
            params={"parameter_name": "1 Gain A", "value": -6},
            result="-6.0 dB",
        ),
        "get_schema": example(DESCRIBE, **DEVICE, result={"total_parameters": 35}),
        "get_musical_values": example(DESCRIBE, **DEVICE, result='"musical_value"'),
        "validate_musical_value": example(
            DESCRIBE,
            **DEVICE,
            params={"parameter_name": "1 Gain A", "value": -6},
            result={"valid": True, "normalized_value": 0.3},
        ),
    },
    "midi_program_change": {
        "status": example(
            Command("midi_program_change_status", {"helper_port": 8123}, 10),
            params={"helper_port": 8123},
        ),
        "ensure_bridge": example(
            Command(
                "ensure_midi_program_change_bridge",
                {**TRACK, "target_device_index": 0, "load_if_missing": False},
                15,
            ),
            **TRACK,
            params={"target_device_index": 0, "load_if_missing": False},
        ),
        "send": example(
            Command(
                "send_midi_program_change",
                {**TRACK, **PROGRAM, "target_device_index": 3, "channel": 16},
                15,
            ),
            **TRACK,
            params={**PROGRAM, "target_device_index": 3, "channel": 16},
        ),
    },
    "device_effects": {
        "set_reverb_amount": example(
            DESCRIBE, write("Dry/Wet", 0.2), **DEVICE, params={"amount": 0.2}
        ),
        "set_delay_time": example(
            DESCRIBE, write("Delay Time", 0.125), **DEVICE, params={"time_ms": 250}
        ),
        "set_filter_cutoff": example(
            DESCRIBE, write("Cutoff", pytest.approx(1 / 3)), **DEVICE, params={"frequency": 200}
        ),
    },
    "eq_control": {
        "set_band": example(
            DESCRIBE,
            write("2 Resonance A", 0),
            write("2 Filter Type A", 1),
            **DEVICE,
            params={"band_index": 1, "resonance": 0.1, "type": "high_cut"},
        ),
        "set_global": example(
            DESCRIBE,
            write("Scale", 0.5),
            write("Mode", 0.5),
            write("Oversampling", 0),
            **DEVICE,
            params={"mode": "l/r", "scale": 1.25, "oversampling": False},
        ),
        "apply_preset": example(
            DESCRIBE,
            write("3 Frequency A", pytest.approx(math.log(40, 1000))),
            write("3 Gain A", pytest.approx(11 / 30)),
            write("3 Resonance A", pytest.approx(math.log(10, 400))),
            write("3 Filter Type A", pytest.approx(3 / 7)),
            **DEVICE,
            params={"preset_type": "mid_scoop"},
            result="mid_scoop",
        ),
        "apply_device_preset": example(
            DESCRIBE,
            write("Time", 100),
            write("Feedback", 0.2),
            write("Dry/Wet", 0.3),
            **DEVICE,
            params={"preset_name": "delay_slap"},
            result="delay_slap",
        ),
        "get_available_presets": example(**DEVICE, result='"mid_scoop"'),
        "set_band_musical": example(
            DESCRIBE,
            write("8 Frequency A", 1),
            write("8 Gain A", 0.5),
            **DEVICE,
            params={"band_index": 7, "frequency": 20000, "gain": 0},
        ),
    },
    "clip_automation": {
        "get_envelope": example(
            Command("get_clip_envelope", {**CLIP, **ENVELOPE}), **CLIP, params=ENVELOPE
        ),
        "set_envelope": example(
            Command("set_clip_envelope", {**CLIP, **ENVELOPE, "envelope_points": POINTS}),
            **CLIP,
            params={**ENVELOPE, "envelope_points": json.dumps(POINTS)},
        ),
        "clear_envelope": example(
            Command("clear_clip_envelope", {**CLIP, **ENVELOPE}), **CLIP, params=ENVELOPE
        ),
    },
    "arrangement_automation": {
        "get": example(
            Command("get_arrangement_automation", {**TRACK, **ENVELOPE}), **TRACK, params=ENVELOPE
        ),
        "set": example(
            Command("set_arrangement_automation", {**TRACK, **ENVELOPE, "envelope_points": POINTS}),
            **TRACK,
            params={**ENVELOPE, "envelope_points": POINTS},
        ),
        "clear": example(
            Command("clear_arrangement_automation", {**TRACK, **ENVELOPE}), **TRACK, params=ENVELOPE
        ),
        "draw_curve": example(
            Command(
                "draw_automation_curve",
                {**TRACK, **CURVE, "curve_type": "linear", "num_points": 10},
            ),
            **TRACK,
            params=CURVE,
        ),
        "add_points": example(
            Command(
                "add_automation_points",
                {**TRACK, **ENVELOPE, "points": POINTS, "target": "arrangement"},
            ),
            **TRACK,
            params={**ENVELOPE, "points": json.dumps(POINTS)},
        ),
    },
    "automation_recording": {
        "start": example(Command("start_automation_recording", TRACK), params=TRACK),
        "stop": example(Command("stop_automation_recording", {})),
        "get_status": example(Command("get_automation_recording_status", {})),
    },
    "audio_capture": {
        "status": example(
            Command("audio_capture_status", {"helper_port": 8123}, 10),
            params={"helper_port": 8123},
            result={"status": "ok"},
        ),
    },
}
CAPTURES = {"capture_master": {}, "capture_session_clip": {**CLIP, "record_scope": "track"}}
UNSUPPORTED = ("get_status", "get_recording_length")


def call_adapter(
    monkeypatch: pytest.MonkeyPatch, client: FakeClient, tool: str, selector: str, arguments: dict
) -> str:
    """Keep production argument binding and replace only the socket checkout."""
    adapter = ADAPTERS[tool]
    monkeypatch.setattr(
        import_module(adapter.__module__), "get_ableton_connection", client.connection
    )
    key = "track_type" if tool == "track_creation" else "action"
    return adapter(ctx=None, **{key: selector}, **deepcopy(arguments))


def test_examples_cover_every_v1_selector() -> None:
    catalog = json.loads((Path(__file__).parents[1] / "fixtures" / "catalog_v1.json").read_text())
    expected = {
        tool["name"]: {item["name"] for item in tool["actions"]}
        | set(tool["top_level_enums"].get("track_type", []))
        for tool in catalog["tools"]
    }
    tested = {tool: set(examples) for tool, examples in CASES.items()}
    tested["recording_control"].update(UNSUPPORTED)
    tested["audio_capture"].update(CAPTURES)
    assert tested == expected


@pytest.mark.parametrize(
    "tool, selector, case",
    [
        pytest.param(tool, selector, case, id=f"{tool}.{selector}")
        for tool, examples in CASES.items()
        for selector, case in examples.items()
    ],
)
def test_operations(
    monkeypatch: pytest.MonkeyPatch, tool: str, selector: str, case: Example
) -> None:
    client = FakeClient()
    if tool == "device_effects":
        client.replies["get_device_parameters"] = {
            "device_name": "Effects rack",
            "parameters": [
                {"name": name} for name in ("Feedback", "Dry/Wet", "Delay Time", "Cutoff")
            ],
        }
    result = call_adapter(monkeypatch, client, tool, selector, case.arguments)
    assert not client.borrowed
    assert client.calls == list(case.commands)
    if case.commands:
        assert client.borrow_count == 1
    assert result and not result.startswith(("Error", "Failed", "Could not", "Parameter error"))
    data = json.loads(result) if result.startswith("{") else None
    if data is not None:
        assert data.get("status") != "error" and "error" not in data, result
    if isinstance(case.result, dict):
        assert data is not None and data.items() >= case.result.items()
    elif case.result is not None:
        assert case.result in result


@pytest.mark.parametrize("selector", UNSUPPORTED)
def test_unsupported_recording_queries_send_no_command(
    monkeypatch: pytest.MonkeyPatch, selector: str
) -> None:
    client = FakeClient()
    result = call_adapter(monkeypatch, client, "recording_control", selector, {})
    assert result.startswith("Error: ") and "unsupported" in result.lower()
    assert client.borrow_count == 0
    assert client.calls == []


@pytest.mark.parametrize("selector", CAPTURES)
def test_capture_lifecycle(selector: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    client = FakeClient()
    path = str(tmp_path / "test.wav")
    params = {**CAPTURES[selector], "output_path": path, "duration_beats": 4, "helper_port": 8123}
    sleeps: list[float] = []
    checks: list[tuple[str, float]] = []

    def file_state(output_path: str, timeout: float) -> dict[str, Any]:
        checks.append((output_path, timeout))
        return {"exists": True, "size_bytes": 4096, "stable": True}

    monkeypatch.setattr(audio_capture, "_wait_for_stable_file", file_state)
    monkeypatch.setattr(audio_capture.time, "sleep", sleeps.append)
    result = json.loads(
        call_adapter(monkeypatch, client, "audio_capture", selector, {"params": params})
    )
    assert result["status"] == "ok", result
    assert result["path"] == path
    assert result["size_bytes"] == 4096
    assert result["restore"] == {"completed": True}
    assert result["capture_id"]
    assert not Path(path).exists()
    assert sleeps == [pytest.approx(2 + 0.25 + 0.1)]
    assert checks == [(path, 5)]
    payload = {
        "capture_id": result["capture_id"],
        "scope": selector.removeprefix("capture_"),
        "record_scope": "master",
        "file_path": path,
        "duration_beats": 4,
        "max_duration_seconds": 120,
        "tail_seconds": 0.25,
        "helper_port": 8123,
        **CAPTURES[selector],
    }
    assert client.calls == [
        Command("prepare_audio_capture", payload, 10),
        Command("audio_capture_status", {"helper_port": 8123}, 10),
        Command("start_audio_capture", payload, 20),
        Command(
            "finish_audio_capture", {"capture_id": result["capture_id"], "helper_port": 8123}, 10
        ),
    ]
    assert not client.borrowed
    assert client.borrow_count == 1


def test_invalid_capture_returns_structured_error_before_preparing(tmp_path: Path) -> None:
    client = FakeClient()
    arguments = {"params": {"output_path": str(tmp_path / "test.wav"), "track_index": 1}}
    result = json.loads(
        invoke("audio_capture", "capture_session_clip", arguments, client.connection)
    )
    assert result["status"] == "error"
    assert "clip_index" in result["message"]
    assert client.calls == []


@pytest.mark.parametrize(
    "tool, selector, arguments, field",
    [
        ("session_control", "set_tempo", {}, "tempo"),
        ("track_creation", "aux", {}, "track type"),
        ("track_management", "mute", {}, "track_index"),
        ("track_management", "group", {"params": {"track_indices": [-1, 0]}}, "track_indices"),
        (
            "midi_program_change",
            "send",
            {**TRACK, "params": {"target_device_index": -1, "program": 1}},
            "target_device_index",
        ),
        ("track_management", "arm", {"track_index": -1}, "track_index"),
        ("clip_management", "fire", {**TRACK, "clip_index": True}, "clip_index"),
        ("device_parameters", "get", {**TRACK, "device_index": -1}, "device_index"),
        (
            "drum_rack_management",
            "inspect",
            {**TRACK, "rack_device_index": -1},
            "rack_device_index",
        ),
        (
            "routing_management",
            "set_sidechain",
            {**TRACK, "params": {"device_index": 0, "sidechain_track_index": -1}},
            "sidechain_track_index",
        ),
        ("track_management", "group", {"params": {"track_indices": [2]}}, "track_indices"),
        ("track_management", "set_pan", {**TRACK, "params": {"pan": -1.5}}, "pan"),
        ("track_management", "set_volume", {**TRACK, "params": {"volume": 2}}, "volume"),
        ("browser_loading", "load_instrument_or_effect", {"params": TRACK}, "uri"),
        (
            "drum_rack_management",
            "update_pads",
            {**RACK, "params": {"operations": "clear"}},
            "operations",
        ),
        ("native_program_change", "send", TRACK, "program"),
        ("midi_program_change", "send", {**TRACK, "params": PROGRAM}, "target_device_index"),
        (
            "routing_management",
            "set_send",
            {**TRACK, "params": {"send_index": 1, "level": 2}},
            "level",
        ),
        (
            "device_parameters",
            "set_macro",
            {**DEVICE, "params": {"macro_number": 0, "value": 1}},
            "macro",
        ),
        ("clip_management", "set_program_change", CLIP, "program"),
        ("clip_automation", "set_envelope", {**CLIP, "params": ENVELOPE}, "envelope_points"),
        ("arrangement_automation", "draw_curve", {**TRACK, "params": ENVELOPE}, "end_time"),
    ],
)
def test_invalid_calls_send_no_command(
    tool: str, selector: str, arguments: dict[str, Any], field: str
) -> None:
    client = FakeClient()
    result = invoke(tool, selector, deepcopy(arguments), client.connection)
    assert result.startswith("Error: ") and field in result.lower(), result
    assert client.calls == []


@pytest.mark.parametrize("tool", ["notes_management", "arrangement_clip_management"])
@pytest.mark.parametrize(
    "notes",
    [
        pytest.param([NOTE, {"pitch": 64}], id="missing-fields"),
        pytest.param([NOTE, {**NOTE, "pitch": 128}], id="invalid-pitch"),
        pytest.param([NOTE, {**NOTE, "length": 0}], id="zero-length"),
        pytest.param([NOTE, {**NOTE, "velocity": -1}], id="invalid-velocity"),
        pytest.param([NOTE] * 100, id="oversize"),
    ],
)
def test_invalid_replacement_never_clears_clip(tool: str, notes: list[dict[str, Any]]) -> None:
    client = FakeClient()
    arguments = deepcopy(CASES[tool]["replace_notes"].arguments)
    arguments["params"]["notes"] = notes
    result = invoke(tool, "replace_notes", arguments, client.connection)
    assert result.startswith("Error: "), result
    assert client.calls == [SESSION]


def test_legacy_volume_value_alias_accepts_zero() -> None:
    client = FakeClient()
    arguments = {**TRACK, "params": {"value": 0}}
    result = invoke("track_management", "set_volume", arguments, client.connection)
    assert result.startswith("Set track")
    assert client.calls == [Command("set_track_volume", {**TRACK, "value": 0})]


def test_lost_acknowledgement_aborts_remaining_preset_writes() -> None:
    client = FakeClient()
    client.failures["set_device_parameter"] = ConnectionLost("missing acknowledgement")
    case = CASES["eq_control"]["apply_device_preset"]
    result = invoke(
        "eq_control", "apply_device_preset", deepcopy(case.arguments), client.connection
    )
    assert result.startswith("Error: ") and "missing acknowledgement" in result
    assert client.calls == [DESCRIBE, write("Time", 100)]
    assert not client.borrowed
