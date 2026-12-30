"""EQ Eight band edits and presets using one borrowed connection."""

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from ableton_mcp.domain.parameters.conversion import (
    ParameterConversionError,
    ParameterValidationError,
    format_musical_value,
    musical_to_normalized,
)
from ableton_mcp.domain.parameters.eq_eight import EQ_EIGHT_SCHEMAS, FILTER_ALIASES
from ableton_mcp.domain.parameters.models import MusicalValue, ParameterUnit
from ableton_mcp.domain.parameters.native import device_choices, native_value
from ableton_mcp.domain.parameters.presets import DEVICE_PRESETS, EQ_PRESETS
from ableton_mcp.operations.context import Arguments, CommandClient, Operation
from ableton_mcp.operations.device_io import describe, parameter_payload, write_parameter
from ableton_mcp.transport.protocol import InvalidResponse, encode_command


@dataclass(frozen=True, slots=True)
class _Edit:
    parameter: str
    value: float
    description: str = ""
    scale: Sequence[MusicalValue] | None = None


def _apply(
    ableton: CommandClient,
    arguments: Arguments,
    edits: list[_Edit],
    *,
    choices: Mapping[str, tuple[str, ...]] | None = None,
) -> list[str]:
    """Preflight the entire edit before writing. A rejected write stops the sequence."""
    if choices:
        edits = [
            _Edit(
                edit.parameter,
                native_value(edit.value, choices.get(edit.parameter, ()), scale=edit.scale),
                edit.description,
            )
            for edit in edits
        ]
    for edit in edits:
        encode_command(
            "set_device_parameter",
            parameter_payload(arguments, edit.parameter, edit.value),
            max_request_bytes=getattr(ableton, "max_request_bytes", None),
        )

    changes: list[str] = []
    for edit in edits:
        result = write_parameter(ableton, arguments, edit.parameter, edit.value)
        value = result.get("value")
        if (
            result.get("status") == "error"
            or result.get("parameter_name") != edit.parameter
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise InvalidResponse(f"Missing confirmation for EQ parameter '{edit.parameter}'")
        changes.append(edit.description or f"Set {edit.parameter} to {value}")
    return changes


def _eq_choices(ableton: CommandClient, arguments: Arguments) -> dict[str, tuple[str, ...]]:
    info = describe(ableton, arguments)
    if "EQ Eight" not in info.get("device_name", ""):
        raise ValueError(f"Device at index {arguments['device_index']} is not an EQ Eight device")
    return device_choices(info.get("parameters", []))


def _display(label: str, value: MusicalValue) -> str:
    if label == "frequency":
        return format_musical_value(value, ParameterUnit.HZ)
    if label == "gain":
        return format_musical_value(value, ParameterUnit.DB)
    if label == "Q":
        return f"{float(value):.2f}"
    return str(value)


def _band_value(label: str, raw: object, *, musical: bool) -> MusicalValue:
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise ParameterValidationError(f"Invalid {label} value")
    if label == "type":
        if isinstance(raw, float) and not float(raw).is_integer():
            raise ParameterValidationError("Filter type index must be an integer")
        if not musical:
            return FILTER_ALIASES.get(str(raw).lower(), raw)
    return raw


def _band_edits(
    band: int,
    params: Mapping[str, object],
    *,
    musical: bool = False,
) -> list[_Edit]:
    # Session band indices start at zero, Live's parameter names at one.
    fields = (
        ("frequency", "Frequency", params.get("frequency")),
        ("gain", "Gain", params.get("gain")),
        ("Q", "Resonance", params.get("q", None if musical else params.get("resonance"))),
        ("type", "Filter Type", params.get("filter_type", None if musical else params.get("type"))),
    )
    edits: list[_Edit] = []
    for label, field, raw in fields:
        if raw is None:
            continue
        parameter = f"{band + 1} {field} A"
        try:
            value = _band_value(label, raw, musical=musical)
            normalized = musical_to_normalized("EQ Eight", parameter, value)
        except (ParameterConversionError, ParameterValidationError) as exc:
            error_label = "filter type" if musical and label == "type" else label
            raise ParameterValidationError(f"{error_label} error: {exc}") from exc
        display = _display(label, raw if isinstance(raw, str) else value)
        edits.append(
            _Edit(
                parameter,
                normalized,
                f"{label}: {display}",
                scale=EQ_EIGHT_SCHEMAS[parameter].allowed_values,
            )
        )
    return edits


def _set_band(ableton: CommandClient, arguments: Arguments, *, musical: bool) -> str:
    choices = _eq_choices(ableton, arguments)
    params = arguments["params"]
    band = params.get("band_index")
    if band is None:
        action = "set_band_musical" if musical else "set_band"
        return f"Error: band_index is required for {action} action"
    if not 0 <= band <= 7:
        return "Error: Band index must be between 0 and 7"
    edits = _band_edits(band, params, musical=musical)
    changes = ", ".join(_apply(ableton, arguments, edits, choices=choices))
    if changes:
        suffix = " parameters" if musical else ""
        return f"Set EQ band {band + 1}{suffix}: {changes}"
    if musical:
        return "Error: At least one parameter (frequency, gain, q, filter_type) must be provided"
    return "No parameters were provided to set"


def set_band(ableton: CommandClient, arguments: Arguments) -> str:
    return _set_band(ableton, arguments, musical=False)


def set_band_musical(ableton: CommandClient, arguments: Arguments) -> str:
    return _set_band(ableton, arguments, musical=True)


def _mode_value(mode: object) -> float:
    modes = {"stereo": 0, "l/r": 1, "m/s": 2}
    if isinstance(mode, str) and mode.lower() in modes:
        return modes[mode.lower()] / 2.0
    if isinstance(mode, (int, float)) and not isinstance(mode, bool) and mode in (0, 1, 2):
        return mode / 2.0
    raise ParameterValidationError(f"Unknown mode '{mode}'. Available modes: {', '.join(modes)}")


def _global_edits(params: Mapping[str, object]) -> list[_Edit]:
    scale = params.get("scale")
    mode = params.get("mode")
    oversampling = params.get("oversampling")
    edits: list[_Edit] = []
    if scale is not None:
        if (
            isinstance(scale, bool)
            or not isinstance(scale, (int, float))
            or not math.isfinite(scale)
        ):
            raise ParameterValidationError("Scale must be a finite number")
        normalized = max(0.0, min(1.0, (scale - 0.5) / 1.5))
        edits.append(_Edit("Scale", normalized, f"scale: {scale}"))
    if mode is not None:
        edits.append(
            _Edit("Mode", _mode_value(mode), f"mode: {mode}", scale=("Stereo", "L/R", "M/S"))
        )
    if oversampling is not None:
        if oversampling not in (True, False):
            raise ParameterValidationError("Oversampling must be a boolean or 0 or 1")
        state = "on" if oversampling else "off"
        edits.append(
            _Edit(
                "Oversampling",
                1.0 if oversampling else 0.0,
                f"oversampling: {state}",
                scale=EQ_EIGHT_SCHEMAS["Oversampling"].allowed_values,
            )
        )
    return edits


def set_global(ableton: CommandClient, arguments: Arguments) -> str:
    choices = _eq_choices(ableton, arguments)
    changes = _apply(ableton, arguments, _global_edits(arguments["params"]), choices=choices)
    if not changes:
        return "No parameters were provided to set"
    return f"Set EQ global parameters: {', '.join(changes)}"


def apply_preset(ableton: CommandClient, arguments: Arguments) -> str:
    choices = _eq_choices(ableton, arguments)
    name = arguments["params"].get("preset_type")
    if name is None:
        return "Error: preset_type is required for apply_preset action"
    if name not in EQ_PRESETS:
        return f"EQ preset '{name}' not found. Available presets: {', '.join(EQ_PRESETS)}"
    preset = EQ_PRESETS[name]
    changes: list[str] = []
    edits: list[_Edit] = []
    if name == "reset_all_bands":
        edits.extend(_Edit(f"{i} Filter On A", 0.0, "Off") for i in range(1, 9))
        changes.append("all off")
    for config in preset["bands"]:
        band = config["band"]
        band_edits = _band_edits(band, config)
        if name in FILTER_ALIASES and name != "flat":
            edits.append(_Edit(f"{band + 1} Filter On A", 1.0, "On"))
        edits.extend(band_edits)
        details = ", ".join(edit.description for edit in band_edits)
        changes.append(f"Band {band + 1}: {details or 'configured'}")
    _apply(ableton, arguments, edits, choices=choices)
    return f"Applied EQ preset '{name}' ({preset['description']}) to bands: {', '.join(changes)}"


def apply_device_preset(ableton: CommandClient, arguments: Arguments) -> str:
    _eq_choices(ableton, arguments)
    name = arguments["params"].get("preset_name")
    if name is None:
        return "Error: preset_name is required for apply_device_preset action"
    if name not in DEVICE_PRESETS:
        return f"Device preset '{name}' not found. Available presets: {', '.join(DEVICE_PRESETS)}"
    edits = [_Edit(item["name"], item["value"]) for item in DEVICE_PRESETS[name]["parameters"]]
    changes = _apply(ableton, arguments, edits)
    return f"Applied device preset '{name}': {'; '.join(changes)}"


def get_available_presets(ableton: CommandClient, arguments: Arguments) -> str:
    return json.dumps(
        {
            "eq_presets": list(EQ_PRESETS),
            "eq_preset_descriptions": {
                name: preset["description"] for name, preset in EQ_PRESETS.items()
            },
            "device_presets": list(DEVICE_PRESETS),
            "device_preset_descriptions": {
                name: preset["description"] for name, preset in DEVICE_PRESETS.items()
            },
        },
        indent=2,
    )


ACTIONS: dict[str, Operation] = {
    "set_band": set_band,
    "set_global": set_global,
    "apply_preset": apply_preset,
    "apply_device_preset": apply_device_preset,
    "get_available_presets": get_available_presets,
    "set_band_musical": set_band_musical,
}
