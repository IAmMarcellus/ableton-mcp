"""The preview has no dependency on the connection pool or the host."""

import copy
import json

import pytest

from ableton_mcp.offline import execute

NOTE = {
    "pitch": 60,
    "velocity": 97,
    "start": 0.139,
    "length": 0.25,
    "note_id": 4,
    "probability": 0.63,
    "mute": False,
    "velocity_deviation": -8,
    "release_velocity": 55,
    "extra": {"a": 1},
}


def preview(ops, notes=None, length=1.0):
    return execute(
        "midi_transform",
        "preview",
        {
            "notes": [NOTE] if notes is None else notes,
            "ops": ops,
            "clip_length": length,
        },
    )


def test_copy_noop_preserves_metadata():
    result = preview({})
    assert result["preview_only"] is True
    assert result["notes"] == [NOTE]
    assert result["notes"][0]["extra"] is not NOTE["extra"]


def test_midi_uses_bar_grid_and_wraps_timing_with_stable_ids():
    source = [NOTE, dict(NOTE, note_id=7, role="drums")]
    snapshot = copy.deepcopy(source)
    ops = {
        "quantize": {"grid": 0.125},
        "transpose": 3,
        "scale": {"root": "C", "name": "major"},
        "swing": 0.5,
        "offset": -0.25,
        "role_offsets": {"drums": 0.0625},
        "velocity": {"multiply": 2, "min": 12, "max": 123},
        "articulation": {"mode": "gate", "amount": 0.5},
    }
    pitched, drum = preview(ops, source)["notes"]
    assert source == snapshot
    assert pitched["start"] == pytest.approx(0.90625)
    assert drum["start"] == pytest.approx(0.96875)
    assert pitched["pitch"] in (62, 64)
    assert drum["pitch"] == NOTE["pitch"]
    assert pitched["velocity"] == 123
    assert pitched["length"] == 0.125
    for key in ("note_id", "probability", "mute", "velocity_deviation", "release_velocity"):
        assert pitched[key] == source[0][key]


def test_preview_seed_is_repeatable():
    humanize = {"timing": 0.02, "velocity": 6, "length": 0.05, "seed": 12}
    first = preview({"humanize": humanize})
    assert first == preview({"humanize": humanize})
    assert first != preview({"humanize": dict(humanize, seed=15)})
    json.dumps(first, allow_nan=False)


@pytest.mark.parametrize(
    "ops",
    [
        {"transpose": True},
        {"scale": {"root": 0, "intervals": []}},
        {"offset": float("nan")},
        {"other": "bad"},
        {"swing": 2},
        {"velocity": {"max": 1, "min": 2}},
        {"quantize": {"grid": 0}},
        {"humanize": {"seed": True}},
        {"articulation": {"mode": "unknown"}},
    ],
)
def test_rejects_invalid_transform(ops):
    with pytest.raises(ValueError, match=r".+"):
        preview(ops)


def test_bounded_note_batch():
    assert preview({}, [])["notes"] == []
    assert len(preview({}, [NOTE] * 10000)["notes"]) == 10000
    with pytest.raises(ValueError, match="10000"):
        preview({}, [NOTE] * 10001)
    with pytest.raises(ValueError, match="pitch"):
        preview({}, [NOTE, dict(NOTE, pitch=-1)])
    with pytest.raises(ValueError, match="clip_length"):
        preview({}, length=0)


def test_legato_keeps_percussion_lanes_independent():
    notes = [
        dict(NOTE, start=start, role=role, pitch=pitch)
        for role, pitch, start in [
            ("drums", 36, 0),
            ("drums", 42, 0.125),
            ("drums", 36, 0.5),
            ("chords", 60, 0),
            ("chords", 67, 0),
            ("chords", 65, 0.75),
        ]
    ]
    edited = preview({"articulation": {"mode": "legato"}}, notes)["notes"]
    assert [note["length"] for note in edited] == [0.5, 1, 0.5, 0.75, 0.75, 0.25]
