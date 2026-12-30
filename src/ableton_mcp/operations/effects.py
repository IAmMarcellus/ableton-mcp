"""Effect controls with device-specific parameter search order and value scales."""

import math
from collections.abc import Callable, Mapping, Sequence

from ableton_mcp.domain.parameters.schemas import REVERB_PARAM_NAMES
from ableton_mcp.operations.context import Arguments, CommandClient, Operation
from ableton_mcp.operations.device_io import describe, write_parameter


def _find_parameter(parameters: Sequence[Mapping[str, object]], effect: str) -> str | None:
    names = [str(parameter["name"]) for parameter in parameters]
    if effect == "reverb amount":
        # Reverb prefers a named dry/wet knob even if other knobs occur first.
        return next(
            (name for term in REVERB_PARAM_NAMES for name in names if term in name.lower()), None
        )
    if effect == "delay time":
        names = [name for name in names if "feedback" not in name.lower()]
        terms = ("time", "delay time", "delay", "left time", "right time")
    else:
        terms = ("frequency", "freq", "cutoff", "cut")
    return next((name for name in names if any(term in name.lower() for term in terms)), None)


def _set_effect(
    ableton: CommandClient,
    arguments: Arguments,
    effect: str,
    value: float,
    describe_change: Callable[[str, float], str],
) -> str:
    info = describe(ableton, arguments)
    if "error" in info:
        return f"Error getting device info: {info['error']}"
    name = _find_parameter(info.get("parameters", []), effect)
    if name is None:
        return (
            f"Could not find {effect} parameter for device '{info.get('device_name', 'unknown')}'"
        )
    result = write_parameter(ableton, arguments, name, value)
    if "parameter_name" not in result:
        return f"Failed to set {effect}: {result.get('message', 'Unknown error')}"
    return describe_change(result["parameter_name"], result["value"])


def set_reverb_amount(ableton: CommandClient, arguments: Arguments) -> str:
    amount = arguments["params"].get("amount")
    if amount is None:
        return "Error: amount parameter is required for set_reverb_amount action"
    return _set_effect(
        ableton,
        arguments,
        "reverb amount",
        amount,
        lambda name, value: f"Set reverb amount '{name}' to {value}",
    )


def set_delay_time(ableton: CommandClient, arguments: Arguments) -> str:
    time_ms = arguments["params"].get("time_ms")
    if time_ms is None:
        return "Error: time_ms parameter is required for set_delay_time action"
    # This shortcut historically uses a linear 2-second maximum, unlike set_musical.
    normalized = min(time_ms / 2000.0, 1.0)
    return _set_effect(
        ableton,
        arguments,
        "delay time",
        normalized,
        lambda name, value: f"Set delay time '{name}' to {time_ms}ms (normalized: {value})",
    )


def set_filter_cutoff(ableton: CommandClient, arguments: Arguments) -> str:
    frequency = arguments["params"].get("frequency")
    if frequency is None:
        return "Error: frequency parameter is required for set_filter_cutoff action"
    hz = max(20.0, min(frequency, 20000.0))
    normalized = math.log(hz / 20.0) / math.log(20000.0 / 20.0)
    return _set_effect(
        ableton,
        arguments,
        "filter cutoff",
        normalized,
        lambda name, value: f"Set filter cutoff '{name}' to {hz}Hz (normalized: {value:.3f})",
    )


ACTIONS: dict[str, Operation] = {
    "set_reverb_amount": set_reverb_amount,
    "set_delay_time": set_delay_time,
    "set_filter_cutoff": set_filter_cutoff,
}
