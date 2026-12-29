"""Convert meter to the quarter-note beats used by Live."""

import math
from typing import Any


def beats_per_bar(session: dict[str, Any]) -> float:
    try:
        numerator = float(session.get("signature_numerator", 4))
        denominator = float(session.get("signature_denominator", 4) or 4)
    except (TypeError, ValueError, OverflowError):
        return 4.0
    beats = numerator * (4.0 / denominator) if denominator > 0 else 4.0
    return beats if math.isfinite(beats) and beats > 0 else 4.0
