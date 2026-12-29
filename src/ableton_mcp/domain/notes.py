"""Session and Arrangement use the same MIDI ranges and different mute defaults."""

from dataclasses import dataclass
from typing import Any

from ableton_mcp.domain.musical_time import Bars, bars_to_beats, parse_bars


def midi_value(value: object, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 127:
        raise ValueError(f"{field} must be between 0 and 127")
    return value


def pitch_range(start: object, span: object) -> tuple[int, int]:
    pitch = midi_value(start, "from_pitch")
    if isinstance(span, bool) or not isinstance(span, int) or not 1 <= span <= 128:
        raise ValueError("pitch_span must be between 1 and 128")
    return pitch, span


@dataclass(frozen=True, slots=True)
class Note:
    pitch: int
    velocity: int
    start_bars: Bars
    length_bars: Bars
    mute: bool | None

    @classmethod
    def parse(cls, value: dict[str, Any], position: int) -> "Note":
        if (
            not isinstance(value, dict)
            or not {"pitch", "start", "length", "velocity"} <= value.keys()
        ):
            raise ValueError(
                f"Note {position} is missing required fields (pitch, start, length, velocity)"
            )
        pitch = midi_value(value["pitch"], f"Note {position} pitch")
        velocity = midi_value(value["velocity"], f"Note {position} velocity")
        mute = value.get("mute")
        if mute is not None and not isinstance(mute, bool):
            raise ValueError(f"Note {position} mute must be a boolean")
        try:
            start = parse_bars(value["start"])
            length = parse_bars(value["length"], duration=True)
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"Note {position}: {exc}") from exc
        return cls(pitch, velocity, start, length, mute)

    def to_wire(self, meter: float, *, arrangement: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "pitch": self.pitch,
            "time": bars_to_beats(self.start_bars, meter),
            "duration": bars_to_beats(self.length_bars, meter, duration=True),
            "velocity": self.velocity,
        }
        if self.mute is not None or arrangement:
            payload["mute"] = self.mute if self.mute is not None else False
        return payload


def from_wire(note: dict[str, Any], meter: float) -> dict[str, Any]:
    return {
        "pitch": note.get("pitch"),
        "start": float(note.get("time", 0.0)) / meter,
        "length": float(note.get("duration", 0.0)) / meter,
        "velocity": note.get("velocity"),
        "mute": note.get("mute", False),
    }
