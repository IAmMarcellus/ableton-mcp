"""Device operations. Native values bypass musical unit conversion by design."""

import json

from ableton_mcp.domain.parameters.conversion import (
    ParameterConversionError,
    ParameterValidationError,
    format_musical_value,
    musical_to_normalized,
    normalized_to_musical,
    suggest_musical_value,
)
from ableton_mcp.domain.parameters.discovery import categorize, device_type, matching, suggestions
from ableton_mcp.domain.parameters.native import device_choices, native_value, normalized_value
from ableton_mcp.domain.parameters.schemas import (
    get_device_schema,
    get_parameter_schema,
    list_supported_devices,
)
from ableton_mcp.operations.context import Arguments, CommandClient
from ableton_mcp.operations.device_io import address, describe, write_parameter


def get(ableton: CommandClient, arguments: Arguments) -> str:
    return json.dumps(describe(ableton, arguments), indent=2)


def get_plugin_presets(ableton: CommandClient, arguments: Arguments) -> str:
    return json.dumps(ableton.send_command("get_plugin_presets", address(arguments)), indent=2)


def set_parameter(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    name = params.get("parameter_name")
    index = params.get("parameter_index")
    value = params.get("value")
    if name is None and index is None:
        return "Error: Either parameter_name or parameter_index must be provided"
    if value is None:
        return "Error: Value must be provided"
    result = ableton.send_command(
        "set_device_parameter",
        {**address(arguments), "parameter_name": name, "parameter_index": index, "value": value},
    )
    if "parameter_name" not in result:
        return f"Failed to set parameter: {result.get('message', 'Unknown error')}"
    return f"Set parameter '{result['parameter_name']}' of device '{result['device_name']}' to {result['value']}"


def select_plugin_preset(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    index = params.get("preset_index")
    name = params.get("preset_name")
    if index is None and name is None:
        return "Error: Either preset_index or preset_name must be provided"
    result = ableton.send_command(
        "select_plugin_preset",
        {
            **address(arguments),
            "preset_index": index,
            "preset_name": name,
        },
    )
    return json.dumps(result, indent=2)


def get_common(ableton: CommandClient, arguments: Arguments) -> str:
    info = describe(ableton, arguments)
    if "error" in info:
        return json.dumps(info, indent=2)
    parameters = info.get("parameters", [])
    return json.dumps(
        {
            "device_name": info.get("device_name"),
            "categories": categorize(parameters),
            "total_parameters": len(parameters),
        },
        indent=2,
    )


def set_by_type(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    kind = params.get("parameter_type")
    value = params.get("value")
    if kind is None or value is None:
        return "Error: parameter_type and value are required for set_by_type action"
    info = describe(ableton, arguments)
    if "error" in info:
        return f"Error getting device info: {info['error']}"
    matches = matching(info.get("parameters", []), kind)
    if not matches:
        return f"No parameters found matching type '{kind}'"
    result = write_parameter(ableton, arguments, str(matches[0]["name"]), value)
    if "parameter_name" not in result:
        return f"Failed to set {kind} parameter: {result.get('message', 'Unknown error')}"
    return f"Set {kind} parameter '{result['parameter_name']}' to {result['value']}"


def search(ableton: CommandClient, arguments: Arguments) -> str:
    term = arguments["params"].get("search_term")
    if term is None:
        return "Error: search_term is required for search action"
    info = describe(ableton, arguments)
    if "error" in info:
        return json.dumps(info, indent=2)
    matches = matching(info.get("parameters", []), term)
    return json.dumps(
        {
            "device_name": info.get("device_name"),
            "search_term": term,
            "matching_parameters": matches,
            "total_matches": len(matches),
        },
        indent=2,
    )


def get_suggestions(ableton: CommandClient, arguments: Arguments) -> str:
    info = describe(ableton, arguments)
    if "error" in info:
        return json.dumps(info, indent=2)
    kind = device_type(info.get("device_name", ""), info.get("device_class", ""))
    groups = suggestions(kind, info.get("parameters", []))
    return json.dumps(
        {
            "device_name": info.get("device_name"),
            "device_type": kind,
            "suggestions": groups,
            "total_suggestions": sum(len(group) for group in groups.values()),
        },
        indent=2,
    )


def set_macro(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    number = params.get("macro_number")
    value = params.get("value")
    if number is None or value is None:
        return "Error: macro_number and value are required for set_macro action"
    if not 1 <= number <= 8:
        return "Error: Macro number must be between 1 and 8"
    name = f"Macro {number}"
    result = write_parameter(ableton, arguments, name, value)
    if "parameter_name" not in result:
        message = result.get("message", "Parameter not found or device does not support macros")
        return f"Failed to set {name}: {message}"
    return f"Set {name} to {result['value']}"


def set_musical(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    name = params.get("parameter_name")
    value = params.get("value")
    if name is None or value is None:
        return "Error: parameter_name and value are required for set_musical action"
    info = describe(ableton, arguments)
    if "error" in info:
        return json.dumps(info, indent=2)
    device_name = info.get("device_name", "Unknown")
    try:
        normalized = musical_to_normalized(device_name, name, value)
    except (ParameterConversionError, ParameterValidationError) as exc:
        return f"Parameter error: {exc}"
    schema = get_parameter_schema(device_name, name)
    display = format_musical_value(value, schema.unit) if schema else value
    choices = device_choices(info.get("parameters", [])).get(name, ())
    native = native_value(normalized, choices, scale=schema.allowed_values if schema else None)
    result = write_parameter(ableton, arguments, name, native)
    if "parameter_name" not in result:
        return f"Failed to set parameter: {result.get('message', 'Unknown error')}"
    return f"Set parameter '{result['parameter_name']}' of device '{result['device_name']}' to {display}"


def get_schema(ableton: CommandClient, arguments: Arguments) -> str:
    info = describe(ableton, arguments)
    if "error" in info:
        return json.dumps(info, indent=2)
    device_name = info.get("device_name", "Unknown")
    schemas = get_device_schema(device_name)
    if not schemas:
        supported = ", ".join(list_supported_devices())
        return f"No parameter schema available for device '{device_name}'. Supported devices: {supported}"
    return json.dumps(
        {
            "device_name": device_name,
            "supported_parameters": {name: schema.metadata() for name, schema in schemas.items()},
            "total_parameters": len(schemas),
        },
        indent=2,
    )


def get_musical_values(ableton: CommandClient, arguments: Arguments) -> str:
    info = describe(ableton, arguments)
    if "error" in info:
        return json.dumps(info, indent=2)
    device_name = info.get("device_name", "Unknown")
    parameters: dict[str, dict[str, object]] = {}
    unsupported: list[dict[str, object]] = []
    choices = device_choices(info.get("parameters", []))
    for parameter in info.get("parameters", []):
        name = parameter["name"]
        items = choices.get(name, ())
        normalized = normalized_value(parameter["value"], items)
        try:
            value = normalized_to_musical(device_name, name, normalized)
        except (ParameterConversionError, ParameterValidationError):
            unsupported.append({"name": name, "normalized_value": normalized})
            continue
        schema = get_parameter_schema(device_name, name)
        if schema:
            if items and schema.allowed_values:
                value = items[int(parameter["value"])]
            parameters[name] = {
                "musical_value": value,
                "formatted_value": format_musical_value(value, schema.unit),
                "unit": schema.unit.value,
                "normalized_value": normalized,
                "musical_meaning": schema.musical_meaning,
            }
    return json.dumps(
        {
            "device_name": device_name,
            "parameters": parameters,
            "unsupported_parameters": unsupported,
        },
        indent=2,
    )


def validate_musical_value(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    name = params.get("parameter_name")
    value = params.get("value")
    if name is None or value is None:
        return "Error: parameter_name and value are required for validate_musical_value action"
    info = describe(ableton, arguments)
    if "error" in info:
        return json.dumps(info, indent=2)
    device_name = info.get("device_name", "Unknown")
    schema = get_parameter_schema(device_name, name) if isinstance(name, str) else None
    result: dict[str, object]
    try:
        normalized = musical_to_normalized(device_name, name, value)
    except (ParameterConversionError, ParameterValidationError) as exc:
        result = {
            "valid": False,
            "error": str(exc),
            "parameter_name": name,
            "attempted_value": value,
        }
        if schema:
            result.update(
                {
                    "expected_range": [schema.range_min, schema.range_max],
                    "expected_unit": schema.unit.value,
                    "suggestion": suggest_musical_value(device_name, name),
                }
            )
    else:
        result = {
            "valid": True,
            "device_name": device_name,
            "parameter_name": name,
            "musical_value": value,
            "normalized_value": normalized,
        }
        if schema:
            result.update(
                {
                    "formatted_value": format_musical_value(value, schema.unit),
                    "unit": schema.unit.value,
                    "range": [schema.range_min, schema.range_max],
                    "musical_meaning": schema.musical_meaning,
                }
            )
    return json.dumps(result, indent=2)


ACTIONS = {
    "get": get,
    "set": set_parameter,
    "get_plugin_presets": get_plugin_presets,
    "select_plugin_preset": select_plugin_preset,
    "get_common": get_common,
    "set_by_type": set_by_type,
    "search": search,
    "get_suggestions": get_suggestions,
    "set_macro": set_macro,
    "set_musical": set_musical,
    "get_schema": get_schema,
    "get_musical_values": get_musical_values,
    "validate_musical_value": validate_musical_value,
}
