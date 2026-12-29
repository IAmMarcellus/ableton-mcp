"""Commands shared by device, EQ and effect operations."""

from typing import Any

from ableton_mcp.operations.context import Arguments, CommandClient


def address(arguments: Arguments) -> dict[str, int]:
    return {"track_index": arguments["track_index"], "device_index": arguments["device_index"]}


def describe(ableton: CommandClient, arguments: Arguments) -> dict[str, Any]:
    return ableton.send_command("get_device_parameters", address(arguments))


def parameter_payload(arguments: Arguments, name: str, value: float | str) -> Arguments:
    """Preflight and delivery must use the same wire shape."""
    return {**address(arguments), "parameter_name": name, "value": value}


def write_parameter(
    ableton: CommandClient, arguments: Arguments, name: str, value: float | str
) -> dict[str, Any]:
    return ableton.send_command("set_device_parameter", parameter_payload(arguments, name, value))
