"""Session and Arrangement use the same MIDI ranges and different mute defaults."""

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Note:
    pitch: int
    velocity: int
    start_bars: float
    length_bars: float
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
        for key in ("pitch", "velocity"):
            if (
                not isinstance(value[key], int)
                or isinstance(value[key], bool)
                or not 0 <= value[key] <= 127
            ):
                raise ValueError(f"Note {position} {key} must be between 0 and 127")
        start, length = float(value["start"]), float(value["length"])
        if not math.isfinite(start):
            raise ValueError(f"Note {position} start must be finite")
        if not math.isfinite(length) or length <= 0:
            raise ValueError(f"Note {position} length must be positive")
        return cls(value["pitch"], value["velocity"], start, length, value.get("mute"))

    def to_wire(self, meter: float, *, arrangement: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "pitch": self.pitch,
            "time": self.start_bars * meter,
            "duration": self.length_bars * meter,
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
