"""In-memory CommandClient with deterministic replies and observable connection lifetime."""

from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from typing import Any, NamedTuple

from ableton_mcp.operations.context import CommandClient
from AbletonMCP_Remote_Script.dispatch import COMMANDS


class Command(NamedTuple):
    name: str
    params: dict[str, Any]
    timeout: float = 30.0


# 7/8 makes both the numerator and denominator matter for bar conversions.
SESSION_INFO = {"signature_numerator": 7, "signature_denominator": 8}
WIRE_NOTE = {"pitch": 60, "time": 1.75, "duration": 0.875, "velocity": 90, "mute": True}
TRACK_INFO = {
    "name": "Keys",
    "is_midi_track": True,
    "devices": [{"name": "Operator", "class_name": "Operator"}],
    "clip_slots": [{"has_clip": False}, {"has_clip": True, "name": "Intro"}],
}
DEVICE_INFO = {
    "device_name": "EQ Eight",
    "parameters": [
        {"name": "1 Gain A", "value": 0.5},
        {"name": "1 Frequency A", "value": 0.25},
    ],
}
REPLIES = {
    "get_session_info": SESSION_INFO,
    "get_track_info": TRACK_INFO,
    "get_track_routing_info": {
        "track_name": "Keys",
        "sends": [{"send_index": 0, "return_track_name": "A", "level": 0.2}],
    },
    "get_cue_points": {"cue_points": [{"time": 7.0}]},
    "get_arrangement_clips": {
        "arrangement_clips": [{"start_time": 7.0, "length": 3.5, "end_time": 10.5}]
    },
    "get_notes": {"notes": [WIRE_NOTE]},
    "get_arrangement_clip_notes": {"notes": [WIRE_NOTE], "start_time": 7.0},
    "get_device_parameters": DEVICE_INFO,
    "get_browser_tree": {"total_folders": 1, "categories": [{"name": "Drums", "children": []}]},
    "load_browser_item": {"loaded": True, "new_devices": ["Drum Rack"]},
    "start_audio_capture": {"duration_seconds": 2.0, "duration_beats": 4.0},
    "finish_audio_capture": {"restore": {"completed": True}},
}


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[Command] = []
        self.replies: dict[str, dict[str, Any]] = deepcopy(REPLIES)
        self.failures: dict[str, Exception] = {}
        self.borrowed = False
        self.borrow_count = 0

    @contextmanager
    def connection(self) -> Iterator[CommandClient]:
        assert not self.borrowed, "Nested connection checkout"
        self.borrowed = True
        self.borrow_count += 1
        try:
            yield self
        finally:
            self.borrowed = False

    def send_command(
        self,
        command_type: str,
        params: dict[str, Any] | None = None,
        max_total_seconds: float = 30.0,
    ) -> dict[str, Any]:
        assert self.borrowed, "Command sent outside the connection context"
        assert command_type in COMMANDS, f"Missing Remote Script route: {command_type}"
        payload = deepcopy(params or {})
        self.calls.append(Command(command_type, payload, max_total_seconds))
        if command_type in self.failures:
            raise self.failures[command_type]
        if command_type in {"create_audio_track", "create_midi_track", "create_return_track"}:
            return {"index": 5, "name": "Created track"}
        if command_type == "set_device_parameter":
            return {
                "device_name": self.replies["get_device_parameters"]["device_name"],
                "parameter_name": payload.get("parameter_name") or "1 Gain A",
                "value": payload["value"],
            }
        return deepcopy(self.replies.get(command_type, {"status": "ok"}))
