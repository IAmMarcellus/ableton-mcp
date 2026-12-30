"""Offline checks for command routing and the Live thread boundary."""

from __future__ import annotations

import importlib
import inspect
import sys
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock, patch

import pytest

import AbletonMCP_Remote_Script
from AbletonMCP_Remote_Script import utils
from AbletonMCP_Remote_Script.dispatch import COMMANDS, process_command
from AbletonMCP_Remote_Script.production import HANDLERS
from AbletonMCP_Remote_Script.scheduling import run_on_main_thread
from tests.helpers.live import FakeSong, run_scheduled

if TYPE_CHECKING:
    from AbletonMCP_Remote_Script.control_surface import AbletonMCP


def _dispatch(surface: Mock, command: dict[str, Any]) -> dict[str, Any]:
    return process_command(cast("AbletonMCP", surface), command)


def test_registry_is_importable_without_host_and_keeps_extended_timeouts() -> None:
    assert all(callable(spec.handler) for spec in COMMANDS.values())
    assert {
        name: spec.timeout
        for name, spec in COMMANDS.items()
        if spec.timeout != 10 and name not in HANDLERS
    } == {
        "start_audio_capture": 25,
        "finish_audio_capture": 25,
        "load_browser_item": 30,
        "drum_rack_management": 30,
    }
    assert COMMANDS["create_audio_clip"].timeout == 60
    assert not {"get_recording_status", "get_recording_length"}.intersection(COMMANDS)


@pytest.fixture(scope="module")
def surface_type() -> Iterator[type[AbletonMCP]]:
    """Assemble Live's actual mixins without opening a socket or importing the Live API."""

    class Host:
        def __init__(self, c_instance: object) -> None:
            self.song = Mock(return_value=c_instance)
            self.log_message = Mock()
            self.show_message = Mock()

    with (
        patch.object(utils, "get_ableton_connection_details", return_value=("localhost", 9877)),
        patch.object(AbletonMCP_Remote_Script, "control_surface", None, create=True),
        patch.dict(
            sys.modules, {"_Framework.ControlSurface": SimpleNamespace(ControlSurface=Host)}
        ),
    ):
        module = importlib.import_module("AbletonMCP_Remote_Script.control_surface")
        with patch.object(module.AbletonMCP, "start_server"):
            yield module.AbletonMCP


def test_live_entrypoint_composes_track_device_and_drum_mixins(
    surface_type: type[AbletonMCP],
) -> None:
    pad = SimpleNamespace(chains=[SimpleNamespace(devices=[object()])])
    device = SimpleNamespace(name="Kit", class_name="DrumGroupDevice", drum_pads=[pad])
    mixer = SimpleNamespace(volume=SimpleNamespace(value=0.5), panning=SimpleNamespace(value=0))
    track = SimpleNamespace(
        name="Drums",
        clip_slots=[],
        devices=[device],
        mixer_device=mixer,
        has_audio_input=False,
        has_midi_input=True,
        mute=False,
        solo=False,
        arm=False,
    )

    surface = AbletonMCP_Remote_Script.create_instance(FakeSong([track]))
    assert type(surface) is surface_type
    result = surface._process_command({"type": "get_track_info"})
    assert result["status"] == "success"
    assert result["result"]["devices"][0]["populated_pad_count"] == 1


# Both v1 reads and edits now use the Live thread.
V1_READS = frozenset(
    """
    audio_capture_status get_arrangement_automation get_arrangement_clip_notes get_arrangement_clips
    get_automation_recording_status get_browser_item get_browser_items_at_path get_browser_tree
    get_clip_envelope get_cue_points get_device_parameters get_group_info get_notes get_plugin_presets
    get_session_info get_sidechain_routing get_track_info get_track_input_routing get_track_monitoring
    get_track_routing_info midi_program_change_status native_program_change_status
    """.split()
)
V1_WRITES = frozenset(
    """
    add_automation_points add_notes_to_arrangement_clip add_notes_to_clip apply_eq_preset arm_track
    clear_arrangement_automation clear_clip_envelope continue_playing create_arrangement_midi_clip
    create_audio_track create_clip create_midi_track create_return_track delete_arrangement_clip
    disarm_track draw_automation_curve drum_rack_management duplicate_clip_to_arrangement
    ensure_midi_program_change_bridge finish_audio_capture fire_clip get_clip_program_change
    group_tracks inspect_clip_program_change_debug jump_by jump_to_cue_point load_audio_sample
    load_browser_item load_simpler_with_sample mute_track prepare_audio_capture
    remove_arrangement_clip_notes remove_notes_extended select_plugin_preset send_clip_program_change
    send_midi_program_change send_native_program_change set_arrangement_automation
    set_arrangement_clip_name set_clip_envelope set_clip_length set_clip_loop set_clip_name
    set_clip_program_change set_device_parameter set_eq_band set_eq_global set_loop_enabled
    set_loop_range set_send_level set_sidechain_routing set_song_time set_tempo set_track_input_routing
    set_track_monitoring set_track_name set_track_pan set_track_volume solo_track start_audio_capture
    start_automation_recording start_playback start_recording stop_automation_recording stop_clip
    stop_playback stop_recording ungroup_tracks unmute_track unsolo_track
    """.split()
)
UNSUPPORTED = {"get_browser_categories", "get_browser_items"}
METHOD_ALIASES = {
    "disarm_track": "_arm_track",
    "get_browser_items_at_path": "get_browser_items_at_path",
    "get_browser_tree": "get_browser_tree",
    "get_notes": "_get_notes_from_clip",
    "mute_track": "_set_track_mute",
    "unmute_track": "_set_track_mute",
    "solo_track": "_set_track_solo",
    "unsolo_track": "_set_track_solo",
}


def test_every_wire_command_has_exactly_one_policy():
    # Ruff F601 also rejects shadowed keys in the registry literal.
    assert V1_READS.isdisjoint(V1_WRITES)
    assert UNSUPPORTED.isdisjoint(V1_READS | V1_WRITES)
    assert COMMANDS.keys() == V1_READS | V1_WRITES | UNSUPPORTED | HANDLERS.keys() | {
        "get_script_info",
        "drain_passive_events",
    }
    assert all(spec.main_thread == (name not in UNSUPPORTED) for name, spec in COMMANDS.items())


@pytest.mark.parametrize("command", sorted(V1_READS | V1_WRITES))
def test_wire_command_invokes_one_real_signature_with_expected_policy(
    command: str, surface_type: type[AbletonMCP], monkeypatch, tmp_path
) -> None:
    if command == "delete_arrangement_clip":
        path = tmp_path / "safety.json"
        path.write_text('{"allow":{"delete":true},"saved_set_allow":{"delete":true}}')
        monkeypatch.setenv("ABLETON_MCP_SAFETY_CONFIG", str(path))
    method = METHOD_ALIASES.get(command, "_" + command)
    surface = Mock()
    surface.schedule_message.side_effect = run_scheduled
    handler = getattr(surface, method)
    handler.return_value = {"called": method}
    result = _dispatch(surface, {"type": command, "params": {"track_index": 0, "pan": 0.0}})

    assert result == {"status": "success", "result": {"called": method}}
    expected = ["schedule_message", method]
    assert [call[0] for call in surface.method_calls] == expected
    signature = inspect.signature(getattr(surface_type, method))
    signature.bind(surface, *handler.call_args.args, **handler.call_args.kwargs)


@pytest.mark.parametrize("command", sorted(UNSUPPORTED))
def test_legacy_browser_aliases_fail_without_live_calls(command: str) -> None:
    surface = Mock()
    result = _dispatch(surface, {"type": command})
    assert result["status"] == "error"
    assert "Unsupported browser command" in result["message"]
    assert not surface.method_calls


def test_read_is_scheduled_and_keeps_empty_results() -> None:
    surface = Mock()
    surface.schedule_message.side_effect = run_scheduled
    empty_result: dict[str, object] = {}
    surface._get_track_info.return_value = empty_result
    response = _dispatch(surface, {"type": "get_track_info", "params": {"track_index": 8}})
    assert response["status"] == "success"
    assert response["result"] == empty_result
    surface._get_track_info.assert_called_once_with(8)
    surface.schedule_message.assert_called_once()


def test_schedule_once_then_forward_wire_defaults() -> None:
    surface = Mock()
    surface.schedule_message.side_effect = run_scheduled
    surface._remove_notes_extended.return_value = {"success": True}
    result = _dispatch(surface, {"type": "remove_notes_extended", "params": {"track_index": 2}})
    assert result == {"status": "success", "result": {"success": True}}
    surface.schedule_message.assert_called_once()
    assert surface.schedule_message.call_args.args[0] == 0
    surface._remove_notes_extended.assert_called_once_with(2, 0, 0.0, 1e9, 0, 128)


def test_append_track_keeps_insertion_sentinel() -> None:
    surface = Mock()
    surface.schedule_message.side_effect = run_scheduled
    surface._create_midi_track.return_value = {"index": 4}
    assert _dispatch(surface, {"type": "create_midi_track"})["result"] == {"index": 4}
    surface._create_midi_track.assert_called_once_with(-1)


@pytest.mark.parametrize(
    "command",
    [{"type": "unknown"}, {"type": "set_tempo", "params": []}, {}, {"type": []}],
)
def test_unknown_or_invalid_command_never_scheduled(command: dict[str, Any]) -> None:
    surface = Mock()
    response = _dispatch(surface, command)
    assert response["status"] == "error"
    assert response["message"]
    surface.schedule_message.assert_not_called()


def test_exception_from_scheduled_command_becomes_one_error_response() -> None:
    surface = Mock()
    surface.schedule_message.side_effect = run_scheduled
    surface._start_recording.side_effect = ValueError("recording unavailable")
    assert _dispatch(surface, {"type": "start_recording"}) == {
        "status": "error",
        "message": "recording unavailable",
        "error": {"code": "invalid_request", "command": "start_recording", "details": {}},
    }
    surface._start_recording.assert_called_once()
    assert "recording unavailable" not in str(surface.log_message.call_args)


def test_scheduler_timeout_does_not_resubmit_the_command() -> None:
    schedule = Mock()
    command = Mock()
    with pytest.raises(TimeoutError, match="Operation timed out"):
        run_on_main_thread(schedule, command, timeout=0)
    schedule.assert_called_once()
    schedule.call_args.args[1]()
    command.assert_not_called()


def test_main_thread_assertion_after_callback_never_replays() -> None:
    def schedule(delay: int, task: Callable[[], None]) -> None:
        task()
        raise AssertionError("scheduler failed after invoking callback")

    command = Mock(return_value="done")
    assert run_on_main_thread(schedule, command, timeout=0) == "done"
    command.assert_called_once()


def test_delayed_callback_cannot_replay_main_thread_fallback() -> None:
    callbacks: list[Callable[[], None]] = []

    def schedule(delay: int, task: Callable[[], None]) -> None:
        callbacks.append(task)
        raise AssertionError("scheduler failed after queuing callback")

    command = Mock(return_value="done")
    assert run_on_main_thread(schedule, command, timeout=0) == "done"
    callbacks[0]()
    command.assert_called_once()


def test_worker_thread_cannot_execute_after_scheduler_refusal() -> None:
    from concurrent.futures import ThreadPoolExecutor

    schedule = Mock(side_effect=AssertionError("host refused"))
    command = Mock()
    with ThreadPoolExecutor(max_workers=1) as worker:
        future = worker.submit(run_on_main_thread, schedule, command, 0)
        with pytest.raises(AssertionError, match="host refused"):
            future.result(timeout=1)
    schedule.call_args.args[1]()
    command.assert_not_called()


@pytest.mark.parametrize("invalid", [None, [], "unstructured"])
def test_invalid_handler_results_are_not_reported_as_success(invalid):
    surface = Mock()
    surface.schedule_message.side_effect = run_scheduled
    surface._get_track_info.return_value = invalid
    response = _dispatch(surface, {"type": "get_track_info"})
    assert response["status"] == "error"
    assert response["message"]


def test_browser_search_finishes_before_remote_and_client_deadlines():
    from ableton_mcp.operations.playability import BROWSER_COMMAND_TIMEOUT_SECONDS
    from AbletonMCP_Remote_Script.browser import BROWSER_SEARCH_MAX_SECONDS

    assert (
        0
        < BROWSER_SEARCH_MAX_SECONDS
        < COMMANDS["load_browser_item"].timeout
        < BROWSER_COMMAND_TIMEOUT_SECONDS
    )
