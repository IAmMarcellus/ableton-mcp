"""Parse display units and validate musical values before scaling them."""

import logging
import math
from collections.abc import Sequence

from ableton_mcp.domain.parameters.models import MusicalValue, ParameterSchema, ParameterUnit

logger = logging.getLogger(__name__)


class ParameterValidationError(Exception):
    """The supplied value is invalid for this parameter."""


def _choice(choices: Sequence[MusicalValue], value: MusicalValue) -> MusicalValue:
    if isinstance(value, str):
        for choice in choices:
            if isinstance(choice, str) and choice.lower() == value.lower():
                return choice
        raise ParameterValidationError(
            f"Value '{value}' not in allowed values: {list(choices)}. "
            f"Did you mean one of these? {', '.join(str(v) for v in choices)}"
        )
    if not math.isfinite(value):
        raise ParameterValidationError(
            f"Invalid value {value} for parameter with allowed values: {list(choices)}"
        )
    if isinstance(value, bool) or not float(value).is_integer():
        raise ParameterValidationError("Choice index must be an integer")
    index = int(value)
    if not 0 <= index < len(choices):
        raise ParameterValidationError(
            f"Index {index} out of range for allowed values (0-{len(choices) - 1}). "
            f"Available values: {list(choices)}"
        )
    return choices[index]


def _parse_value(unit: ParameterUnit, value: str) -> float:
    suffix = value.lower()
    error = f"Cannot convert '{value}' to numeric value. Expected a number with unit {unit.value}"
    try:
        if unit == ParameterUnit.PERCENT and suffix.endswith("%"):
            error = f"Cannot parse percentage value: '{value}'"
            return float(suffix.rstrip("%"))
        if unit == ParameterUnit.DB and "db" in suffix:
            error = f"Cannot parse dB value: '{value}'"
            return float(suffix.replace("db", ""))
        if unit == ParameterUnit.HZ and "hz" in suffix:
            error = f"Cannot parse frequency value: '{value}'"
            if "khz" in suffix:
                return float(suffix.replace("khz", "")) * 1000
            return float(suffix.replace("hz", ""))
        if unit in (ParameterUnit.MS, ParameterUnit.SECONDS):
            error = f"Cannot parse time value: '{value}'"
            if "ms" in suffix:
                milliseconds = float(suffix.replace("ms", ""))
                return milliseconds / 1000 if unit == ParameterUnit.SECONDS else milliseconds
            if suffix.endswith("s"):
                return float(suffix[:-1]) * (1000 if unit == ParameterUnit.MS else 1)
        return float(value)
    except ValueError as exc:
        raise ParameterValidationError(f"Error parsing value '{value}': {error}") from exc


def _in_range(schema: ParameterSchema, value: float) -> float:
    if not math.isfinite(value):
        raise ParameterValidationError(f"Invalid numeric value: {value}. Must be a finite number.")
    if not schema.range_min <= value <= schema.range_max:
        unit = f" {schema.unit.value}" if schema.unit.value else ""
        closest = max(schema.range_min, min(value, schema.range_max))
        raise ParameterValidationError(
            f"Value {value}{unit} out of range [{schema.range_min}, {schema.range_max}]{unit}. "
            f"Closest valid value would be {closest}{unit}."
        )
    step = schema.step_size
    if step:
        remainder = (value - schema.range_min) % step
        if abs(remainder) > 1e-6 and abs(remainder - step) > 1e-6:
            nearest = schema.range_min + round((value - schema.range_min) / step) * step
            logger.warning("Rounding %s to %s for step size %s", value, nearest, step)
            return nearest
    return value


def validate_musical_value(schema: ParameterSchema | None, value: object) -> MusicalValue:
    """Accept labels or numeric indices for discrete parameters and units for numeric ones."""
    if schema is None:
        raise ParameterValidationError("Cannot validate value: schema is None")
    if value is None:
        raise ParameterValidationError("Value cannot be None")
    if isinstance(value, str) and not value.strip():
        raise ParameterValidationError("Value cannot be an empty string")
    if not isinstance(value, (int, float, str)):
        raise ParameterValidationError(
            f"Value must be numeric, got {type(value)}. "
            f"For this parameter, provide a number between {schema.range_min} and {schema.range_max}"
        )
    if schema.allowed_values:
        return _choice(schema.allowed_values, value)
    numeric = _parse_value(schema.unit, value) if isinstance(value, str) else value
    return _in_range(schema, numeric)


def validate_normalized(value: float | str | None) -> float:
    if value is None:
        raise ParameterValidationError("Normalized value cannot be None")
    try:
        normalized = float(value)
    except (ValueError, TypeError) as exc:
        raise ParameterValidationError(
            f"Normalized value must be a number, got {type(value).__name__}: {value}"
        ) from exc
    if not math.isfinite(normalized):
        raise ParameterValidationError(
            f"Normalized value cannot be NaN or infinity, got {normalized}"
        )
    if not 0.0 <= normalized <= 1.0:
        clamped = max(0.0, min(normalized, 1.0))
        logger.warning("Clamping out-of-range normalized value %s to %s", normalized, clamped)
        return clamped
    return normalized
