import pytest
from pathlib import Path
import sys
import types


package_module = types.ModuleType("AbletonMCP_Remote_Script")
package_module.__path__ = [
    str(Path(__file__).resolve().parents[1] / "AbletonMCP_Remote_Script")
]
framework_module = types.ModuleType("_Framework")
control_surface_module = types.ModuleType("_Framework.ControlSurface")
control_surface_module.ControlSurface = object
sys.modules.setdefault("AbletonMCP_Remote_Script", package_module)
sys.modules.setdefault("_Framework", framework_module)
sys.modules.setdefault("_Framework.ControlSurface", control_surface_module)
sys.modules.setdefault("Live", types.ModuleType("Live"))

from AbletonMCP_Remote_Script.device import DeviceMixin


class FakeDevice:
    def __init__(self, name="Serum", class_name="PluginDevice", presets=None, selected=0):
        self.name = name
        self.class_name = class_name
        self.can_have_drum_pads = False
        self.can_have_chains = False
        if presets is not None:
            self.presets = presets
            self.selected_preset_index = selected


class FakeTrack:
    def __init__(self, devices):
        self.devices = devices


class FakeSong:
    def __init__(self, tracks):
        self.tracks = tracks
        self.return_tracks = []


class FakeScript(DeviceMixin):
    def __init__(self, device):
        self._song = FakeSong([FakeTrack([device])])
        self.logs = []

    def log_message(self, message):
        self.logs.append(message)


def test_get_plugin_presets_returns_host_exposed_presets():
    device = FakeDevice(presets=["Init", "BA Warm Bass"], selected=1)

    result = FakeScript(device)._get_plugin_presets(0, 0)

    assert result["supports_plugin_presets"] is True
    assert result["selected_preset_index"] == 1
    assert result["selected_preset_name"] == "BA Warm Bass"
    assert result["presets"] == [
        {"index": 0, "name": "Init"},
        {"index": 1, "name": "BA Warm Bass"},
    ]


def test_get_plugin_presets_marks_unsupported_device():
    device = FakeDevice(name="Operator", class_name="Operator")

    result = FakeScript(device)._get_plugin_presets(0, 0)

    assert result["supports_plugin_presets"] is False
    assert result["presets"] == []
    assert result["selected_preset_index"] is None


def test_select_plugin_preset_by_case_insensitive_name():
    device = FakeDevice(presets=["Init", "LD Bright Lead"], selected=0)

    result = FakeScript(device)._select_plugin_preset(
        0,
        0,
        preset_name="ld bright lead",
    )

    assert result["status"] == "ok"
    assert result["selected_preset_index"] == 1
    assert result["selected_preset_name"] == "LD Bright Lead"
    assert device.selected_preset_index == 1


def test_select_plugin_preset_rejects_missing_name():
    device = FakeDevice(presets=["Init"], selected=0)

    with pytest.raises(ValueError, match="not found"):
        FakeScript(device)._select_plugin_preset(0, 0, preset_name="Missing")


def test_select_plugin_preset_returns_unsupported_result():
    device = FakeDevice(name="Operator", class_name="Operator")

    result = FakeScript(device)._select_plugin_preset(0, 0, preset_index=0)

    assert result["status"] == "unsupported"
    assert result["supports_plugin_presets"] is False
