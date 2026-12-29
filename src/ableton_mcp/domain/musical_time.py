"""Convert meter to the quarter-note beats used by Live."""

import math
from typing import Any, NewType

Bars = NewType("Bars", float)
Beats = NewType("Beats", float)


def beats_per_bar(session: dict[str, Any]) -> float:
    try:
        numerator = float(session.get("signature_numerator", 4))
        denominator = float(session.get("signature_denominator", 4) or 4)
    except (TypeError, ValueError, OverflowError):
        return 4.0
    beats = numerator * (4.0 / denominator) if denominator > 0 else 4.0
    return beats if math.isfinite(beats) and beats > 0 else 4.0


def parse_bars(value: object, *, duration: bool = False) -> Bars:
    """Accept numeric v1 inputs, including numeric strings, but never booleans."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("Time in bars must be a number")
    bars = float(value)
    if not math.isfinite(bars):
        raise ValueError("Time in bars must be finite")
    if duration and bars <= 0:
        raise ValueError("Length in bars must be positive")
    return Bars(bars)


def bars_to_beats(value: object, meter: float, *, duration: bool = False) -> Beats:
    """Check the converted value too. Finite inputs can overflow at larger meters."""
    beats = parse_bars(value, duration=duration) * meter
    if not math.isfinite(beats) or (duration and beats <= 0):
        raise ValueError("Time in beats is out of range")
    return Beats(beats)
