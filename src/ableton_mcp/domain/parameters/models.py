"""Shared metadata for device parameter definitions."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import TypeAlias

MusicalValue: TypeAlias = float | str


class ScalingType(Enum):
    LINEAR = "linear"
    LOGARITHMIC = "logarithmic"
    EXPONENTIAL = "exponential"
    CUSTOM = "custom"


_NO_UNIT: str | None = None


class ParameterUnit(Enum):
    HZ = "Hz"
    DB = "dB"
    MS = "ms"
    SECONDS = "s"
    PERCENT = "%"
    RATIO = ":1"
    SEMITONES = "semitones"
    BEATS = "beats"
    NONE = _NO_UNIT


@dataclass(frozen=True, slots=True)
class ParameterSchema:
    scaling: ScalingType
    range_min: float
    range_max: float
    unit: ParameterUnit = ParameterUnit.NONE
    musical_meaning: str = ""
    step_size: float | None = None
    allowed_values: Sequence[MusicalValue] | None = None
    custom_converter: Callable[[MusicalValue, str], MusicalValue] | None = None

    def metadata(self) -> dict[str, object]:
        return {
            "scaling": self.scaling.value,
            "range": [self.range_min, self.range_max],
            "unit": self.unit.value,
            "musical_meaning": self.musical_meaning,
            "step_size": self.step_size,
            "allowed_values": list(self.allowed_values)
            if self.allowed_values is not None
            else None,
        }


SYNC_DIVISIONS = (
    "1/32",
    "1/16T",
    "1/32D",
    "1/16",
    "1/8T",
    "1/16D",
    "1/8",
    "1/4T",
    "1/8D",
    "1/4",
    "1/2T",
    "1/4D",
    "1/2",
    "1/1T",
    "1/2D",
    "1/1",
)
