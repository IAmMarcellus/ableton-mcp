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

from AbletonMCP_Remote_Script.track import TrackMixin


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
    def __init__(self, slots):
        self.name = "Track"
        self.clip_slots = slots


class FakeSong:
    def __init__(self, slots):
        self.tracks = [FakeTrack(slots)]
        self.return_tracks = []
        self.scenes = [object() for _ in slots]
        self.view = types.SimpleNamespace(detail_clip=None)

    def create_scene(self, index):
        self.scenes.insert(index, object())
        for track in self.tracks:
            track.clip_slots.insert(index, FakeClipSlot())


class FakeScript(TrackMixin):
    def __init__(self, slot_or_slots):
        slots = slot_or_slots if isinstance(slot_or_slots, list) else [slot_or_slots]
        self._song = FakeSong(slots)
        self.logs = []

    def log_message(self, message):
        self.logs.append(message)


def test_get_clip_program_change_returns_public_values():
    clip = FakeClip()
    clip.bank_select_coarse = 1
    clip.bank_select_fine = 2
    clip.program_change = 9

    result = FakeScript(FakeClipSlot(clip))._get_clip_program_change(0, 0)

    assert result["status"] == "ok"
    assert result["supports_program_change"] is True
    assert result["bank"] == 2
    assert result["sub_bank"] == 3
    assert result["program"] == 10
    assert FakeScript(FakeClipSlot(clip))._song.view.detail_clip is None


def test_set_clip_program_change_writes_live_values_and_supports_null():
    clip = FakeClip()
    script = FakeScript(FakeClipSlot(clip))

    result = script._set_clip_program_change(
        0,
        0,
        {"bank": 1, "sub_bank": None, "program": 128},
    )

    assert result["status"] == "ok"
    assert result["bank"] == 1
    assert result["sub_bank"] is None
    assert result["program"] == 128
    assert clip.bank_select_coarse == 0
    assert clip.bank_select_fine == -1
    assert clip.program_change == 127
    assert script._song.view.detail_clip is clip


def test_send_clip_program_change_creates_sets_and_fires_clip():
    slot = FakeClipSlot()

    result = FakeScript(slot)._send_clip_program_change(
        0,
        0,
        {"bank": 1, "program": 8, "length": 2.0},
    )

    assert result["status"] == "ok"
    assert result["created_clip"] is True
    assert result["fired"] is True
    assert slot.created_length == 2.0
    assert slot.fired is True
    assert slot.clip.bank_select_coarse == 0
    assert slot.clip.program_change == 7


def test_clip_program_change_marks_audio_clip_unsupported():
    clip = FakeClip(is_midi_clip=False)

    result = FakeScript(FakeClipSlot(clip))._set_clip_program_change(
        0,
        0,
        {"program": 1},
    )

    assert result["status"] == "unsupported"
    assert result["supports_program_change"] is False
    assert "MIDI clips" in result["message"]


def test_native_program_change_uses_first_empty_slot_and_names_reserved_clip():
    user_slot = FakeClipSlot(FakeClip(name="User Clip"))
    empty_slot = FakeClipSlot()
    script = FakeScript([user_slot, empty_slot])

    result = script._send_native_program_change(
        {
            "track_index": 0,
            "bank": 1,
            "program": 8,
            "length": 2.0,
            "reserved_name_prefix": "[Buddy PC]",
            "name": "Serum 2 - ARP Aardvark",
        }
    )

    assert result["status"] == "ok"
    assert result["clip_index"] == 1
    assert result["created_clip"] is True
    assert result["reused_reserved_clip"] is False
    assert result["fired"] is True
    assert empty_slot.fired is True
    assert empty_slot.clip.name == "[Buddy PC] Serum 2 - ARP Aardvark"
    assert empty_slot.clip.bank_select_coarse == 0
    assert empty_slot.clip.program_change == 7


def test_native_program_change_reuses_existing_reserved_clip():
    reserved_clip = FakeClip(name="[Buddy PC] Serum 2 - Old")
    reserved_slot = FakeClipSlot(reserved_clip)
    empty_slot = FakeClipSlot()
    script = FakeScript([reserved_slot, empty_slot])

    result = script._send_native_program_change(
        {
            "track_index": 0,
            "program": 12,
            "reserved_name_prefix": "[Buddy PC]",
            "name": "Serum 2 - New",
        }
    )

    assert result["clip_index"] == 0
    assert result["created_clip"] is False
    assert result["reused_reserved_clip"] is True
    assert reserved_slot.fired is True
    assert reserved_clip.name == "[Buddy PC] Serum 2 - New"
    assert reserved_clip.program_change == 11


def test_native_program_change_refuses_to_overwrite_non_reserved_requested_slot():
    user_slot = FakeClipSlot(FakeClip(name="User Clip"))
    script = FakeScript(user_slot)

    with pytest.raises(Exception, match="non-reserved clip"):
        script._send_native_program_change(
            {
                "track_index": 0,
                "clip_index": 0,
                "program": 1,
                "reserved_name_prefix": "[Buddy PC]",
            }
        )


def test_native_program_change_creates_scene_when_no_empty_slot_exists():
    user_slot = FakeClipSlot(FakeClip(name="User Clip"))
    script = FakeScript(user_slot)

    result = script._send_native_program_change(
        {
            "track_index": 0,
            "program": 4,
            "reserved_name_prefix": "[Buddy PC]",
        }
    )

    track = script._song.tracks[0]
    assert result["status"] == "ok"
    assert result["clip_index"] == 1
    assert result["created_scene"] is True
    assert result["created_clip"] is True
    assert len(track.clip_slots) == 2
    assert track.clip_slots[1].fired is True


def test_native_program_change_status_reports_reserved_and_empty_slots():
    slots = [
        FakeClipSlot(FakeClip(name="User Clip")),
        FakeClipSlot(FakeClip(name="[Buddy PC] Serum")),
        FakeClipSlot(),
    ]
    result = FakeScript(slots)._native_program_change_status(
        {"track_index": 0, "reserved_name_prefix": "[Buddy PC]"}
    )

    assert result["status"] == "ok"
    assert result["first_reserved_clip_index"] == 1
    assert result["first_empty_clip_index"] == 2
    assert result["can_create_scene"] is True
