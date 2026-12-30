"""Reverb parameter definitions."""

from ableton_mcp.domain.parameters.models import ParameterSchema, ParameterUnit, ScalingType

REVERB_SCHEMAS = {
    "Room Size": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Size of the reverb space",
    ),
    "Decay Time": ParameterSchema(
        scaling=ScalingType.EXPONENTIAL,
        range_min=0.1,
        range_max=60.0,
        unit=ParameterUnit.SECONDS,
        musical_meaning="Time for reverb to decay by 60dB",
    ),
    "Pre Delay": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=250.0,
        unit=ParameterUnit.MS,
        musical_meaning="Delay before reverb begins",
    ),
    "Damping": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="High frequency absorption",
    ),
    "Diffusion": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Density of early reflections",
    ),
    "Dry/Wet": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Mix between dry and reverb signal",
    ),
    "Early Reflections": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Level of early reflections",
    ),
    "Chorus": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Chorus modulation amount",
    ),
    "Spin": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=10.0,
        unit=ParameterUnit.HZ,
        musical_meaning="Reverb tail modulation rate",
    ),
}
