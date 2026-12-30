"""Capability and policy intersection, including compound writes."""

import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from ableton_mcp.tools import runtime
from ableton_mcp.tools.bindings import BINDINGS, OFFLINE
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.tools.requirements import LEGACY, required_commands
from ableton_mcp.transport.connection import AbletonConnection
from ableton_mcp.transport.protocol import legacy_script_info
from AbletonMCP_Remote_Script.dispatch import COMMANDS, process_command
from tests.contracts.test_operations import CASES
from tests.helpers.live import run_scheduled


@pytest.fixture
def info(tmp_path, monkeypatch):
    def factory(policy):
        cfg = tmp_path / "safety.json"
        cfg.write_text(json.dumps(policy))
        monkeypatch.setenv("ABLETON_MCP_SAFETY_CONFIG", str(cfg))
        surface = SimpleNamespace(
            _production_instance="script",
            _song=SimpleNamespace(file_path=""),
            schedule_message=run_scheduled,
        )
        return process_command(surface, {"type": "get_script_info"})["result"]

    return factory


def status(report):
    client = SimpleNamespace(send_command=Mock(return_value=report))
    return json.loads(runtime.status(client))


def test_all_wire_dependencies_match_v1_fixtures_and_registered_handlers():
    for tool, selectors in CASES.items():
        for action, case in selectors.items():
            assert LEGACY[tool][action] == tuple(dict.fromkeys(c.name for c in case.commands))
    for tool, choices in BINDINGS.items():
        if tool in OFFLINE:
            continue
        for action, spec in choices.items():
            if spec.operation:
                assert set(required_commands(tool, action)) <= COMMANDS.keys()


def test_default_runtime_declines_deletions_and_queries(info):
    report = status(info({}))
    assert "delete_clip" in report["blocked_actions"]["arrangement_clip_management"]
    assert set(report["blocked_actions"]["recording_control"]) == {
        "get_status",
        "get_recording_length",
    }
    assert {"mute", "unmute", "disarm", "solo", "unsolo", "set_pan"} <= set(
        report["available_actions"]["track_management"]
    )
    enabled = status(info({"allow": {"delete": True}}))
    assert "delete_clip" in enabled["available_actions"]["arrangement_clip_management"]
    assert "delete_scene" in enabled["available_actions"]["structure_management"]


def test_read_only_keeps_inspection_and_declines_mutation(info):
    report = status(info({"read_only": True}))
    assert report["available_actions"]["track_management"] == ["get_info", "get_group_info"]
    assert report["available_actions"]["drum_rack_management"] == ["inspect"]
    assert report["available_actions"]["track_creation"] == []
    assert "set_tempo" in report["blocked_actions"]["session_control"]


@pytest.mark.parametrize(
    ("tool", "action", "command"),
    [
        ("notes_management", "replace_notes", "add_notes_to_clip"),
        ("arrangement_clip_management", "replace_notes", "remove_arrangement_clip_notes"),
        ("audio_capture", "capture_session_clip", "finish_audio_capture"),
        ("session_control", "create_locator", "get_session_info"),
        ("session_control", "set_loop_range", "set_loop_range"),
        ("browser_loading", "load_instrument_or_effect", "load_browser_item"),
        ("track_creation", "audio", "create_audio_track"),
        ("eq_control", "apply_preset", "set_device_parameter"),
    ],
)
def test_single_missing_or_denied_command_blocks_the_whole_action(info, tool, action, command):
    missing = info({})
    missing["capabilities"].remove(command)
    for report in [missing, info({"deny_commands": [command]})]:
        actual = status(report)
        assert action not in actual["available_actions"][tool]
        assert action in actual["blocked_actions"][tool]


def test_legacy_no_false_claims():
    report = status(legacy_script_info())
    assert "get_info" not in report["blocked_actions"]["session_control"]
    assert "mute" in report["blocked_actions"]["track_management"]
    assert "delete_clip" in report["blocked_actions"]["arrangement_clip_management"]
    assert "get_rack" in report["blocked_actions"]["rack_control"]
    assert not report["available_actions"]["track_management"]


def test_offline_release_works_without_extras(monkeypatch):
    monkeypatch.setattr(runtime.offline, "capabilities", dict)
    report = json.loads(runtime.status(None))
    assert report["available_actions"]["audio_analysis"] == ["release_recording"]


@pytest.mark.parametrize(
    ("tool", "selector", "deny"),
    [
        ("notes_management", "replace_notes", "add_notes_to_clip"),
        ("arrangement_clip_management", "replace_notes", "add_notes_to_arrangement_clip"),
        ("audio_capture", "capture_master", "finish_audio_capture"),
    ],
)
def test_transport_refusal_prevents_clear_or_capture_start(info, monkeypatch, tool, selector, deny):
    connection = AbletonConnection()
    exchange = Mock(return_value=info({"deny_commands": [deny]}))
    monkeypatch.setattr(connection, "_exchange", exchange)
    params = {"notes": [{"pitch": 64, "start": 1, "length": 1, "velocity": 99}], "clip_index": 0}
    result = invoke(
        tool,
        selector,
        {"track_index": 0, "clip_index": 0, "params": params},
        lambda: nullcontext(connection),
    )
    assert "permit" in result
    exchange.assert_called_once()
    assert json.loads(exchange.call_args.args[0])["type"] == "get_script_info"


@pytest.mark.parametrize("action", ["create_midi_clip", "duplicate_to_arrangement"])
def test_arrangement_placement_needs_explicit_host_protection(info, monkeypatch, action):
    tool = "arrangement_clip_management"
    report = info({})
    assert report.get("arrangement_no_overwrite") is True
    assert action in status(report)["available_actions"][tool]
    report.pop("arrangement_no_overwrite")
    for old in [legacy_script_info(), report, report | {"arrangement_no_overwrite": False}]:
        assert action in status(old)["blocked_actions"][tool]
        assert "list_clips" not in status(old)["blocked_actions"][tool]
        client = AbletonConnection()
        send = Mock(return_value=old)
        monkeypatch.setattr(client, "send_command", send)
        with pytest.raises(ValueError, match="updated Remote Script"):
            runtime.preflight(client, tool, action, {})
        send.assert_called_once_with("get_script_info", {})
