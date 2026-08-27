import importlib.util
import pathlib
import sys
import types


REMOTE_SCRIPT_DIR = pathlib.Path(__file__).resolve().parents[1] / "AbletonMCP_Remote_Script"
package = types.ModuleType("AbletonMCP_Remote_Script")
package.__path__ = [str(REMOTE_SCRIPT_DIR)]
sys.modules.setdefault("AbletonMCP_Remote_Script", package)
sys.modules.setdefault("Live", types.ModuleType("Live"))


def load_remote_module(name):
    spec = importlib.util.spec_from_file_location(
        "AbletonMCP_Remote_Script.{0}".format(name),
        REMOTE_SCRIPT_DIR / "{0}.py".format(name),
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["AbletonMCP_Remote_Script.{0}".format(name)] = module
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


DrumRackMixin = load_remote_module("drum_rack").DrumRackMixin
TrackMixin = load_remote_module("track").TrackMixin


class FakeDevice:
    class_name = "OriginalSimpler"
    can_have_drum_pads = False
    can_have_chains = False

    def __init__(self, name="Kick"):
        self.name = name


class FakeChain:
    name = "Chain"
    in_note = 36
    out_note = 36
    choke_group = 0

    def __init__(self, devices):
        self.devices = devices


class FakePad:
    name = "Pad"
    mute = False
    solo = False

    def __init__(self, note, chains):
        self.note = note
        self.chains = chains

    def delete_all_chains(self):
        self.chains = []


class FakeDrumRack:
    name = "Drum Rack"
    class_name = "DrumGroupDevice"
    can_have_drum_pads = True
    can_have_chains = True

    def __init__(self, pads):
        self.drum_pads = pads
        self.chains = []
        self.view = types.SimpleNamespace(
            selected_drum_pad=None,
            is_showing_chain_devices=False,
            selected_chain=None,
        )

    def insert_chain(self, _index):
        chain = FakeChain([])
        self.chains.append(chain)
        if self.drum_pads:
            self.drum_pads[0].chains.append(chain)
        return chain


class FakeTrack:
    name = "Drums"
    has_audio_input = False
    has_midi_input = True
    mute = False
    solo = False
    volume = 0.8
    panning = 0.0
    arm = False
    clip_slots = ()

    def __init__(self, devices):
        self.devices = devices
        self.view = types.SimpleNamespace(selected_device=None, device_insert_mode=None)
        self.mixer_device = types.SimpleNamespace(
            volume=types.SimpleNamespace(value=self.volume),
            panning=types.SimpleNamespace(value=self.panning),
        )

    def delete_device(self, device):
        self.devices.remove(device)


class FakeSong:
    return_tracks = ()

    def __init__(self, tracks):
        self.tracks = tracks
        self.view = types.SimpleNamespace(selected_track=None)


class FakeItem:
    def __init__(self, name):
        self.name = name


class FakeBrowser:
    def __init__(self, script, side_effect):
        self.script = script
        self.side_effect = side_effect

    def load_item(self, item):
        track = self.script._song.tracks[0]
        if self.side_effect == "append_top_level":
            track.devices.append(FakeDevice(item.name))
        elif self.side_effect == "replace_rack":
            track.devices[0] = FakeDevice(item.name)
        elif self.side_effect == "pad_device":
            rack = track.devices[0]
            rack.view.selected_chain.devices.append(FakeDevice(item.name))


class FakeApplication:
    def __init__(self, script, side_effect):
        self.browser = FakeBrowser(script, side_effect)
        self.view = types.SimpleNamespace(show_view=lambda _name: None)


class FakeDrumRackScript(DrumRackMixin):
    def __init__(self, rack, side_effect="pad_device"):
        self._song = FakeSong([FakeTrack([rack])])
        self._application = FakeApplication(self, side_effect)

    def application(self):
        return self._application

    def _validate_browser_uris(self, uris):
        return {uri: FakeItem(uri.rsplit("#", 1)[-1]) for uri in uris}

    def _get_device_type(self, device):
        if getattr(device, "class_name", "") == "DrumGroupDevice":
            return "drum_rack"
        return "device"


class FakeTrackScript(TrackMixin, DrumRackMixin):
    def __init__(self, track):
        self._song = FakeSong([track])

    def _get_device_type(self, device):
        if getattr(device, "class_name", "") == "DrumGroupDevice":
            return "drum_rack"
        return "device"

    def log_message(self, _message):
        pass


def test_drum_rack_inspect_reports_error_for_rack_without_populated_pads():
    rack = FakeDrumRack([FakePad(36, []), FakePad(38, [])])

    result = FakeDrumRackScript(rack)._inspect_drum_rack(0, 0, include_empty=True)

    assert result["status"] == "error"
    assert result["error"] == "Drum Rack has no populated pads/devices."
    assert result["rack"]["pad_count"] == 2
    assert result["rack"]["populated_pad_count"] == 0
    assert result["rack"]["device_count"] == 0


def test_drum_rack_inspect_reports_populated_pad_count():
    rack = FakeDrumRack([
        FakePad(36, [FakeChain([FakeDevice()])]),
        FakePad(38, []),
    ])

    result = FakeDrumRackScript(rack)._inspect_drum_rack(0, 0, include_empty=True)

    assert result["status"] == "ok"
    assert result["rack"]["pad_count"] == 2
    assert result["rack"]["populated_pad_count"] == 1
    assert result["rack"]["device_count"] == 1


def test_track_info_includes_drum_rack_populated_pad_count():
    rack = FakeDrumRack([
        FakePad(36, [FakeChain([FakeDevice()])]),
        FakePad(38, []),
    ])

    result = FakeTrackScript(FakeTrack([rack]))._get_track_info(0)

    assert result["devices"][0]["type"] == "drum_rack"
    assert result["devices"][0]["pad_count"] == 2
    assert result["devices"][0]["populated_pad_count"] == 1


def test_drum_rack_update_reports_top_level_side_effect_without_deleting_rack():
    rack = FakeDrumRack([FakePad(36, [])])
    script = FakeDrumRackScript(rack, side_effect="append_top_level")

    result = script._update_drum_rack_pads(0, 0, [
        {"type": "set", "note": 36, "uri": "query:Synths#DS%20Kick"}
    ])

    operation = result["operations"][0]
    assert result["status"] == "error"
    assert operation["status"] == "error"
    assert operation["top_level_side_effect"] is True
    assert operation["cleanup_attempted"] is True
    assert operation["cleanup_deleted"] == ["DS%20Kick"]
    assert [device.name for device in script._song.tracks[0].devices] == ["Drum Rack"]


def test_drum_rack_update_reports_replaced_rack_side_effect_without_raising():
    rack = FakeDrumRack([FakePad(36, [])])
    script = FakeDrumRackScript(rack, side_effect="replace_rack")

    result = script._update_drum_rack_pads(0, 0, [
        {"type": "set", "note": 36, "uri": "query:Synths#DS%20Kick"}
    ])

    operation = result["operations"][0]
    assert result["status"] == "error"
    assert result["inspect_error"] == "Device at index 0 is not a Drum Rack"
    assert operation["top_level_side_effect"] is True
    assert operation["cleanup_attempted"] is False
    assert [device.name for device in script._song.tracks[0].devices] == ["DS%20Kick"]
