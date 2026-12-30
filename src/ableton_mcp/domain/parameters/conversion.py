"""Translate between musical units and normalized Live parameter values."""

import math
from collections.abc import Callable

from ableton_mcp.domain.parameters.models import (
    MusicalValue,
    ParameterSchema,
    ParameterUnit,
    ScalingType,
)
from ableton_mcp.domain.parameters.schemas import get_parameter_schema, list_device_parameters
from ableton_mcp.domain.parameters.validation import (
    ParameterValidationError,
    validate_musical_value,
    validate_normalized,
)

__all__ = [
    "ParameterConversionError",
    "ParameterValidationError",
    "format_musical_value",
    "get_parameter_info",
    "musical_to_normalized",
    "normalized_to_musical",
    "suggest_musical_value",
    "validate_musical_value",
]


class ParameterConversionError(Exception):
    """The schema is unknown or its scaling function could not be applied."""


def _check_names(device_name: str, parameter_name: str) -> None:
    if not device_name or not isinstance(device_name, str):
        raise ParameterValidationError(f"Invalid device name: {device_name}")
    if not parameter_name or not isinstance(parameter_name, str):
        raise ParameterValidationError(f"Invalid parameter name: {parameter_name}")


def _lookup(device_name: str, parameter_name: str) -> ParameterSchema:
    schema = get_parameter_schema(device_name, parameter_name)
    if schema is not None:
        return schema
    names = list_device_parameters(device_name)
    suggestion = ""
    if names:
        suggestion = f" Available parameters: {', '.join(names[:5])}"
        if len(names) > 5:
            suggestion += f" and {len(names) - 5} more..."
    raise ParameterConversionError(
        f"No schema found for {device_name} parameter '{parameter_name}'.{suggestion}"
    )


def musical_to_normalized(
    device_name: str, parameter_name: str, musical_value: MusicalValue
) -> float:
    """Validate a musical value and scale it to [0, 1]."""
    _check_names(device_name, parameter_name)
    try:
        schema = _lookup(device_name, parameter_name)
        value = validate_musical_value(schema, musical_value)
        if schema.scaling == ScalingType.CUSTOM:
            return _custom_to_normalized(value, schema)
        convert = _TO_NORMALIZED[schema.scaling]
        return convert(float(value), schema.range_min, schema.range_max)
    except (ParameterConversionError, ValueError, ArithmeticError) as exc:
        raise ParameterConversionError(
            f"Failed to convert musical value {musical_value} for {device_name} parameter '{parameter_name}': {exc}"
        ) from exc


def normalized_to_musical(
    device_name: str, parameter_name: str, normalized_value: float
) -> MusicalValue:
    """Scale a normalized value to its device-specific musical unit or label."""
    _check_names(device_name, parameter_name)
    try:
        normalized_value = validate_normalized(normalized_value)
        schema = _lookup(device_name, parameter_name)
        if schema.scaling == ScalingType.CUSTOM:
            return _normalized_to_custom(normalized_value, schema)
        convert = _FROM_NORMALIZED[schema.scaling]
        value = convert(normalized_value, schema.range_min, schema.range_max)
        # exp(log(endpoint)) can cross the schema boundary by a few ULPs.
        return max(float(schema.range_min), min(value, float(schema.range_max)))
    except (ParameterConversionError, ValueError, ArithmeticError) as exc:
        raise ParameterConversionError(
            f"Failed to convert normalized value {normalized_value} for {device_name} parameter '{parameter_name}': {exc}"
        ) from exc


def _custom_to_normalized(value: MusicalValue, schema: ParameterSchema) -> float:
    choices = schema.allowed_values
    if choices:
        index = choices.index(value) if isinstance(value, str) else int(value)
        if not 0 <= index < len(choices):
            raise ParameterConversionError(f"Index {index} out of range")
        return index / (len(choices) - 1) if len(choices) > 1 else 0.0
    if schema.custom_converter:
        return float(schema.custom_converter(value, "to_normalized"))
    return _linear_to_normalized(float(value), schema.range_min, schema.range_max)


def _normalized_to_custom(normalized: float, schema: ParameterSchema) -> MusicalValue:
    choices = schema.allowed_values
    if choices:
        return choices[round(normalized * (len(choices) - 1))]
    if schema.custom_converter:
        return schema.custom_converter(normalized, "from_normalized")
    return _normalized_to_linear(normalized, schema.range_min, schema.range_max)


def _linear_to_normalized(value: float, range_min: float, range_max: float) -> float:
    """Convert linear value to normalized 0-1 range."""
    return (value - range_min) / (range_max - range_min)


def _normalized_to_linear(normalized: float, range_min: float, range_max: float) -> float:
    """Convert normalized 0-1 value to linear range."""
    return range_min + normalized * (range_max - range_min)


# Logarithmic scaling functions
def _logarithmic_to_normalized(value: float, range_min: float, range_max: float) -> float:
    """Convert logarithmic value to normalized 0-1 range."""
    if value <= 0 or range_min <= 0 or range_max <= 0:
        raise ParameterConversionError("Logarithmic scaling requires positive values")

    log_value = math.log(value)
    log_min = math.log(range_min)
    log_max = math.log(range_max)

    return (log_value - log_min) / (log_max - log_min)


def _normalized_to_logarithmic(normalized: float, range_min: float, range_max: float) -> float:
    """Convert normalized 0-1 value to logarithmic range."""
    if range_min <= 0 or range_max <= 0:
        raise ParameterConversionError("Logarithmic scaling requires positive range")

    log_min = math.log(range_min)
    log_max = math.log(range_max)

    log_value = log_min + normalized * (log_max - log_min)
    return math.exp(log_value)


# Exponential scaling functions
def _exponential_to_normalized(value: float, range_min: float, range_max: float) -> float:
    """Convert exponential value to normalized 0-1 range."""
    # Use exponential curve: normalized = (exp(k*value) - exp(k*min)) / (exp(k*max) - exp(k*min))
    # where k is chosen to create appropriate curve steepness
    k = _EXPONENTIAL_CURVATURE

    try:
        exp_value = math.exp(k * value)
        exp_min = math.exp(k * range_min)
        exp_max = math.exp(k * range_max)

        return (exp_value - exp_min) / (exp_max - exp_min)
    except OverflowError:
        # Fallback to linear for extreme values
        return _linear_to_normalized(value, range_min, range_max)


def _normalized_to_exponential(normalized: float, range_min: float, range_max: float) -> float:
    """Convert normalized 0-1 value to exponential range."""
    k = _EXPONENTIAL_CURVATURE

    try:
        exp_min = math.exp(k * range_min)
        exp_max = math.exp(k * range_max)

        exp_value = exp_min + normalized * (exp_max - exp_min)
        return math.log(exp_value) / k
    except (OverflowError, ValueError):
        # Fallback to linear for extreme values
        return _normalized_to_linear(normalized, range_min, range_max)


_EXPONENTIAL_CURVATURE = 0.1
_TO_NORMALIZED: dict[ScalingType, Callable[[float, float, float], float]] = {
    ScalingType.LINEAR: _linear_to_normalized,
    ScalingType.LOGARITHMIC: _logarithmic_to_normalized,
    ScalingType.EXPONENTIAL: _exponential_to_normalized,
}
_FROM_NORMALIZED: dict[ScalingType, Callable[[float, float, float], float]] = {
    ScalingType.LINEAR: _normalized_to_linear,
    ScalingType.LOGARITHMIC: _normalized_to_logarithmic,
    ScalingType.EXPONENTIAL: _normalized_to_exponential,
}


def get_parameter_info(device_name: str, parameter_name: str) -> dict[str, object] | None:
    schema = get_parameter_schema(device_name, parameter_name)
    if not schema:
        return None
    return {"device_name": device_name, "parameter_name": parameter_name, **schema.metadata()}


_FORMATS = {
    ParameterUnit.HZ: "{:.1f} Hz",
    ParameterUnit.DB: "{:+.1f} dB",
    ParameterUnit.MS: "{:.1f} ms",
    ParameterUnit.SECONDS: "{:.2f} s",
    ParameterUnit.PERCENT: "{:.1f}%",
    ParameterUnit.RATIO: "{:.1f}:1",
    ParameterUnit.SEMITONES: "{:+.1f} semitones",
    ParameterUnit.BEATS: "{} beats",
}


def format_musical_value(value: MusicalValue, unit: ParameterUnit) -> str:
    if isinstance(value, str):
        return value
    if unit == ParameterUnit.HZ and value >= 1000:
        return f"{value / 1000:.2f} kHz"
    if unit == ParameterUnit.MS and value >= 1000:
        return f"{value / 1000:.2f} s"
    return _FORMATS.get(unit, "{:.3f}").format(value)


_FREQUENCIES = (
    ("1", "low", 100.0),
    ("2", "low-mid", 250.0),
    ("3", "mid", 1000.0),
    ("4", "high-mid", 3000.0),
    ("5", "high", 8000.0),
)
_COMPRESSOR_DEFAULTS = {
    "ratio": (4.0, 6.0),
    "threshold": (-12.0, -18.0),
    "attack": (10.0, 3.0),
    "release": (100.0, 50.0),
}


def suggest_musical_value(
    device_name: str, parameter_name: str, purpose: str = "default"
) -> MusicalValue | None:
    schema = get_parameter_schema(device_name, parameter_name)
    if not schema:
        return None
    name = parameter_name.lower()
    if "frequency" in name and schema.unit == ParameterUnit.HZ:
        for number, band, frequency in _FREQUENCIES:
            if number in name or band in name:
                return frequency
    if device_name.lower() == "compressor":
        for parameter, (vocal, default) in _COMPRESSOR_DEFAULTS.items():
            if parameter in name:
                return vocal if purpose == "vocal" else default
    if schema.scaling == ScalingType.LOGARITHMIC:
        return math.sqrt(schema.range_min * schema.range_max)
    return (schema.range_min + schema.range_max) / 2
