"""Small stand-ins for Live objects shared by the offline host tests."""

from collections.abc import Callable, Generator
from types import SimpleNamespace
from typing import TypeVar

_T = TypeVar("_T")


def run_scheduled(delay: int, task: Callable[[], None]) -> None:
    """Execute one immediate Live callback synchronously in the test."""
    assert delay == 0
    task()


class FakeDevice:
    def __init__(self, name="Serum", class_name="PluginDevice", presets=None, selected=0):
        self.name = name
        self.class_name = class_name
        self.can_have_drum_pads = False
        self.can_have_chains = False
        if presets is not None:
            self.presets = presets
            self.selected_preset_index = selected


class FakeClip:
    def __init__(self, name="Clip", is_midi_clip=True, include_fields=True):
        self.name = name
        self.length = 4.0
        self.is_midi_clip = is_midi_clip
        self.is_playing = False
        if include_fields:
            self.bank_select_coarse = -1
            self.bank_select_fine = -1
            self.program_change = -1


class FakeClipSlot:
    def __init__(self, clip=None):
        self.clip = clip
        self.has_clip = clip is not None
        self.fired = False
        self.created_length = None

    def create_clip(self, length):
        self.created_length = length
        self.clip = FakeClip()
        self.clip.length = length
        self.has_clip = True

    def fire(self):
        self.fired = True


class FakeTrack:
    def __init__(self, *, name="Track", devices=None, clip_slots=None):
        self.name = name
        self.devices = [] if devices is None else devices
        self.clip_slots = [] if clip_slots is None else clip_slots


class FakeSong:
    def __init__(self, tracks):
        self.tracks = tracks
        self.return_tracks = []
        slot_count = max((len(track.clip_slots) for track in tracks), default=0)
        self.scenes = [object() for _ in range(slot_count)]
        self.view = SimpleNamespace(detail_clip=None)

    def create_scene(self, index):
        self.scenes.insert(index, object())
        for track in self.tracks:
            track.clip_slots.insert(index, FakeClipSlot())


def complete(steps: Generator[None, None, _T]) -> _T:
    """Advance a fake host command through bounded display ticks."""
    try:
        for _ in range(1024):
            assert next(steps) is None
    except StopIteration as done:
        return done.value
    finally:
        steps.close()
    raise AssertionError("Host operation did not finish within 1024 ticks")


def immediate(value: _T) -> Generator[None, None, _T]:
    """Stand in for a host generator whose response is already ready."""
    yield from ()
    return value
