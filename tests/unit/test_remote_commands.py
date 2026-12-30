"""Characterize device conversions and browser reads without loading Live."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from AbletonMCP_Remote_Script.browser import BrowserMixin
from AbletonMCP_Remote_Script.device import DeviceMixin
from AbletonMCP_Remote_Script.midi_program_change import MidiProgramChangeMixin
from tests.helpers.live import complete


def _device_with_parameters(*names: str) -> tuple[DeviceMixin, list[SimpleNamespace]]:
    params = [
        SimpleNamespace(name=name, value=0, is_enabled=True, is_quantized=False, min=-10, max=10)
        for name in names
    ]
    device = SimpleNamespace(name="EQ Eight", parameters=params)
    surface = DeviceMixin()
    surface._song = SimpleNamespace(tracks=[SimpleNamespace(devices=[device])])
    return surface, params


def test_eq_band_maps_to_existing_parameter_values_and_reports_musical_units() -> None:
    surface, params = _device_with_parameters(
        "1 Frequency A", "1 Gain A", "1 Resonance A", "1 Filter Type A"
    )
    result = surface._set_eq_band(0, 0, 0, frequency=40000, gain=0, q=0.1, filter_type="BELL")
    assert [param.value for param in params] == [1, 0.5, 0, 4]
    assert result["results"] == {"frequency": 20000, "gain": 0, "q": 0.1, "filter_type": "BELL"}


def test_eq_global_keeps_mode_scale_and_oversampling_conversions() -> None:
    surface, params = _device_with_parameters("Mode", "Scale", "Oversampling")
    surface._set_eq_global(0, 0, scale=1.25, mode="M/S", oversampling=True)
    assert [param.value for param in params] == [2, 0.5, 1]


def test_native_parameter_validation_and_quantized_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    surface, params = _device_with_parameters("Level", "Mode")
    monkeypatch.setattr(surface, "log_message", Mock(), raising=False)
    params[1].is_quantized = True
    params[1].value_items = ("Stereo", "Mono")
    surface._set_device_parameter(0, 0, parameter_index=0, value=-6)
    surface._set_device_parameter(0, 0, parameter_name="Mode", value="mOnO")
    assert [param.value for param in params] == [-6, 1]
    with pytest.raises(ValueError, match="out of range"):
        surface._set_device_parameter(0, 0, parameter_name="Level", value=11)
    assert params[0].value == -6


def test_browser_keeps_standard_category_order_and_case_insensitive_paths(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    preset = SimpleNamespace(name="Warm", uri="query:Other#Warm", is_loadable=True)
    folder = SimpleNamespace(name="Pads", children=[preset])
    browser = SimpleNamespace(
        sounds=SimpleNamespace(children=[folder]),
        drums=SimpleNamespace(children=[]),
        user_library=SimpleNamespace(name="Local", children=[]),
    )
    surface = BrowserMixin()
    monkeypatch.setattr(
        surface, "application", Mock(return_value=SimpleNamespace(browser=browser)), raising=False
    )
    tree = complete(surface.get_browser_tree())
    assert [item["name"] for item in tree["categories"]] == ["Sounds", "Drums", "User_library"]
    result = complete(surface.get_browser_items_at_path("Sounds/pADs"))
    assert result["items"][0]["uri"] == preset.uri


def test_standard_browser_root_need_not_appear_in_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    class Browser:
        sounds = SimpleNamespace(name="Sounds", children=[])

        def __dir__(self) -> list[str]:
            return []

    surface = BrowserMixin()
    monkeypatch.setattr(
        surface, "application", Mock(return_value=SimpleNamespace(browser=Browser())), raising=False
    )
    assert complete(surface.get_browser_items_at_path("SOUNDS"))["name"] == "Sounds"


def test_helper_reload_matches_target_even_when_old_proxy_is_invalid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    surface = MidiProgramChangeMixin()
    target = SimpleNamespace(name="Instrument", class_name="PluginDevice")
    track = SimpleNamespace(devices=[SimpleNamespace(name="Helper"), target])

    def remove_helper(track: SimpleNamespace) -> list[str]:
        track.devices[:] = [SimpleNamespace(**vars(target))]
        del target.name, target.class_name
        return ["Helper"]

    monkeypatch.setattr(surface, "_remove_program_change_helpers_on_track", remove_helper)
    assert surface._reload_bridge_target(track, target, 1, []) == 0


@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
def test_native_parameter_rejects_nonfinite_strings_before_writing(value):
    surface, params = _device_with_parameters("Level")
    surface.log_message = Mock()
    with pytest.raises(ValueError, match="out of range"):
        surface._set_device_parameter(0, 0, parameter_name="Level", value=value)
    assert params[0].value == 0


@pytest.mark.parametrize("value", [False, 0.75, -0.5])
def test_quantized_parameter_requires_a_whole_choice_index(value):
    surface, params = _device_with_parameters("Mode")
    surface.log_message = Mock()
    params[0].is_quantized = True
    params[0].value_items = ("Stereo", "Mono")
    params[0].value = 1
    with pytest.raises(ValueError, match="integer"):
        surface._set_device_parameter(0, 0, parameter_index=0, value=value)
    assert params[0].value == 1


def test_remote_eq_preset_preserves_band_order_and_gains():
    surface, params = _device_with_parameters(*(f"{i} Gain A" for i in range(1, 9)))
    result = surface._apply_eq_preset(0, 0, "flat")
    assert result["bands_modified"] == [f"Band {i}" for i in range(1, 9)]
    assert [p.value for p in params] == [0.5] * 8
