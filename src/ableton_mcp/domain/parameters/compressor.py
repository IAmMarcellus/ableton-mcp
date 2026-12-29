"""Compressor parameter definitions."""

from ableton_mcp.domain.parameters.models import ParameterSchema, ParameterUnit, ScalingType

COMPRESSOR_SCHEMAS = {
    "Ratio": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=1.0,
        range_max=20.0,
        unit=ParameterUnit.RATIO,
        musical_meaning="Compression ratio (input:output)",
    ),
    "Threshold": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-60.0,
        range_max=0.0,
        unit=ParameterUnit.DB,
        musical_meaning="Level above which compression begins",
    ),
    "Attack": ParameterSchema(
        scaling=ScalingType.EXPONENTIAL,
        range_min=0.01,
        range_max=100.0,
        unit=ParameterUnit.MS,
        musical_meaning="Time to reach full compression",
    ),
    "Release": ParameterSchema(
        scaling=ScalingType.EXPONENTIAL,
        range_min=1.0,
        range_max=1000.0,
        unit=ParameterUnit.MS,
        musical_meaning="Time to return to no compression",
    ),
    "Knee": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=10.0,
        unit=ParameterUnit.DB,
        musical_meaning="Softness of compression onset",
    ),
    "Makeup": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=30.0,
        unit=ParameterUnit.DB,
        musical_meaning="Output gain compensation",
    ),
    "Dry/Wet": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Mix between dry and compressed signal",
    ),
    "Peak/RMS": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=1,
        unit=ParameterUnit.NONE,
        musical_meaning="Detection mode",
        allowed_values=("Peak", "RMS"),
    ),
}
