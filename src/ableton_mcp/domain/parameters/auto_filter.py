"""Auto Filter parameter definitions."""

from ableton_mcp.domain.parameters.models import (
    SYNC_DIVISIONS,
    ParameterSchema,
    ParameterUnit,
    ScalingType,
)

AUTO_FILTER_SCHEMAS = {
    "Frequency": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="Filter cutoff frequency",
    ),
    "Resonance": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Filter resonance/emphasis",
    ),
    "Filter Type": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=5,
        unit=ParameterUnit.NONE,
        musical_meaning="Type of filter",
        allowed_values=("Low Pass", "High Pass", "Band Pass", "Notch", "Morph", "Formant"),
    ),
    "Drive": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Input drive/saturation",
    ),
    "Env Amount": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-100.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Envelope modulation amount",
    ),
    "LFO Amount": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-100.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="LFO modulation amount",
    ),
    "LFO Rate": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=0.01,
        range_max=20.0,
        unit=ParameterUnit.HZ,
        musical_meaning="LFO modulation rate",
    ),
    "LFO Rate (Sync)": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=15,
        unit=ParameterUnit.BEATS,
        musical_meaning="LFO rate synced to tempo",
        allowed_values=SYNC_DIVISIONS,
    ),
    "Dry/Wet": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Mix between dry and filtered signal",
    ),
}
