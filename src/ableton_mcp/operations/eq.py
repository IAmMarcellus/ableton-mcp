"""EQ Eight band edits and presets using one borrowed connection."""

import json
from collections.abc import Mapping

from ableton_mcp.domain.parameters.conversion import (
    ParameterConversionError,
    ParameterValidationError,
    format_musical_value,
    musical_to_normalized,
)
from ableton_mcp.domain.parameters.eq_eight import FILTER_ALIASES
from ableton_mcp.domain.parameters.models import MusicalValue, ParameterUnit
from ableton_mcp.domain.parameters.presets import DEVICE_PRESETS, EQ_PRESETS
from ableton_mcp.operations.context import Arguments, CommandClient, Operation
from ableton_mcp.operations.device_io import describe, write_parameter
from ableton_mcp.transport.protocol import RemoteError


def _check_device(ableton: CommandClient, arguments: Arguments) -> str | None:
    if "EQ Eight" not in describe(ableton, arguments).get("device_name", ""):
        return f"Error: Device at index {arguments['device_index']} is not an EQ Eight device"
    return None


def _display(label: str, value: MusicalValue) -> str:
    if label == "frequency":
        return format_musical_value(value, ParameterUnit.HZ)
    if label == "gain":
        return format_musical_value(value, ParameterUnit.DB)
    if label == "Q":
        return f"{float(value):.2f}"
    return str(value)


def _write_band(
    ableton: CommandClient,
    arguments: Arguments,
    band: int,
    params: Mapping[str, object],
    *,
    musical: bool = False,
) -> str:
    # Session band indices start at zero, Live's parameter names at one.
    fields = (
        ("frequency", "Frequency", params.get("frequency")),
        ("gain", "Gain", params.get("gain")),
        ("Q", "Resonance", params.get("q", None if musical else params.get("resonance"))),
        ("type", "Filter Type", params.get("filter_type", None if musical else params.get("type"))),
    )
    changes: list[str] = []
    for label, field, raw in fields:
        if raw is None:
            continue
        parameter = f"{band + 1} {field} A"
        try:
            if not isinstance(raw, (int, float, str)):
                raise ParameterValidationError(f"Invalid {label} value")
            value = (
                FILTER_ALIASES.get(str(raw).lower(), raw)
                if label == "type" and not musical
                else raw
            )
            normalized = musical_to_normalized("EQ Eight", parameter, value)
            display = _display(label, raw)
        except (ParameterConversionError, ParameterValidationError) as exc:
            error_label = "filter type" if musical and label == "type" else label
            changes.append(f"{error_label} error: {exc}")
            continue
        write_parameter(ableton, arguments, parameter, normalized)
        changes.append(f"{label}: {display}")
    return ", ".join(changes)


def _set_band(ableton: CommandClient, arguments: Arguments, *, musical: bool) -> str:
    error = _check_device(ableton, arguments)
    if error:
        return error
    params = arguments["params"]
    band = params.get("band_index")
    if band is None:
        action = "set_band_musical" if musical else "set_band"
        return f"Error: band_index is required for {action} action"
    if not 0 <= band <= 7:
        return "Error: Band index must be between 0 and 7"
    changes = _write_band(ableton, arguments, band, params, musical=musical)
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


def set_global(ableton: CommandClient, arguments: Arguments) -> str:
    error = _check_device(ableton, arguments)
    if error:
        return error
    params = arguments["params"]
    scale = params.get("scale")
    mode = params.get("mode")
    oversampling = params.get("oversampling")
    changes: list[str] = []

    if scale is not None:
        normalized = max(0.0, min(1.0, (scale - 0.5) / 1.5))
        write_parameter(ableton, arguments, "Scale", normalized)
        changes.append(f"scale: {scale}")
    if mode is not None:
        modes = {"stereo": 0, "l/r": 1, "m/s": 2}
        if isinstance(mode, str):
            if mode.lower() not in modes:
                return f"Error: Unknown mode '{mode}'. Available modes: {', '.join(modes)}"
            index = modes[mode.lower()]
        else:
            index = mode
        write_parameter(ableton, arguments, "Mode", index / 2.0)
        changes.append(f"mode: {mode}")
    if oversampling is not None:
        write_parameter(ableton, arguments, "Oversampling", 1.0 if oversampling else 0.0)
        changes.append(f"oversampling: {'on' if oversampling else 'off'}")
    if not changes:
        return "No parameters were provided to set"
    return f"Set EQ global parameters: {', '.join(changes)}"


def apply_preset(ableton: CommandClient, arguments: Arguments) -> str:
    error = _check_device(ableton, arguments)
    if error:
        return error
    name = arguments["params"].get("preset_type")
    if name is None:
        return "Error: preset_type is required for apply_preset action"
    if name not in EQ_PRESETS:
        return f"EQ preset '{name}' not found. Available presets: {', '.join(EQ_PRESETS)}"
    preset = EQ_PRESETS[name]
    changes: list[str] = []
    for config in preset["bands"]:
        band = config["band"]
        details = _write_band(ableton, arguments, band, config)
        changes.append(f"Band {band + 1}: {details or 'configured'}")
    return f"Applied EQ preset '{name}' ({preset['description']}) to bands: {', '.join(changes)}"


def apply_device_preset(ableton: CommandClient, arguments: Arguments) -> str:
    error = _check_device(ableton, arguments)
    if error:
        return error
    name = arguments["params"].get("preset_name")
    if name is None:
        return "Error: preset_name is required for apply_device_preset action"
    if name not in DEVICE_PRESETS:
        return f"Device preset '{name}' not found. Available presets: {', '.join(DEVICE_PRESETS)}"
    changes: list[str] = []
    for setting in DEVICE_PRESETS[name]["parameters"]:
        parameter = setting["name"]
        try:
            result = write_parameter(ableton, arguments, parameter, setting["value"])
        except RemoteError as exc:
            # A rejected parameter is recoverable. A lost acknowledgement is not.
            changes.append(f"Error setting {setting}: {exc}")
            continue
        if "parameter_name" in result:
            changes.append(f"Set {result['parameter_name']} to {result['value']}")
        else:
            changes.append(f"Failed to set {parameter}: {result.get('message', 'Unknown error')}")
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
