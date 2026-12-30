"""Drive envelope replacement through the registry without accessing Live."""

from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call

import pytest

from AbletonMCP_Remote_Script.automation import AutomationMixin
from AbletonMCP_Remote_Script.dispatch import process_command
from tests.helpers.live import FakeClip, FakeClipSlot, FakeSong, FakeTrack, run_scheduled


class Surface(AutomationMixin):
    def __init__(self, command, envelope):
        self.command = command
        self.schedule_message = run_scheduled
        self.log_message = Mock()
        self.clip = FakeClip()
        self.clip.automation_envelope = Mock(return_value=envelope)
        self.parameter = SimpleNamespace(
            name="Volume", min=0, max=1, value=0.3, automation_envelope=envelope
        )
        track = FakeTrack(clip_slots=[FakeClipSlot(self.clip)])
        track.mixer_device = SimpleNamespace(volume=self.parameter)
        self._song = FakeSong([track])

    def send(self, **params):
        fields = {"device_name": "Mixer", "parameter_name": "Volume", **params}
        return process_command(self, {"type": self.command, "params": fields})


@pytest.fixture(params=["set_clip_envelope", "set_arrangement_automation"])
def command(request):
    return request.param


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        {"time": 0},
        {"value": 0.2},
        {"time": float("nan"), "value": 0.2},
        {"time": float("inf"), "value": 0.2},
        {"time": True, "value": 0.2},
        {"time": "0", "value": 0.2},
        {"time": 0, "value": float("nan")},
        {"time": 0, "value": float("-inf")},
        {"time": 0, "value": False},
        {"time": 0, "value": "0.2"},
    ],
)
def test_invalid_late_point_preserves_existing_envelope_and_input(command, invalid):
    envelope = Mock(spec=["clear_all", "insert_step"])
    points = [{"time": 0, "value": 2}, invalid]
    response = Surface(command, envelope).send(envelope_points=points)
    assert envelope.method_calls == []
    assert response["status"] == "error"
    assert points[0]["value"] == 2


def test_omitted_points_cannot_clear_automation(command):
    envelope = Mock(spec=["clear_all", "insert_step"])
    response = Surface(command, envelope).send()
    assert response["status"] == "error"
    assert envelope.method_calls == []


def test_explicit_empty_replacement_can_clear_without_an_insert_method(command):
    envelope = Mock(spec=["clear_all"])
    response = Surface(command, envelope).send(envelope_points=[])
    assert response["result"]["points_added"] == 0
    envelope.clear_all.assert_called_once_with()


@pytest.mark.parametrize("missing", ["envelope", "clear", "insert", "incompatible_insert"])
def test_missing_write_support_fails_before_clear(command, missing):
    envelope = Mock(spec=["clear_all", "insert_step"])
    if missing == "clear":
        del envelope.clear_all
    elif missing == "insert":
        del envelope.insert_step
    elif missing == "incompatible_insert":
        envelope.insert_step = lambda time, duration, value: None
    surface = Surface(command, None if missing == "envelope" else envelope)
    response = surface.send(envelope_points=[{"time": 1, "value": 0.5}])
    assert envelope.method_calls == []
    assert response["status"] == "error"
    assert response["message"]


@pytest.mark.parametrize("method", ["clear_all", "insert_step"])
def test_write_failure_reaches_the_wire_without_retry(command, method):
    envelope = Mock(spec=["clear_all", "insert_step"])
    getattr(envelope, method).side_effect = RuntimeError("Live rejected write")
    response = Surface(command, envelope).send(envelope_points=[{"time": 1, "value": 0.2}])
    assert response == {
        "status": "error",
        "message": "Live rejected write",
        "error": {"code": "execution_failed", "command": command, "details": {}},
    }
    envelope.clear_all.assert_called_once_with()
    assert envelope.insert_step.call_count == (1 if method == "insert_step" else 0)


def test_success_sorts_and_clamps_a_copy_in_existing_time_units(command):
    envelope = Mock(spec=["clear_all", "insert_step"])
    points = [{"time": 1.25, "value": 2}, {"time": 0.5, "value": -1, "shape": "step"}]
    original = deepcopy(points)
    response = Surface(command, envelope).send(envelope_points=points)
    assert points == original
    assert envelope.method_calls == [
        call.clear_all(),
        call.insert_step(0.5, 0),
        call.insert_step(1.25, 1),
    ]
    result = {
        "track_name": "Track",
        "device_name": "mixer",
        "parameter_name": "Volume",
        "envelope_points": [{"time": 0.5, "value": 0, "shape": "step"}, {"time": 1.25, "value": 1}],
        "points_added": 2,
    }
    if command == "set_clip_envelope":
        result["clip_name"] = "Clip"
    assert response == {"status": "success", "result": result}


def test_clip_retains_clear_and_add_point_fallbacks():
    envelope = Mock(spec=["clear", "add_point"])
    response = Surface("set_clip_envelope", envelope).send(
        envelope_points=[{"time": 1, "value": 0.5}]
    )
    assert response["status"] == "success"
    assert envelope.method_calls == [call.clear(), call.add_point(1, 0.5)]


@pytest.mark.parametrize("count", [-1, 0, 1, False])
def test_invalid_curve_count_cannot_clear_automation(count):
    envelope = Mock(spec=["clear_all", "insert_step"])
    response = Surface("draw_automation_curve", envelope).send(num_points=count)
    assert response["status"] == "error"
    assert envelope.method_calls == []


@pytest.mark.parametrize(
    ("curve", "midpoint"),
    [("linear", 0.5), ("exponential", 0.25), ("logarithmic", 2**-0.5), ("sine", 2**-0.5)],
)
def test_curve_writes_preserve_interpolation_and_units(curve, midpoint):
    envelope = Mock(spec=["clear_all", "insert_step"])
    response = Surface("draw_automation_curve", envelope).send(
        curve_type=curve, num_points=3, start_time=1, end_time=4, start_value=0, end_value=1
    )
    assert response["result"]["curve_type"] == curve
    assert envelope.method_calls == [
        call.clear_all(),
        call.insert_step(1, 0),
        call.insert_step(2.5, pytest.approx(midpoint)),
        call.insert_step(4, 1),
    ]


def test_add_points_rejects_a_partial_batch_before_replacing_existing_data():
    envelope = MagicMock(spec=["__len__", "clear_all", "insert_step"])
    response = Surface("add_automation_points", envelope).send(
        points=[{"time": 1, "value": 0.1}, {}]
    )
    assert response["status"] == "error"
    envelope.clear_all.assert_not_called()
    envelope.insert_step.assert_not_called()


def test_add_points_preserves_existing_points_and_reports_only_the_new_values():
    envelope = MagicMock(spec=["__len__", "__getitem__", "clear_all", "insert_step"])
    envelope.__len__.return_value = 1
    envelope.__getitem__.return_value = SimpleNamespace(time=2.0, value=0.4)
    response = Surface("add_automation_points", envelope).send(
        points=[{"time": 3, "value": 2}, {"time": 1, "value": 0.5}]
    )
    assert response["result"]["new_points"] == [{"time": 3, "value": 1}, {"time": 1, "value": 0.5}]
    assert response["result"]["points_added"] == 2
    assert envelope.method_calls == [
        call.clear_all(),
        call.insert_step(1, 0.5),
        call.insert_step(2.0, 0.4),
        call.insert_step(3, 1),
    ]
