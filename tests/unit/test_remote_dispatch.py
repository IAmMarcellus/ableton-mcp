"""Offline checks for command routing and the Live thread boundary."""

from __future__ import annotations

import importlib
import sys
from collections.abc import Callable
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock, patch

import pytest

import AbletonMCP_Remote_Script
from AbletonMCP_Remote_Script import utils
from AbletonMCP_Remote_Script.dispatch import COMMANDS, process_command
from AbletonMCP_Remote_Script.scheduling import run_on_main_thread

if TYPE_CHECKING:
    from AbletonMCP_Remote_Script.control_surface import AbletonMCP


def _run_scheduled(delay: int, task: Callable[[], None]) -> None:
    assert delay == 0
    task()


def _dispatch(surface: Mock, command: dict[str, Any]) -> dict[str, Any]:
    return process_command(cast("AbletonMCP", surface), command)


def test_registry_is_importable_without_host_and_keeps_extended_timeouts() -> None:
    assert all(callable(spec.handler) for spec in COMMANDS.values())
    assert {name: spec.timeout for name, spec in COMMANDS.items() if spec.timeout != 10} == {
        "start_audio_capture": 25,
        "finish_audio_capture": 25,
        "load_browser_item": 30,
        "drum_rack_management": 30,
    }
    assert not {"get_recording_status", "get_recording_length"}.intersection(COMMANDS)


def test_live_entrypoint_composes_track_device_and_drum_mixins(
    monkeypatch: pytest.MonkeyPatch,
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

    class Host:
        def __init__(self, c_instance: object) -> None:
            self.song = Mock(return_value=SimpleNamespace(tracks=[track]))
            self.log_message = Mock()
            self.show_message = Mock()

    # Keep the fake framework and its imported module local to this test.
    monkeypatch.setattr(
        utils, "get_ableton_connection_details", Mock(return_value=("localhost", 9877))
    )
    monkeypatch.setattr(AbletonMCP_Remote_Script, "control_surface", None, raising=False)
    with patch.dict(
        sys.modules, {"_Framework.ControlSurface": SimpleNamespace(ControlSurface=Host)}
    ):
        module = importlib.import_module("AbletonMCP_Remote_Script.control_surface")
        with patch.object(module.AbletonMCP, "start_server"):
            surface = AbletonMCP_Remote_Script.create_instance(object())
            result = surface._process_command({"type": "get_track_info"})
    assert result["status"] == "success"
    assert result["result"]["devices"][0]["populated_pad_count"] == 1


def test_read_runs_inline_and_keeps_empty_results() -> None:
    surface = Mock()
    empty_result: dict[str, object] = {}
    surface._get_track_info.return_value = empty_result
    response = _dispatch(surface, {"type": "get_track_info", "params": {"track_index": 8}})
    assert response["status"] == "success"
    assert response["result"] == empty_result
    surface._get_track_info.assert_called_once_with(8)
    surface.schedule_message.assert_not_called()


def test_schedule_once_then_forward_wire_defaults() -> None:
    surface = Mock()
    surface.schedule_message.side_effect = _run_scheduled
    surface._remove_notes_extended.return_value = {"success": True}
    result = _dispatch(surface, {"type": "remove_notes_extended", "params": {"track_index": 2}})
    assert result == {"status": "success", "result": {"success": True}}
    surface.schedule_message.assert_called_once()
    assert surface.schedule_message.call_args.args[0] == 0
    surface._remove_notes_extended.assert_called_once_with(2, 0, 0.0, 1e9, 0, 128)


def test_append_track_keeps_insertion_sentinel() -> None:
    surface = Mock()
    surface.schedule_message.side_effect = _run_scheduled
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
    surface.schedule_message.side_effect = _run_scheduled
    surface._start_recording.side_effect = ValueError("recording unavailable")
    assert _dispatch(surface, {"type": "start_recording"}) == {
        "status": "error",
        "message": "recording unavailable",
    }
    surface._start_recording.assert_called_once()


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
