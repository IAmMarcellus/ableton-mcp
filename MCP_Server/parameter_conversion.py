"""Compatibility exports for ableton_mcp.domain.parameters.conversion."""

from ableton_mcp.domain.parameters.conversion import (
    ParameterConversionError,
    ParameterValidationError,
    format_musical_value,
    get_parameter_info,
    musical_to_normalized,
    normalized_to_musical,
    suggest_musical_value,
    validate_musical_value,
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
