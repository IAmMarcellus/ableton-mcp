"""Delay parameter definitions."""

from ableton_mcp.domain.parameters.models import (
    SYNC_DIVISIONS,
    ParameterSchema,
    ParameterUnit,
    ScalingType,
)

DELAY_SCHEMAS = {
    "Time": ParameterSchema(
        scaling=ScalingType.EXPONENTIAL,
        range_min=1.0,
        range_max=2000.0,
        unit=ParameterUnit.MS,
        musical_meaning="Delay time in milliseconds",
    ),
    "Time (Sync)": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=15,
        unit=ParameterUnit.BEATS,
        musical_meaning="Delay time synced to tempo",
        allowed_values=SYNC_DIVISIONS,
    ),
    "Feedback": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Amount of delayed signal fed back",
    ),
    "Filter Freq": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="Filter frequency for feedback path",
    ),
    "Filter Type": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=2,
        unit=ParameterUnit.NONE,
        musical_meaning="Filter type for feedback path",
        allowed_values=("Low Pass", "High Pass", "Band Pass"),
    ),
    "Dry/Wet": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Mix between dry and delayed signal",
    ),
    "Ping Pong": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=1,
        unit=ParameterUnit.NONE,
        musical_meaning="Enable stereo ping-pong delay",
        allowed_values=("Off", "On"),
    ),
    "Repitch": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-12.0,
        range_max=12.0,
        unit=ParameterUnit.SEMITONES,
        musical_meaning="Pitch shift of delayed signal",
    ),
}
