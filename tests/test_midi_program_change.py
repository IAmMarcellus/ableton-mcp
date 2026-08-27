from pathlib import Path
import sys
import types

import pytest


package_module = types.ModuleType("AbletonMCP_Remote_Script")
package_module.__path__ = [
    str(Path(__file__).resolve().parents[1] / "AbletonMCP_Remote_Script")
]
sys.modules.setdefault("AbletonMCP_Remote_Script", package_module)
sys.modules.setdefault("Live", types.ModuleType("Live"))

from AbletonMCP_Remote_Script.midi_program_change import MidiProgramChangeMixin


class FakeDevice:
    def __init__(self, name, class_name="PluginDevice"):
        self.name = name
        self.class_name = class_name


class FakeTrack:
    def __init__(self, devices):
        self.name = "Serum Track"
        self.devices = devices


class FakeSong:
    def __init__(self, devices):
        self.tracks = [FakeTrack(devices)]
        self.return_tracks = []


class FakeScript(MidiProgramChangeMixin):
    def __init__(self, devices):
        self._song = FakeSong(devices)
        self.logs = []
        self.sent_payloads = []

    def log_message(self, message):
        self.logs.append(message)

    def _send_program_change_helper_command(self, payload, helper_port=9879, timeout=1.0):
        self.sent_payloads.append(payload)
        return {
            "status": "ok",
            "helper": "AbletonMCP Program Change",
            "port": helper_port,
            "payload": payload,
        }


class LoadingFakeScript(FakeScript):
    def __init__(self, devices, status_failures=0, replace_target=False):
        super().__init__(devices)
        self.status_failures = status_failures
        self.replace_target = replace_target

    def _load_program_change_helper(self, track, target_device):
        helper = FakeDevice("AbletonMCP_ProgramChange", "MxDeviceMidiEffect")
        if self.replace_target:
            target_device = FakeDevice(target_device.name, target_device.class_name)
        track.devices[:] = [helper, target_device]
        return None

    def _send_program_change_helper_command(self, payload, helper_port=9879, timeout=1.0):
        if payload.get("action") == "status" and self.status_failures > 0:
            self.status_failures -= 1
            raise RuntimeError("helper not ready")
        return super()._send_program_change_helper_command(payload, helper_port, timeout)


class ReloadingFakeScript(LoadingFakeScript):
    def _delete_program_change_helper(self, track, device_index, device):
        del track.devices[device_index]


def test_ensure_program_change_bridge_finds_helper_before_target():
    helper = FakeDevice("AbletonMCP Program Change", "MaxMidiEffect")
    serum = FakeDevice("Serum 2")

    result = FakeScript([helper, serum])._ensure_midi_program_change_bridge({
        "track_index": 0,
        "target_device_index": 1,
        "load_if_missing": False,
    })

    assert result["status"] == "ok"
    assert result["bridge_device_index"] == 0
    assert result["target_device_index"] == 1
    assert result["target_device"]["device_name"] == "Serum 2"


def test_ensure_program_change_bridge_reports_initializing_after_load():
    serum = FakeDevice("Serum 2")
    script = LoadingFakeScript([serum], status_failures=1, replace_target=True)

    result = script._ensure_midi_program_change_bridge({
        "track_index": 0,
        "target_device_index": 0,
    })

    assert result["status"] == "setup_required"
    assert result["helper_ready"] is False
    assert result["bridge_device_index"] == 0
    assert result["target_device_index"] == 1
    assert result["target_device"]["device_name"] == "Serum 2"
    assert script.sent_payloads == []


def test_ensure_program_change_bridge_can_reload_existing_helper():
    helper = FakeDevice("AbletonMCP_ProgramChange", "MxDeviceMidiEffect")
    serum = FakeDevice("Serum 2")
    script = ReloadingFakeScript([helper, serum])

    result = script._ensure_midi_program_change_bridge({
        "track_index": 0,
        "target_device_index": 1,
        "force_reload": True,
    })

    assert result["status"] == "setup_required"
    assert result["bridge_device_index"] == 0
    assert result["target_device_index"] == 1
    assert "Reloaded Program Change helper" in result["warnings"][0]
    assert [device.name for device in script._song.tracks[0].devices] == [
        "AbletonMCP_ProgramChange",
        "Serum 2",
    ]


def test_send_program_change_uses_public_values():
    helper = FakeDevice("AbletonMCP Program Change", "MaxMidiEffect")
    serum = FakeDevice("Serum 2")
    script = FakeScript([helper, serum])

    result = script._send_midi_program_change({
        "track_index": 0,
        "target_device_index": 1,
        "bank": 1,
        "sub_bank": None,
        "program": 8,
        "channel": 1,
        "load_if_missing": False,
    })

    assert result["status"] == "sent"
    assert result["requested_program_change"] == {
        "bank": 1,
        "sub_bank": None,
        "program": 8,
        "channel": 1,
    }
    assert script.sent_payloads[-1] == {
        "action": "send",
        "bank": 1,
        "sub_bank": None,
        "program": 8,
        "channel": 1,
    }


def test_program_change_bridge_requires_helper_before_target():
    serum = FakeDevice("Serum 2")
    helper = FakeDevice("AbletonMCP Program Change", "MaxMidiEffect")

    result = FakeScript([serum, helper])._ensure_midi_program_change_bridge({
        "track_index": 0,
        "target_device_index": 0,
        "load_if_missing": False,
    })

    assert result["status"] == "setup_required"
    assert "before the target device" in result["message"]


def test_send_program_change_rejects_invalid_values():
    helper = FakeDevice("AbletonMCP Program Change", "MaxMidiEffect")
    serum = FakeDevice("Serum 2")

    with pytest.raises(ValueError, match="channel"):
        FakeScript([helper, serum])._send_midi_program_change({
            "track_index": 0,
            "target_device_index": 1,
            "program": 8,
            "channel": 17,
        })
