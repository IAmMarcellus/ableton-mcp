"""Exercise musical conversions against the Remote Script's native parameter API."""

import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from ableton_mcp.tools import device, eq
from ableton_mcp.transport.protocol import decode_response, encode_command
from AbletonMCP_Remote_Script.device import DeviceMixin
from AbletonMCP_Remote_Script.dispatch import process_command
from tests.helpers.live import FakeDevice, FakeSong, FakeTrack, run_scheduled

FILTERS = (
    "Low Cut 48",
    "Low Cut 12",
    "Low Shelf",
    "Bell",
    "Notch",
    "High Shelf",
    "High Cut 12",
    "High Cut 48",
)


class ParameterSurface(DeviceMixin):
    def __init__(self, parameter):
        plugin = FakeDevice(name="EQ Eight", class_name="Eq8")
        plugin.parameters = [parameter]
        self._song = FakeSong([FakeTrack(devices=[plugin])])
        self.schedule_message = Mock(side_effect=run_scheduled)
        self.log_message = Mock()
        self.commands = []

    def send_command(self, name, params):
        self.commands.append(name)
        request = json.loads(encode_command(name, params))
        return decode_response(json.dumps(process_command(self, request)).encode())


@pytest.fixture
def connect_parameter(monkeypatch):
    def connect(name, choices):
        parameter = SimpleNamespace(
            name=name,
            value=0,
            min=0,
            max=len(choices) - 1,
            is_enabled=True,
            is_quantized=True,
            value_items=choices,
        )
        surface = ParameterSurface(parameter)
        parameter.commands = surface.commands
        for adapter in (eq, device):
            monkeypatch.setattr(adapter, "get_ableton_connection", lambda: nullcontext(surface))
        return parameter

    return connect


@pytest.mark.parametrize("index", range(len(FILTERS)))
def test_musical_filter_choices_round_trip_as_native_indices(connect_parameter, index):
    parameter = connect_parameter("1 Filter Type A", FILTERS)
    params = {"parameter_name": parameter.name, "value": FILTERS[index]}
    result = device.device_parameters(None, "set_musical", 0, 0, params)
    assert result.startswith("Set parameter"), result
    assert parameter.value == index
    readback = json.loads(device.device_parameters(None, "get_musical_values", 0, 0))
    item = readback["parameters"][parameter.name]
    assert item["musical_value"] == FILTERS[index]
    assert item["normalized_value"] == pytest.approx(index / 7)


@pytest.mark.parametrize(("alias", "index"), [("bell", 3), ("high_cut", 7)])
def test_eq_filter_alias_selects_the_native_item(connect_parameter, alias, index):
    parameter = connect_parameter("1 Filter Type A", FILTERS)
    result = eq.eq_control(None, "set_band", 0, 0, {"band_index": 0, "type": alias})
    assert result.startswith("Set EQ band"), result
    assert parameter.value == index


@pytest.mark.parametrize(("mode", "index"), [("l/r", 1), ("m/s", 2)])
def test_eq_mode_uses_all_three_host_choices(connect_parameter, mode, index):
    parameter = connect_parameter("Mode", ("Stereo", "L/R", "M/S"))
    result = eq.eq_control(None, "set_global", 0, 0, {"mode": mode})
    assert result.startswith("Set EQ global"), result
    assert parameter.value == index


def test_raw_set_still_uses_native_indices(connect_parameter):
    parameter = connect_parameter("1 Filter Type A", FILTERS)
    params = {"parameter_name": parameter.name, "value": 1}
    result = device.device_parameters(None, "set", 0, 0, params)
    assert result.startswith("Set parameter"), result
    assert parameter.value == 1


def test_musical_mode_matches_host_labels_when_host_also_lists_stereo(connect_parameter):
    parameter = connect_parameter("Mode", ("Stereo", "L/R", "M/S"))
    params = {"parameter_name": "Mode", "value": "l/r"}
    result = device.device_parameters(None, "set_musical", 0, 0, params)
    assert result.startswith("Set parameter"), result
    assert parameter.value == 1
    parameter.value = 0
    readback = json.loads(device.device_parameters(None, "get_musical_values", 0, 0))
    assert readback["parameters"]["Mode"]["musical_value"] == "Stereo"


def test_incompatible_choice_count_rejects_entire_eq_edit(connect_parameter):
    param = connect_parameter("1 Filter Type A", ("First", "Second"))
    params = {"band_index": 0, "gain": 3, "type": "bell"}
    result = eq.eq_control(None, "set_band", 0, 0, params)
    assert result.startswith("Error: ") and "choice" in result
    assert param.value == 0
    assert param.commands == ["get_device_parameters"]


def test_eq_filter_uses_the_reported_order(connect_parameter):
    parameter = connect_parameter("1 Filter Type A", tuple(reversed(FILTERS)))
    result = eq.eq_control(None, "set_band", 0, 0, {"band_index": 0, "type": "bell"})
    assert result.startswith("Set EQ band"), result
    assert parameter.value == 4
