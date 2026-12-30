import pytest
from hypothesis import given
from hypothesis import strategies as st

from ableton_mcp.domain.musical_time import beats_per_bar
from ableton_mcp.domain.notes import Note, from_wire


@pytest.mark.parametrize(
    ("numerator", "denominator", "expected"),
    [
        (4, 4, 4),
        (3, 4, 3),
        (6, 8, 3),
        (7, 8, 3.5),
        (0, 4, 4),
        (3, 0, 3),
        ("bad", 8, 4),
        (-1, 4, 4),
    ],
)
def test_meter(numerator, denominator, expected):
    assert (
        beats_per_bar({"signature_numerator": numerator, "signature_denominator": denominator})
        == expected
    )


@given(
    pitch=st.integers(0, 127),
    velocity=st.integers(0, 127),
    start=st.floats(0, 1000),
    length=st.floats(0.001, 100),
    meter=st.sampled_from([2, 3, 3.5, 4, 6]),
)
def test_note_round_trip(pitch, velocity, start, length, meter):
    source = {"pitch": pitch, "start": start, "length": length, "velocity": velocity}
    note = Note.parse(source, 0)
    session = note.to_wire(meter, arrangement=False)
    assert "mute" not in session
    assert note.to_wire(meter, arrangement=True) == {**session, "mute": False}
    assert from_wire(session, meter) == pytest.approx({**source, "mute": False})
