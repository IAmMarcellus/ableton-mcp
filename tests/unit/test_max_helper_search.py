"""Search fake Max trees without loading devices, opening sockets or touching Live."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from AbletonMCP_Remote_Script import browser
from AbletonMCP_Remote_Script.audio_capture import AudioCaptureMixin
from AbletonMCP_Remote_Script.browser import BrowserMixin
from AbletonMCP_Remote_Script.midi_program_change import (
    PROGRAM_CHANGE_HELPER_BROWSER_URI,
    MidiProgramChangeMixin,
)
from tests.helpers.live import (
    FakeClip,
    FakeClipSlot,
    FakeDevice,
    FakeSong,
    FakeTrack,
    complete,
    immediate,
)

AUDIO = "AbletonMCP_AudioCapture"
MIDI = "AbletonMCP_ProgramChange"


class Surface(BrowserMixin, AudioCaptureMixin, MidiProgramChangeMixin):
    def __init__(self, tree):
        self.browser = tree
        self.source = FakeTrack(name="Source", devices=[FakeDevice(AUDIO)])
        self.source.delete_device = Mock(side_effect=self.source.devices.remove)
        self.target = FakeTrack(name="Target", devices=[FakeDevice("Instrument")])
        self._song = FakeSong([self.source, self.target])
        self._song.master_track = FakeTrack(name="Master")
        self._song.view.selected_track = self.source
        self.log_message = Mock()
        self._send_audio_capture_helper_command = Mock(
            side_effect=lambda *a, **kw: immediate({"status": "ok"})
        )

    def application(self):
        return SimpleNamespace(browser=self.browser)

    def load(self, helper):
        if helper == MIDI:
            return complete(self._load_program_change_helper(self.target, self.target.devices[0]))
        return complete(self._ensure_audio_capture_helper(self.target))


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    monkeypatch.setattr(browser.time, "sleep", Mock())


@pytest.mark.parametrize("helper", [AUDIO, MIDI])
@pytest.mark.parametrize("ceiling", ["time", "nodes"])
def test_helper_search_stops_before_mutating_or_loading(monkeypatch, helper, ceiling):
    if ceiling == "nodes":
        monkeypatch.setattr(browser, "BROWSER_SEARCH_MAX_NODES", 2)
    else:
        ticks = iter([0.0, 0.1, 0.2, 9.0])
        monkeypatch.setattr(browser, "time", SimpleNamespace(monotonic=lambda: next(ticks, 9.0)))
    tree = SimpleNamespace(
        children=[SimpleNamespace(name="Other") for _ in range(10)]
        + [SimpleNamespace(name=helper, is_loadable=True)],
        load_item=Mock(),
    )
    surface = Surface(tree)
    with pytest.raises(ValueError, match="budget"):
        surface.load(helper)
    surface.source.delete_device.assert_not_called()
    tree.load_item.assert_not_called()
    assert surface._song.view.selected_track is surface.source


@pytest.mark.parametrize("load_if_missing", [False, True])
def test_missing_replacement_preserves_existing_audio_helper(load_if_missing):
    tree = SimpleNamespace(load_item=Mock())
    surface = Surface(tree)
    with pytest.raises(RuntimeError, match="not loaded"):
        complete(
            surface._ensure_audio_capture_helper(surface.target, load_if_missing=load_if_missing)
        )
    surface.source.delete_device.assert_not_called()
    tree.load_item.assert_not_called()


@pytest.mark.parametrize(("helper", "category"), [(AUDIO, "audio_effects"), (MIDI, "midi_effects")])
def test_helper_names_and_category_order_are_preserved(helper, category):
    first = SimpleNamespace(name=helper + ".amxd", is_loadable=True)
    later = SimpleNamespace(name=helper, is_loadable=True)
    tree = SimpleNamespace(
        children=[SimpleNamespace(name=helper, is_loadable=False)],
        packs=later,
        **{category: SimpleNamespace(children=[first])},
    )
    surface = Surface(tree)
    tree.load_item = Mock(
        side_effect=lambda item: surface.target.devices.insert(0, FakeDevice(item.name))
    )
    surface.load(helper)
    tree.load_item.assert_called_once_with(first)
    assert surface._song.view.selected_track is surface.target
    assert surface.source.delete_device.call_count == int(helper == AUDIO)


def test_midi_uri_fallback_spends_the_remaining_search_budget(monkeypatch):
    monkeypatch.setattr(browser, "BROWSER_SEARCH_MAX_NODES", 3)
    first = SimpleNamespace(name=MIDI, is_loadable=True)
    second = SimpleNamespace(name="Other", is_loadable=True, uri=PROGRAM_CHANGE_HELPER_BROWSER_URI)
    tree = SimpleNamespace(children=[first, second], load_item=Mock())
    surface = Surface(tree)
    with pytest.raises(ValueError, match="budget"):
        surface.load(MIDI)
    tree.load_item.assert_called_once_with(first)


def test_playback_failure_stops_the_helper_without_retaining_capture_state(tmp_path):
    surface = Surface(SimpleNamespace())
    surface._song.master_track.devices = [FakeDevice(AUDIO)]
    surface._song.tempo = 120
    surface._song.current_song_time = 4
    surface._song.is_playing = False
    slot = FakeClipSlot(FakeClip())
    slot.fire = Mock(side_effect=RuntimeError("rejected"))
    surface.target.clip_slots.append(slot)
    params = {
        "scope": "session_clip",
        "track_index": 1,
        "clip_index": 0,
        "file_path": str(tmp_path / "capture.wav"),
        "capture_id": "fake",
    }
    surface.source.devices.clear()
    with pytest.raises(RuntimeError, match="rejected"):
        complete(surface._start_audio_capture(params))
    assert [
        call.args[0]["action"] for call in surface._send_audio_capture_helper_command.call_args_list
    ] == ["start", "stop"]
    assert surface._get_audio_capture_states() == {}


def test_expired_lookup_cannot_relocate_a_helper_even_if_last_item_matched(monkeypatch):
    clock = SimpleNamespace(now=0.0)
    monkeypatch.setattr(browser, "time", SimpleNamespace(monotonic=lambda: clock.now))

    class SlowMatch:
        name = AUDIO

        @property
        def is_loadable(self):
            clock.now = 11.0
            return True

    surface = Surface(SimpleNamespace(children=[SlowMatch()], load_item=Mock()))
    with pytest.raises(browser.BrowserSearchExhausted, match="budget"):
        surface.load(AUDIO)
    surface.source.delete_device.assert_not_called()
    surface.browser.load_item.assert_not_called()


def test_midi_uri_fallback_can_still_find_the_installed_device():
    first = SimpleNamespace(name=MIDI, is_loadable=True)
    second = SimpleNamespace(name="Other", is_loadable=True, uri=PROGRAM_CHANGE_HELPER_BROWSER_URI)
    tree = SimpleNamespace(children=[first, second])
    surface = Surface(tree)

    def load(item):
        if item is second:
            surface.target.devices.insert(0, FakeDevice(MIDI))

    tree.load_item = Mock(side_effect=load)
    assert surface.load(MIDI) is None
    assert [call.args[0] for call in tree.load_item.call_args_list] == [first, second]


def test_session_capture_retains_duration_and_playback_state(tmp_path):
    surface = Surface(SimpleNamespace())
    surface.source.devices.clear()
    surface._song.master_track.devices = [FakeDevice(AUDIO)]
    surface._song.tempo = 120
    surface._song.current_song_time = 8
    surface._song.is_playing = False
    slot = FakeClipSlot(FakeClip())
    surface.target.clip_slots.append(slot)
    result = complete(
        surface._start_audio_capture(
            {
                "scope": "session_clip",
                "track_index": 1,
                "clip_index": 0,
                "file_path": str(tmp_path / "capture.wav"),
                "capture_id": "session",
            }
        )
    )
    assert slot.fired
    assert result["duration_beats"] == 4 and result["duration_seconds"] == 2
    assert surface._send_audio_capture_helper_command.call_args.args[0]["duration_ms"] == 2000
    assert surface._get_audio_capture_states()["session"]["previous_state"] == {
        "scope": "session_clip",
        "record_scope": "master",
        "was_playing": False,
        "song_time": 8,
        "track_index": 1,
        "clip_index": 0,
        "clip_was_playing": False,
    }
