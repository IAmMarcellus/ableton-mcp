"""Host authorizes direct commands independently of client-side planning."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from AbletonMCP_Remote_Script.dispatch import process_command
from AbletonMCP_Remote_Script.production_core import EditError
from tests.helpers.live import run_scheduled


@pytest.fixture
def surface(monkeypatch, tmp_path):
    path = tmp_path / "policy.json"
    path.write_text("{}")
    monkeypatch.setenv("ABLETON_MCP_SAFETY_CONFIG", str(path))
    song = SimpleNamespace(file_path="", begin_undo_step=Mock(), end_undo_step=Mock())
    return SimpleNamespace(
        _production_instance="host",
        _song=song,
        _delete_arrangement_clip=Mock(return_value={}),
        _get_track_info=Mock(return_value={}),
        _start_playback=Mock(return_value={}),
        _remove_notes_extended=Mock(return_value={}),
        schedule_message=run_scheduled,
        path=path,
    )


def call(surface, name, **params):
    return process_command(surface, {"type": name, "params": params})


def test_guards_nested_delete_and_saved_groups(surface):
    info = call(surface, "get_script_info")["result"]
    assert "get_script_info" in info["capabilities"]
    assert "get_browser_categories" not in info["capabilities"]
    assert not info["permissions"]["delete"]
    for name in ["delete_arrangement_clip", "edit_structure"]:
        result = call(surface, name, action="delete_clip")
        assert result["error"]["code"] == "safety_refused"
    surface._song.begin_undo_step.assert_not_called()
    assert call(surface, "remove_notes_extended")["status"] == "success"
    surface.path.write_text('{"allow":{"delete":true}}')
    assert call(surface, "delete_arrangement_clip")["status"] == "success"
    surface._song.file_path = "saved"
    assert call(surface, "delete_arrangement_clip")["status"] == "error"
    del surface._song.file_path
    assert call(surface, "delete_arrangement_clip")["status"] == "error"
    surface.path.write_text('{"allow":{"delete":true},"saved_set_allow":{"delete":true}}')
    assert call(surface, "get_script_info")["result"]["permissions"]["delete"]
    assert call(surface, "delete_arrangement_clip")["status"] == "success"


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "[]",
        "{",
        '{"allow":{"playback":1}}',
        '{"read_only":true,"read_only":false}',
        '{"deny_commands":["missing"]}',
        '{"allow_commands":"start_playback"}',
        '{"unknown":true}',
    ],
)
def test_bad_config_keeps_reads_and_refuses_writes(surface, raw):
    if raw is None:
        surface.path.unlink()
    else:
        surface.path.write_text(raw)
    assert not call(surface, "get_script_info")["result"]["policy_valid"]
    assert call(surface, "get_track_info")["status"] == "success"
    assert call(surface, "start_playback")["error"]["code"] == "safety_refused"
    surface._start_playback.assert_not_called()


@pytest.mark.parametrize(
    "config",
    [
        {"read_only": True},
        {"allow_commands": ["start_playback"], "deny_commands": ["start_playback"]},
        {"allow_commands": []},
        {"allow_commands": ["start_playback"], "allow": {"playback": False}},
    ],
)
def test_hard_denials_are_not_overridden(surface, config):
    surface.path.write_text(json.dumps(config))
    assert not call(surface, "get_script_info")["result"]["permissions"]["start_playback"]
    assert call(surface, "start_playback")["error"]["code"] == "safety_refused"
    surface._start_playback.assert_not_called()


def test_undo_and_rollback_detail(surface):
    assert call(surface, "get_track_info")["status"] == "success"
    surface._song.begin_undo_step.assert_not_called()
    surface._start_playback.side_effect = EditError(
        "rollback_failed", "failure", rollback_complete=False
    )
    result = call(surface, "start_playback")
    assert result["error"]["code"] == "rollback_failed"
    assert result["error"]["details"] == {"rollback_complete": False}
    surface._song.begin_undo_step.assert_called_once()
    surface._song.end_undo_step.assert_called_once()


@pytest.mark.parametrize("name", ["send_clip_program_change", "send_native_program_change"])
@pytest.mark.parametrize(
    "denied", ["set_clip_program_change", "get_clip_program_change", "fire_clip", "set_clip_name"]
)
def test_program_send_respects_nested_command_denials(surface, name, denied):
    surface.path.write_text(json.dumps({"deny_commands": [denied]}))
    assert not call(surface, "get_script_info")["result"]["permissions"][name]
    assert call(surface, name, program=1)["error"]["code"] == "safety_refused"
    surface._song.begin_undo_step.assert_not_called()


@pytest.mark.parametrize(
    "name", ["send_clip_program_change", "send_native_program_change", "send_midi_program_change"]
)
def test_saved_set_nested_program_permissions(surface, name):
    surface._song.file_path = "saved"
    group = "structure" if name == "send_midi_program_change" else "editing"
    surface.path.write_text(json.dumps({"saved_set_allow": {group: False}}))
    assert not call(surface, "get_script_info")["result"]["permissions"][name]
    assert call(surface, name, program=1)["error"]["code"] == "safety_refused"


@pytest.mark.parametrize("name", ["ensure_midi_program_change_bridge", "send_midi_program_change"])
@pytest.mark.parametrize("reload", ["force_reload", "reload_helper"])
def test_reload_requires_structure_even_if_loading_is_disabled(surface, name, reload):
    surface.path.write_text('{"allow":{"structure":false}}')
    assert (
        call(surface, name, load_if_missing=False, **{reload: True})["error"]["code"]
        == "safety_refused"
    )


@pytest.mark.parametrize("denied", ["ensure_midi_program_change_bridge", "load_browser_item"])
def test_max_send_cannot_bypass_command_policy(surface, denied):
    surface.path.write_text(json.dumps({"deny_commands": [denied]}))
    assert not call(surface, "get_script_info")["result"]["permissions"]["send_midi_program_change"]
    assert call(surface, "send_midi_program_change")["error"]["code"] == "safety_refused"


@pytest.mark.parametrize("name", ["send_clip_program_change", "send_native_program_change"])
def test_reuse_allowed_but_creation_requires_structural_permission(surface, name):
    from AbletonMCP_Remote_Script.commands.clip_program_change import ClipProgramChangeMixin
    from tests.helpers.live import FakeClip, FakeClipSlot, FakeSong, FakeTrack

    script = ClipProgramChangeMixin()
    script.log_message = Mock()
    script.schedule_message = run_scheduled
    slot = FakeClipSlot()
    script._song = FakeSong([FakeTrack(clip_slots=[slot])])
    surface.path.write_text('{"allow":{"structure":false}}')
    args = {"program": 1, "track_index": 0, "_allow_create_clip": True, "_allow_create_scene": True}
    assert call(script, name, **args)["error"]["code"] == "safety_refused"
    assert not slot.has_clip and not slot.fired
    slot.clip = FakeClip(name="[AbletonMCP PC] Original")
    slot.has_clip = True
    assert call(script, name, **args)["result"]["fired"]


@pytest.mark.parametrize("denied", ["create_clip", "edit_structure"])
def test_no_scene_appended_if_nested_clip_creation_blocked(surface, denied):
    from AbletonMCP_Remote_Script.commands.clip_program_change import ClipProgramChangeMixin
    from tests.helpers.live import FakeClip, FakeClipSlot, FakeSong, FakeTrack

    script = ClipProgramChangeMixin()
    script.log_message = Mock()
    script.schedule_message = run_scheduled
    slot = FakeClipSlot(FakeClip())
    script._song = FakeSong([FakeTrack(clip_slots=[slot])])
    surface.path.write_text(json.dumps({"deny_commands": [denied]}))
    assert (
        call(script, "send_native_program_change", track_index=0, program=1)["error"]["code"]
        == "safety_refused"
    )
    assert len(script._song.scenes) == 1 and not slot.fired
