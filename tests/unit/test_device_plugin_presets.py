import pytest

from AbletonMCP_Remote_Script.device import DeviceMixin
from tests.helpers.live import FakeDevice, FakeSong, FakeTrack


class FakeScript(DeviceMixin):
    def __init__(self, device):
        self._song = FakeSong([FakeTrack(devices=[device])])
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


def test_preset_proxy_values_become_json_primitives():
    class Preset:
        def __str__(self):
            return "Warm"

    class Index:
        def __int__(self):
            return 0

    device = FakeDevice(presets=[Preset()], selected=Index())
    result = FakeScript(device)._get_plugin_presets(0, 0)

    assert result["selected_preset_index"] == 0
    assert result["selected_preset_name"] == "Warm"
