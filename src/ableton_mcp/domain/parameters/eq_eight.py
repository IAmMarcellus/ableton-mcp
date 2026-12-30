"""The eight EQ Eight bands share scales, but have distinct parameter names."""

from ableton_mcp.domain.parameters.models import ParameterSchema, ParameterUnit, ScalingType

_BAND_NAMES = ("Low", "Low-mid", "Mid", "High-mid", "High", "High", "High", "High")
_FILTERS = (
    "Low Cut 48",
    "Low Cut 12",
    "Low Shelf",
    "Bell",
    "Notch",
    "High Shelf",
    "High Cut 12",
    "High Cut 48",
)
FILTER_ALIASES = {
    "low_cut": "Low Cut 48",
    "high_cut": "High Cut 48",
    "low_shelf": "Low Shelf",
    "high_shelf": "High Shelf",
    "bell": "Bell",
    "notch": "Notch",
    "flat": "Bell",
}

# Group by parameter before band to preserve first-match lookup and schema order.
EQ_EIGHT_SCHEMAS = {
    **{
        f"{index} Frequency A": ParameterSchema(
            ScalingType.LOGARITHMIC,
            20.0,
            20000.0,
            ParameterUnit.HZ,
            f"{band} band center frequency",
        )
        for index, band in enumerate(_BAND_NAMES, 1)
    },
    **{
        f"{index} Gain A": ParameterSchema(
            ScalingType.LINEAR,
            -15.0,
            15.0,
            ParameterUnit.DB,
            f"{band} band gain boost/cut",
        )
        for index, band in enumerate(_BAND_NAMES, 1)
    },
    **{
        f"{index} Resonance A": ParameterSchema(
            ScalingType.LOGARITHMIC,
            0.1,
            40.0,
            musical_meaning=f"{band} band Q factor (bandwidth)",
        )
        for index, band in enumerate(_BAND_NAMES, 1)
    },
    **{
        f"{index} Filter Type A": ParameterSchema(
            ScalingType.CUSTOM,
            0,
            len(_FILTERS) - 1,
            musical_meaning=f"{band} band filter type",
            allowed_values=_FILTERS,
        )
        for index, band in enumerate(_BAND_NAMES, 1)
    },
    "Scale": ParameterSchema(
        ScalingType.LINEAR, -15.0, 15.0, ParameterUnit.DB, "Overall EQ output gain"
    ),
    "Mode": ParameterSchema(
        ScalingType.CUSTOM,
        0,
        1,
        musical_meaning="EQ processing mode",
        allowed_values=("L/R", "M/S"),
    ),
    "Oversampling": ParameterSchema(
        ScalingType.CUSTOM,
        0,
        1,
        musical_meaning="Enable oversampling for higher quality",
        allowed_values=("Off", "On"),
    ),
}
