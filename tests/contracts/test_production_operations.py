"""Check production selectors through public adapters, independent of Live and optional I/O."""

import asyncio
import json
from contextlib import nullcontext
from copy import deepcopy
from importlib import import_module

import pytest

from ableton_mcp import offline
from ableton_mcp.contracts.production import ADDITIONS, EXTENSIONS
from ableton_mcp.server.app import create_server
from ableton_mcp.server.registration import TOOLS
from ableton_mcp.transport.connection import AbletonConnection
from tests.helpers.operations import Command, FakeClient

ADAPTERS = {fn.__name__: fn for fn in TOOLS}
TRACK = {"track_index": 2, "target_id": "track-2"}
SCENE = {"scene_index": 3, "scene_id": "scene-3"}
CLIP = {**TRACK, "clip_index": 1, "clip_id": "clip-1"}
DEVICE = {**TRACK, "device_id": "synth", "device_path": [1, 3, 0]}
NOTE = {
    "pitch": 60,
    "start": 0.5,
    "length": 0.25,
    "velocity": 87,
    "probability": 0.72,
    "release_velocity": 59,
    "mute": False,
    "velocity_deviation": -10,
}
WIRE_NOTE = {k: v for k, v in NOTE.items() if k not in ("start", "length")} | {
    "time": 1.75,
    "duration": 0.875,
}
HOST = {
    "session_control": {
        "get_transport": {},
        "set_song_settings": {"signature_numerator": 7, "metronome": False},
        "stop_all_clips": {},
        "switch_to_arrangement_view": {},
        "get_locators": {},
        "create_locator": {"time": 2, "name": "Intro"},
        "jump_to_cue": {"cue_index": 0, "cue_id": "cue-0"},
    },
    "browser_navigation": {
        "search_browser": {"query": "keys", "max_depth": 3, "max_nodes": 16, "max_ms": 1000},
        "get_browser_folders": {"path": "Drums", "max_nodes": 30},
    },
    "browser_loading": {
        "load_drum_kit": {
            "track_index": 2,
            "kit_path": "Drums/Kits",
            "rack_uri": "query:Drums#Drum%20Rack",
        }
    },
    "project_state": {
        "get_tracks_overview": {"offset": 10, "limit": 5},
        "get_structure": {"limit": 10},
        "get_target_identity": {"track_index": 2, "clip_index": 1, "location": "session"},
        "get_session_snapshot": {
            "include_notes": True,
            "include_params": False,
            "offset": 10,
            "limit": 4,
        },
        "check_arrangement_sync": {"bar_beats": 3.5},
    },
    "structure_management": {
        "create_track": {"kind": "midi", "name": "Lead", "index": 2, "clip_length": 1.5},
        "create_scene": {"name": "Verse", "index": 1},
        "rename_scene": {**SCENE, "name": "Verse"},
        "duplicate_scene": SCENE,
        "delete_scene": SCENE,
        "duplicate_track": TRACK,
        "delete_track": TRACK,
        "rename_track": {**TRACK, "name": "Bass"},
        "duplicate_clip": {**CLIP, "destination_index": 4, "destination_slot_id": "slot-4"},
        "delete_clip": CLIP,
        "rename_clip": {**CLIP, "name": "Variation"},
        "create_audio_clip": {
            **TRACK,
            "clip_index": 1,
            "slot_id": "slot-1",
            "path": "/samples/test.wav",
        },
    },
    "mixer_control": {
        "get_mixer_state": {"track_type": "master", "track_index": 0},
        "set_track_mixer": {
            **TRACK,
            "volume_db": "silence",
            "panning": -0.25,
            "mute": False,
            "sends": {"1": 0.7},
        },
        "get_track_routing": {"track_type": "return", "track_index": 0},
        "set_track_routing": {**TRACK, "input_channel": "1/2"},
    },
    "rack_control": {
        "get_device_chain": {"track_index": 2},
        "get_rack": {"track_index": 2, "device_path": [1]},
        "get_simpler": {"track_index": 2, "device_path": [1, 3, 0]},
        "set_device_parameter_value": {
            **DEVICE,
            "parameter_index": 3,
            "parameter_id": "p3",
            "display_value": "1 kHz",
        },
        "set_rack_chain": {**DEVICE, "chain_id": "c2", "chain_index": 2, "solo": True},
        "edit_simpler": {**DEVICE, "voices": 4, "retrigger": False, "playback_mode": 1},
        "map_rack_magnitude": {**DEVICE, "macro_name": "Magnitude"},
    },
}
NOTES = {
    "get_addressed_notes": {},
    "add_extended_notes": {"target_id": "track-2", "clip_id": "clip-1", "notes": [NOTE]},
    "modify_notes": {
        "target_id": "track-2",
        "clip_id": "clip-1",
        "notes": [{"note_id": 42, "start": 0.5, "mute": True}],
    },
}
AUDIO = {
    "analyze_file": {"path": "input.wav", "start_s": 1, "end_s": 2},
    "analyze_capture": {"path": "capture.wav", "bpm": 120},
    "compare": {"path": "input.wav", "reference_path": "reference.wav"},
    "list_inputs": {},
    "record_loopback": {"device": "BlackHole 2ch", "seconds": 10},
    "release_recording": {"path": "capture.wav"},
}
FEEDBACK = {
    "status": {},
    "configure": {"max_events": 12, "retention_days": 1},
    "clear": {},
    "history": {"limit": 5},
    "submit_intent": {"text": "Tighten drums"},
    "reject_last_action": {"reason": "Too bright"},
    "rate_last_action": {"rating": 3, "tags": ["room"]},
    "prefer_candidate": {"candidate_a": "A", "candidate_b": "B", "winner": "b"},
    "record_audition": {"uri": "query:Drums#Test", "kept": False, "dwell_ms": 50},
}
NOTE_TOOLS = {"notes_management": "session", "arrangement_clip_management": "arrangement"}


@pytest.fixture
def client(monkeypatch, tmp_path):
    # Ignore the operator's real preferences even when local feedback is enabled.
    monkeypatch.setenv("ABLETON_MCP_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("ABLETON_MCP_LOCAL_FEEDBACK", "0")
    monkeypatch.setenv("ABLETON_MCP_LOCAL_DIAGNOSTICS", "0")
    fake = FakeClient()
    modules = {adapter.__module__ for adapter in ADAPTERS.values()}
    for module in modules:
        if hasattr(import_module(module), "get_ableton_connection"):
            monkeypatch.setattr(import_module(module), "get_ableton_connection", fake.connection)
    return fake


def call(tool, action, params=None, **kwargs):
    before = deepcopy(params)
    reply = ADAPTERS[tool](ctx=None, action=action, params=params, **kwargs)
    assert params == before
    return reply


def test_production_examples_cover_every_new_selector():
    selectors = {tool["name"]: tool["actions"] for tool in ADDITIONS} | EXTENSIONS
    expected = {tool: {entry["name"] for entry in actions} for tool, actions in selectors.items()}
    assert expected == {
        **{tool: set(actions) for tool, actions in HOST.items()},
        **{tool: set(NOTES) for tool in NOTE_TOOLS},
        "midi_transform": {"preview"},
        "audio_analysis": set(AUDIO),
        "session_feedback": set(FEEDBACK),
        "runtime_info": {"offline", "status"},
    }


@pytest.mark.parametrize(
    ("tool", "action", "params"),
    [
        pytest.param(tool, action, params, id=f"{tool}.{action}")
        for tool, actions in HOST.items()
        for action, params in actions.items()
    ],
)
def test_host_selectors(client, tool, action, params):
    command = action
    payload = deepcopy(params)
    expected = []
    if tool == "structure_management" and action != "create_audio_clip":
        command = "edit_structure"
        payload["action"] = action
    if action in {"create_track", "create_locator", "jump_to_cue", "create_audio_clip"}:
        expected.append(Command("get_session_info", {}))
        if action == "create_track":
            payload["clip_length"] = 5.25
        elif action == "create_locator":
            payload["time"] = 7
    timeout = {"load_drum_kit": 60, "create_audio_clip": 70, "get_session_snapshot": 60}.get(
        command, 30
    )
    expected.append(Command(command, payload, timeout))
    if command == "get_locators":
        expected.append(Command("get_session_info", {}))
    client.replies[command] = {"verified": True}
    reply = call(tool, action, params)
    assert client.calls == expected
    assert not client.borrowed and client.borrow_count == 1
    assert json.loads(reply) == {"verified": True}


@pytest.mark.parametrize("tool", NOTE_TOOLS)
@pytest.mark.parametrize("action", NOTES)
def test_host_notes_7_8(client, tool, action):
    params = deepcopy(NOTES[action])
    top = {"track_index": 2}
    if tool == "notes_management":
        top["clip_index"] = 1
    else:
        params["clip_index"] = 1
    payload = {**params, "location": NOTE_TOOLS[tool], "track_index": 2, "clip_index": 1}
    if action == "modify_notes":
        payload["notes"] = [{"note_id": 42, "time": 1.75, "mute": True}]
    if action == "add_extended_notes":
        payload["notes"] = [WIRE_NOTE]
    client.replies[action] = {"notes": [{**WIRE_NOTE, "note_id": 42}], "clip_id": "clip-1"}
    reply = call(tool, action, params, **top)
    assert client.calls == [Command("get_session_info", {}), Command(action, payload)]
    assert not client.borrowed and client.borrow_count == 1
    assert json.loads(reply) == {"notes": [{**NOTE, "note_id": 42}], "clip_id": "clip-1"}


def test_preview_never_checks_out_a_connection(client):
    result = call(
        "midi_transform", "preview", {"notes": [NOTE], "ops": {"transpose": 2}, "clip_length": 1}
    )
    assert json.loads(result)["notes"] == [{**NOTE, "pitch": 62}]
    assert client.borrow_count == 0


def test_fastmcp_executes_preview_without_starting_stdio_or_opening_live(client):
    args = {
        "action": "preview",
        "params": {"notes": [NOTE], "ops": {"transpose": 5}, "clip_length": 1},
    }
    content = asyncio.run(create_server().call_tool("midi_transform", args))
    result = json.loads(content[0].text)
    assert result["preview_only"] and result["notes"] == [{**NOTE, "pitch": 65}]
    assert client.borrow_count == 0


@pytest.mark.parametrize("action", AUDIO)
def test_audio_without_host(client, monkeypatch, action):
    # No real devices or files. Audio processing itself is covered with synthetic fixtures.
    calls = []

    def fake(tool, selector, params):
        calls.append((tool, selector, deepcopy(params)))
        return {"local": True}

    monkeypatch.setattr(offline, "execute", fake)
    assert json.loads(call("audio_analysis", action, AUDIO[action])) == {"local": True}
    assert calls == [("audio_analysis", action, AUDIO[action])]
    assert client.borrow_count == 0


@pytest.mark.parametrize("action", FEEDBACK)
def test_feedback_without_host(client, monkeypatch, action):
    monkeypatch.setenv("ABLETON_MCP_LOCAL_FEEDBACK", "1")
    offline.record_call("track_management", "set_volume", {}, "ok", 10)
    result = call("session_feedback", action, FEEDBACK[action])
    assert not result.startswith("Error:")
    assert json.loads(result)
    assert client.borrow_count == 0


def test_runtime_offline_without_live_or_extras(client, monkeypatch):
    features = {"analysis": False, "loopback": False}
    monkeypatch.setattr(offline, "capabilities", lambda: features)
    data = json.loads(call("runtime_info", "offline"))
    assert data["offline"] == features
    available = data["available_actions"]
    assert available["midi_transform"] == ["preview"]
    assert available["audio_analysis"] == ["release_recording"]
    assert not available["project_state"]
    assert client.borrow_count == 0


@pytest.mark.parametrize("allow_delete", [False, True])
def test_runtime_intersects_commands_with_policy_and_local_features(
    client, monkeypatch, allow_delete
):
    monkeypatch.setattr(offline, "capabilities", lambda: {"analysis": False, "loopback": True})
    client.replies["get_script_info"] = {
        "capabilities": [
            "mute_track",
            "solo_track",
            "get_transport",
            "get_session_info",
            "set_song_settings",
            "edit_structure",
            "delete_arrangement_clip",
        ],
        "permissions": {
            "delete": allow_delete,
            "solo_track": False,
            "set_song_settings": False,
            "mute_track": True,
            "get_transport": True,
            "get_session_info": True,
            "edit_structure": True,
            "delete_arrangement_clip": True,
        },
    }
    result = json.loads(call("runtime_info", "status"))
    actions = result["available_actions"]
    assert set(actions["audio_analysis"]) == {"list_inputs", "record_loopback", "release_recording"}
    assert set(actions["session_control"]) == {"get_info", "get_transport"}
    assert actions["track_management"] == ["mute"]
    assert "rename_track" in actions["structure_management"]
    assert "create_audio_clip" not in actions["structure_management"]
    assert ("delete_track" in actions["structure_management"]) == allow_delete
    assert ("delete_clip" in actions["arrangement_clip_management"]) == allow_delete
    assert client.calls == [Command("get_script_info", {})]


@pytest.mark.parametrize(
    ("tool", "action", "params"),
    [
        ("project_state", "get_target_identity", {"location": "wrong"}),
        ("session_control", "set_song_settings", {}),
        ("structure_management", "rename_scene", {"scene_index": 1, "name": "Chorus"}),
        ("rack_control", "set_rack_chain", {**DEVICE, "chain_id": "a", "chain_index": 0}),
        ("mixer_control", "set_track_routing", {**TRACK, "bypass": True}),
        ("mixer_control", "get_mixer_state", {"track_index": -1}),
        ("session_feedback", "configure", {"feedback": True}),
        (
            "session_feedback",
            "prefer_candidate",
            {"candidate_a": "x", "candidate_b": "y", "winner": "other"},
        ),
        ("midi_transform", "preview", {"notes": [], "clip_length": 1}),
        ("audio_analysis", "record_loopback", {"seconds": 1}),
        ("audio_analysis", "analyze_file", {"path": "local.wav", "unknown": True}),
    ],
)
def test_bad_action_parameters_rejected_before_checkout(client, tool, action, params):
    assert call(tool, action, params).startswith("Error: ")
    assert client.borrow_count == 0


@pytest.mark.parametrize(
    "note",
    [
        {"id": 2, "start": 1},
        {"note_id": 2, "length": 0},
        {"note_id": 2, "time": 1},
        {"note_id": 2, "start": float("nan")},
    ],
)
def test_bad_note_edit_rejected_before_host_write(client, note):
    params = {**NOTES["modify_notes"], "notes": [note]}
    result = call("notes_management", "modify_notes", params, track_index=2, clip_index=1)
    assert result.startswith("Error: ")
    assert client.calls == [Command("get_session_info", {})]


def test_no_retry_of_host_rejection(client):
    client.failures["edit_structure"] = RuntimeError("Stale object ID")
    reply = call("structure_management", "delete_track", TRACK)
    assert reply == "Error: Stale object ID"
    assert client.calls == [Command("edit_structure", {**TRACK, "action": "delete_track"})]
    assert not client.borrowed


def test_temporal_reads_convert_to_bars(client):
    client.replies["create_locator"] = {"time": 7}
    result = json.loads(call("session_control", "create_locator", {"time": 2, "name": "Bridge"}))
    assert result["time_bars"] == 2
    client.replies["get_transport"] = {
        "signature_numerator": 7,
        "signature_denominator": 8,
        "current_song_time": 1.75,
        "loop_length": 7,
    }
    result = json.loads(call("session_control", "get_transport"))
    assert result["current_song_time_bars"] == 0.5 and result["loop_length_bars"] == 2

    client.replies["get_locators"] = {"locators": [{"time": 7, "name": "Bridge"}]}
    result = json.loads(call("session_control", "get_locators"))
    assert result["locators"] == [{"time": 7, "name": "Bridge", "time_bars": 2}]

    client.replies["check_arrangement_sync"] = {"bar_beats": 3.5, "problems": [{"start": 1.75}]}
    result = json.loads(call("project_state", "check_arrangement_sync"))
    assert result["problems"] == [{"start": 1.75, "start_bars": 0.5}]

    clip = {"notes": [WIRE_NOTE], "length": 7.0, "start_time": 3.5, "end_time": 14.0}
    client.replies["get_session_snapshot"] = {
        "session": {"signature_numerator": 7, "signature_denominator": 8},
        "tracks": [
            {"clip_slots": [{"clip": clip}, {"clip": None}], "arrangement_clips": [deepcopy(clip)]}
        ],
        "cue_points": [{"time": 7}],
    }
    result = json.loads(call("project_state", "get_session_snapshot", {"include_notes": True}))
    track = result["tracks"][0]
    for view in [track["clip_slots"][0]["clip"], track["arrangement_clips"][0]]:
        assert view["notes"] == [NOTE]
        assert (
            view["length_bars"] == 2 and view["end_time_bars"] == 4 and view["start_time_bars"] == 1
        )
    assert result["cue_points"][0]["time_bars"] == 2


@pytest.mark.parametrize(
    "report",
    [
        {"legacy": True},
        {
            "capabilities": ["edit_structure"],
            "permissions": {"delete": False, "edit_structure": True},
        },
        {"capabilities": [], "permissions": {"delete": True, "edit_structure": True}},
        {"capabilities": ["edit_structure"], "permissions": {"delete": True}},
    ],
)
def test_preflight_blocks_before_delete(monkeypatch, client, report):
    calls = []
    conn = AbletonConnection()

    def fake(command, params):
        calls.append(command)
        return report

    monkeypatch.setattr(conn, "send_command", fake)
    adapter = ADAPTERS["structure_management"]
    monkeypatch.setattr(
        import_module(adapter.__module__), "get_ableton_connection", lambda: nullcontext(conn)
    )
    result = call("structure_management", "delete_track", TRACK)
    assert result.startswith("Error: ") and "permit" in result
    assert calls == ["get_script_info"]


def test_legacy_status_suppresses_unsupported_actions(client):
    client.replies["get_script_info"] = {"legacy": True}
    data = json.loads(call("runtime_info", "status"))
    assert "get_structure" in data["blocked_actions"]["project_state"]
    assert "mute" in data["blocked_actions"]["track_management"]
    assert "delete_clip" in data["blocked_actions"]["arrangement_clip_management"]
    assert "get_info" not in data["blocked_actions"]["track_management"]


def test_opted_in_observation_surrounds_edit_and_depends_on_consent(client, monkeypatch):
    monkeypatch.setenv("ABLETON_MCP_LOCAL_FEEDBACK", "1")
    client.replies["drain_passive_events"] = {"events": [{"type": "mute", "time": 1}], "tempo": 124}
    reply = call("session_control", "stop_all_clips")
    assert not reply.startswith("Error:")
    snapshot = Command("drain_passive_events", {"snapshot": True})
    assert client.calls == [
        Command("drain_passive_events", {}),
        snapshot,
        Command("stop_all_clips", {}),
        snapshot,
    ]
    events = json.loads(call("session_feedback", "history"))["events"]
    assert [e["kind"] for e in events] == ["action", "snapshot", "snapshot", "passive"]
    assert client.borrow_count == 1


@pytest.mark.parametrize(
    ("preset", "band", "frequency", "gain", "filter_index"),
    [
        ("low_cut", 1, 80, 0, 0),
        ("high_cut", 8, 10000, 0, 7),
        ("low_shelf", 1, 100, -3, 2),
        ("high_shelf", 8, 8000, -3, 5),
        ("bell", 4, 1000, 0, 3),
        ("notch", 4, 1000, -12, 4),
    ],
)
def test_single_band_presets_enable_before_setting_native_type(
    client, preset, band, frequency, gain, filter_index
):
    from math import log10

    labels = [
        "Low Cut 48",
        "Low Cut 12",
        "Low Shelf",
        "Bell",
        "Notch",
        "High Shelf",
        "High Cut 12",
        "High Cut 48",
    ]
    client.replies["get_device_parameters"] = {
        "device_name": "EQ Eight",
        "parameters": [
            {"name": f"{band} Filter Type A", "is_quantized": True, "value_items": labels}
        ],
    }
    result = call(
        "eq_control", "apply_preset", {"preset_type": preset}, track_index=0, device_index=1
    )
    assert result.startswith("Applied EQ preset")
    describe, *changes = client.calls
    assert describe == Command("get_device_parameters", {"track_index": 0, "device_index": 1})
    assert [change.params["parameter_name"] for change in changes] == [
        f"{band} {name} A"
        for name in ("Filter On", "Frequency", "Gain", "Resonance", "Filter Type")
    ]
    assert all(change.name == "set_device_parameter" for change in changes)
    assert changes[0].params["value"] == 1
    assert changes[1].params["value"] == pytest.approx(log10(frequency / 20) / 3)
    assert changes[2].params["value"] == pytest.approx((gain + 15) / 30)
    assert changes[-1].params["value"] == filter_index


def test_reset_turns_all_bands_off_without_overloading_flat(client):
    result = call(
        "eq_control",
        "apply_preset",
        {"preset_type": "reset_all_bands"},
        track_index=0,
        device_index=1,
    )
    assert result.startswith("Applied EQ preset")
    assert [command.params for command in client.calls[1:]] == [
        {"track_index": 0, "device_index": 1, "parameter_name": f"{index} Filter On A", "value": 0}
        for index in range(1, 9)
    ]
    client.calls.clear()
    result = call(
        "eq_control", "apply_preset", {"preset_type": "flat"}, track_index=0, device_index=1
    )
    assert result.startswith("Applied EQ preset")
    assert not any("Filter On" in cmd.params["parameter_name"] for cmd in client.calls[1:])


@pytest.mark.parametrize("kind", ["midi", "audio", "return"])
@pytest.mark.parametrize("name", ["Keys", None])
def test_track_creation_honors_name_in_remote_handler(client, monkeypatch, kind, name):
    from types import SimpleNamespace

    from AbletonMCP_Remote_Script.commands.tracks import TracksMixin
    from AbletonMCP_Remote_Script.dispatch import COMMANDS
    from tests.helpers.live import FakeSong, FakeTrack

    song = FakeSong([FakeTrack(name="Existing")])
    collection = song.return_tracks if kind == "return" else song.tracks
    track = SimpleNamespace(name="Default", has_audio_input=True, has_midi_input=False)
    setattr(song, f"create_{kind}_track", lambda *_args: collection.append(track))

    class Surface(TracksMixin):
        def send_command(self, command, params):
            return COMMANDS[command].handler(self, params)

    surface = Surface()
    surface._song = song
    adapter = ADAPTERS["track_creation"]
    monkeypatch.setattr(
        import_module(adapter.__module__), "get_ableton_connection", lambda: nullcontext(surface)
    )
    result = adapter(None, kind, name=name)
    expected = name or "Default"
    assert song.tracks[0].name == "Existing"
    assert track.name == expected
    assert result.endswith(f"{expected} (index: {len(collection) - 1})")
