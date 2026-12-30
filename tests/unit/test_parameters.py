"""Musical conversion regressions and round trips across all supported device families."""

import math

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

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
from ableton_mcp.domain.parameters.models import ParameterSchema, ParameterUnit, ScalingType
from ableton_mcp.domain.parameters.schemas import (
    DEVICE_SCHEMAS,
    get_device_schema,
    get_parameter_schema,
    list_device_parameters,
    list_supported_devices,
)


@pytest.mark.parametrize(
    "device, parameter, values",
    [
        ("EQ Eight", "1 Frequency A", [20, 100, 1000, 5000, 20000]),
        ("EQ Eight", "1 Gain A", [-15, -6, 0, 6, 15]),
        ("EQ Eight", "1 Resonance A", [0.1, 0.7, 1, 10, 40]),
        ("Compressor", "Ratio", [1, 2, 4, 8, 20]),
        ("Compressor", "Threshold", [-60, -30, -18, -12, 0]),
        ("Compressor", "Attack", [0.01, 1, 10, 50, 100]),
    ],
)
def test_scale_round_trips(device: str, parameter: str, values: list[float]) -> None:
    normalized = [musical_to_normalized(device, parameter, value) for value in values]
    assert normalized[0] == 0.0
    assert normalized[-1] == 1.0
    assert normalized == sorted(normalized)
    for value, fraction in zip(values, normalized, strict=True):
        assert normalized_to_musical(device, parameter, fraction) == pytest.approx(value)


@given(st.floats(min_value=0, max_value=1))
@example(0.0)
@example(1.0)
def test_discrete_and_continuous_scales_have_stable_inverses(fraction: float) -> None:
    for device, schemas in DEVICE_SCHEMAS.items():
        for name, schema in schemas.items():
            value = normalized_to_musical(device, name, fraction)
            if schema.allowed_values:
                index = round(fraction * (len(schema.allowed_values) - 1))
                assert value == schema.allowed_values[index]
                expected = index / (len(schema.allowed_values) - 1)
            else:
                assert isinstance(value, float)
                assert schema.range_min <= value <= schema.range_max
                expected = fraction
            assert musical_to_normalized(device, name, value) == pytest.approx(expected)


@pytest.mark.parametrize(
    "device, parameter, display, number",
    [
        ("eq8", "1 frequency a", "1 kHz", 1000),
        ("eq_eight", "1 Frequency A", "440Hz", 440),
        ("equalizer", "1 Gain A", "-3 dB", -3),
        ("Comp", "Attack", "0.01s", 10),
        ("Compressor", "Release", "250 ms", 250),
        ("Reverb", "Decay Time", "1.5s", 1.5),
        ("Reverb", "Decay Time", "1500 ms", 1.5),
        ("Reverb", "Room Size", "80%", 80),
        ("Delay", "Feedback", "45", 45),
        ("Auto Filter", "Filter Type", "notch", 3),
        ("Delay", "Time (Sync)", "1/8", 6),
    ],
)
def test_units_aliases_and_discrete_labels(
    device: str, parameter: str, display: str, number: float
) -> None:
    assert musical_to_normalized(device, parameter, display) == musical_to_normalized(
        device, parameter, number
    )


@pytest.mark.parametrize(
    "parameter, bad",
    [
        ("1 Frequency A", -100),
        ("1 Frequency A", 0),
        ("1 Frequency A", 50000),
        ("1 Frequency A", "bad kHz"),
        ("1 Gain A", -20),
        ("1 Gain A", 20),
        ("1 Gain A", "one dB"),
        ("1 Gain A", float("nan")),
        ("1 Gain A", float("inf")),
        ("1 Filter Type A", "Invalid Type"),
        ("1 Filter Type A", 8),
        ("1 Filter Type A", -1),
        ("1 Filter Type A", 0.75),
        ("1 Filter Type A", -0.25),
        ("1 Filter Type A", False),
        ("1 Filter Type A", ""),
    ],
)
def test_invalid_values_are_rejected(parameter: str, bad: float | str) -> None:
    with pytest.raises(ParameterValidationError):
        musical_to_normalized("EQ Eight", parameter, bad)


def test_normalized_inputs_clamp_finite_values_and_reject_non_finite() -> None:
    assert normalized_to_musical("EQ Eight", "1 Gain A", -1) == -15
    assert normalized_to_musical("EQ Eight", "1 Gain A", 10) == 15
    with pytest.raises(ParameterValidationError, match="NaN or infinity"):
        normalized_to_musical("EQ Eight", "1 Gain A", math.inf)


def test_oversized_normalized_integer_reports_a_parameter_error() -> None:
    with pytest.raises(ParameterConversionError, match="1 Gain A"):
        normalized_to_musical("EQ Eight", "1 Gain A", 10**310)


def test_schema_order_and_case_insensitive_matching() -> None:
    assert list_supported_devices() == ["EQ Eight", "Compressor", "Reverb", "Delay", "Auto Filter"]
    assert [len(schemas) for schemas in DEVICE_SCHEMAS.values()] == [35, 8, 9, 8, 9]
    assert get_device_schema("Echo") is get_device_schema("Delay")
    assert get_device_schema("Default EQ Eight Device") is get_device_schema("EQ Eight")
    assert get_parameter_schema("Delay", "TIME (SYNC)") is DEVICE_SCHEMAS["Delay"]["Time (Sync)"]
    assert get_parameter_schema("EQ Eight", "Gain") is DEVICE_SCHEMAS["EQ Eight"]["1 Gain A"]
    assert list_device_parameters("Unknown") is None
    with pytest.raises(ParameterConversionError, match="Available parameters:"):
        musical_to_normalized("Compressor", "Nonexistent", 2)


def test_parameter_info_and_suggestions() -> None:
    assert get_parameter_info("EQ Eight", "1 Frequency A") == {
        "device_name": "EQ Eight",
        "parameter_name": "1 Frequency A",
        "scaling": "logarithmic",
        "range": [20, 20000],
        "unit": "Hz",
        "musical_meaning": "Low band center frequency",
        "step_size": None,
        "allowed_values": None,
    }
    assert suggest_musical_value("EQ Eight", "1 Frequency A") == 100
    assert suggest_musical_value("Compressor", "Ratio", "vocal") == 4
    assert suggest_musical_value("Compressor", "Threshold") == -18
    assert suggest_musical_value("Reverb", "Room Size") == 50
    schema = ParameterSchema(ScalingType.LINEAR, -10, 10, step_size=2)
    assert validate_musical_value(schema, -4.75) == -4


@pytest.mark.parametrize(
    "value, unit, expected",
    [
        (440, ParameterUnit.HZ, "440.0 Hz"),
        (1500, ParameterUnit.HZ, "1.50 kHz"),
        (1, ParameterUnit.DB, "+1.0 dB"),
        (30, ParameterUnit.MS, "30.0 ms"),
        (1200, ParameterUnit.MS, "1.20 s"),
        (4, ParameterUnit.RATIO, "4.0:1"),
        ("Bell", ParameterUnit.NONE, "Bell"),
    ],
)
def test_display_units(value: float | str, unit: ParameterUnit, expected: str) -> None:
    assert format_musical_value(value, unit) == expected
