"""EQ edits must be validated as a group and acknowledged individually."""

import math

import pytest

from ableton_mcp.domain.parameters.presets import EQ_PRESETS
from ableton_mcp.tools.dispatch import invoke
from ableton_mcp.transport.protocol import RemoteError
from tests.helpers.operations import Command, FakeClient

DEVICE = {"track_index": 1, "device_index": 2}
DESCRIBE = Command("get_device_parameters", DEVICE)


def call_eq(client: FakeClient, action: str, **params: object) -> str:
    result = invoke("eq_control", action, {**DEVICE, "params": params}, client.connection)
    assert not client.borrowed
    assert client.borrow_count == 1
    return result


def write(name: str, value: float) -> Command:
    return Command("set_device_parameter", {**DEVICE, "parameter_name": name, "value": value})


@pytest.mark.parametrize(
    ("action", "params"),
    [
        ("set_global", {"scale": 1.25, "mode": "quad"}),
        ("set_global", {"scale": 1.25, "mode": 3}),
        ("set_global", {"scale": 1.25, "mode": 0.5}),
        ("set_global", {"scale": math.nan}),
        ("set_global", {"scale": 1.25, "mode": "M/S", "oversampling": "false"}),
        ("set_band", {"band_index": 0, "frequency": 500, "gain": 100}),
        ("set_band", {"band_index": 0, "gain": -2, "resonance": 0}),
        ("set_band", {"band_index": 0, "gain": -2, "type": "unknown"}),
        ("set_band", {"band_index": 0, "gain": -2, "type": 1.5}),
        ("set_band", {"band_index": 0, "gain": True}),
        ("set_band_musical", {"band_index": 7, "gain": 1, "q": math.inf}),
        ("set_band_musical", {"band_index": 7, "frequency": "bad", "gain": -1}),
        ("set_band_musical", {"band_index": 7, "filter_type": "unknown"}),
    ],
)
def test_invalid_request_rejected_before_any_edits(action, params):
    client = FakeClient()
    result = call_eq(client, action, **params)
    assert result.startswith("Error: "), result
    assert client.calls == [DESCRIBE]


def test_all_preset_bands_are_converted_before_writing(monkeypatch):
    client = FakeClient()
    monkeypatch.setitem(EQ_PRESETS["bass_boost"]["bands"][1], "gain", 100)
    result = call_eq(client, "apply_preset", preset_type="bass_boost")
    assert result.startswith("Error: ")
    assert client.calls == [DESCRIBE]


def test_oversized_later_parameter_prevents_the_first_write(monkeypatch):
    from ableton_mcp.transport import protocol

    client = FakeClient()
    limit = len(protocol.encode_command("set_device_parameter", write("Scale", 0.5).params))
    monkeypatch.setattr(protocol, "MAX_REQUEST_BYTES", limit)
    result = call_eq(client, "set_global", scale=1.25, oversampling=True)
    assert result.startswith("Error: ") and "exceeds" in result
    assert client.calls == [DESCRIBE]


@pytest.mark.parametrize(
    "invalid",
    [
        {},
        {"parameter_name": "Mode", "value": 0.5},
        {"parameter_name": "Scale", "value": None},
        {"parameter_name": "Scale", "value": math.nan},
        {"parameter_name": "Scale", "value": 0.5, "status": "error"},
    ],
)
def test_missing_or_mismatched_confirmation_aborts_remaining_edits(invalid):
    class Unconfirmed(FakeClient):
        def send_command(self, command_type, params=None, max_total_seconds=30.0):
            result = super().send_command(command_type, params, max_total_seconds)
            if command_type == "set_device_parameter":
                return invalid
            return result

    client = Unconfirmed()
    result = call_eq(client, "set_global", scale=1.25, mode="M/S")
    assert result.startswith("Error: ") and "Scale" in result
    assert client.calls == [DESCRIBE, write("Scale", 0.5)]


def test_device_preset_stops_on_a_rejection():
    client = FakeClient()
    client.failures["set_device_parameter"] = RemoteError("Parameter disabled")
    result = call_eq(client, "apply_device_preset", preset_name="delay_slap")
    assert result.startswith("Error: ") and "Parameter disabled" in result
    assert client.calls == [DESCRIBE, write("Time", 100)]


@pytest.mark.parametrize("mode", ["M/S", 2])
def test_global_preserves_mode_aliases_clamping_and_order(mode):
    client = FakeClient()
    result = call_eq(client, "set_global", scale=3, mode=mode, oversampling=0)
    assert result == f"Set EQ global parameters: scale: 3, mode: {mode}, oversampling: off"
    assert client.calls == [DESCRIBE, write("Scale", 1), write("Mode", 1), write("Oversampling", 0)]


def test_band_preserves_unit_strings_aliases_and_order():
    client = FakeClient()
    result = call_eq(
        client, "set_band", band_index=0, frequency="20 Hz", gain=0, resonance=0.1, type="high_cut"
    )
    assert result == "Set EQ band 1: frequency: 20 Hz, gain: +0.0 dB, Q: 0.10, type: high_cut"
    assert client.calls == [
        DESCRIBE,
        write("1 Frequency A", 0),
        write("1 Gain A", 0.5),
        write("1 Resonance A", 0),
        write("1 Filter Type A", 1),
    ]
