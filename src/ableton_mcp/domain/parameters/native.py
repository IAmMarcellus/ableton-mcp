"""Bridge normalized musical values and the choice indices used by Live devices."""

import math
from collections.abc import Mapping, Sequence

from ableton_mcp.domain.parameters.models import MusicalValue
from ableton_mcp.domain.parameters.validation import ParameterValidationError


def device_choices(parameters: Sequence[Mapping[str, object]]) -> dict[str, tuple[str, ...]]:
    """Use the same named, quantized parameters as Live's native setter."""
    choices: dict[str, tuple[str, ...]] = {}
    for parameter in parameters:
        name = parameter.get("name")
        if not isinstance(name, str) or not parameter.get("is_quantized"):
            continue
        items = parameter.get("value_items")
        if isinstance(items, list) and len(items) > 1:
            choices.setdefault(name, tuple(str(item) for item in items))
    return choices


def native_value(
    normalized: float,
    choices: Sequence[str],
    *,
    scale: Sequence[MusicalValue] | None = None,
) -> float:
    """Match labels first. Some hosts add a Stereo entry to the two EQ modes."""
    if not choices:
        return normalized
    if scale:
        label = str(scale[round(normalized * (len(scale) - 1))]).casefold()
        for index, item in enumerate(choices):
            if item.casefold() == label:
                return index
        if len(choices) != len(scale):
            raise ParameterValidationError("Device choices do not match the parameter scale")
    position = normalized * (len(choices) - 1)
    index = round(position)
    if not 0 <= index < len(choices) or not math.isclose(position, index):
        raise ParameterValidationError("Value does not correspond to a device choice")
    return index


def normalized_value(native: float, choices: Sequence[str] = ()) -> float:
    if len(choices) < 2:
        return native
    if not float(native).is_integer() or not 0 <= native < len(choices):
        raise ParameterValidationError("Invalid device choice index")
    return native / (len(choices) - 1)
