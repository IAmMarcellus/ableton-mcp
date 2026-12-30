"""The v1 JSON contract. Keep runtime callables out of serialized data."""

from typing import TypedDict


class ActionSpec(TypedDict):
    name: str
    description: str
    required_top_level: list[str]
    required_params: list[str]
    optional_params: list[str]
    required_any_params: list[list[str]]
    param_enums: dict[str, list[str]]


class ToolSpec(TypedDict):
    name: str
    description: str
    required_top_level: list[str]
    optional_top_level: list[str]
    top_level_enums: dict[str, list[str]]
    params_location: str
    actions: list[ActionSpec]
    examples: list[dict[str, object]]


class ToolCatalog(TypedDict):
    schema_version: int
    tools: list[ToolSpec]


def action_help(action: ActionSpec) -> str:
    fields = [*action["required_top_level"], *("params." + p for p in action["required_params"])]
    fields.extend(
        " or ".join("params." + p for p in group) for group in action["required_any_params"]
    )
    line = f"- {action['name']}: {action['description']}"
    if fields:
        line += " Requires " + ", ".join(fields) + "."
    if action["optional_params"]:
        line += " Optional params: " + ", ".join(action["optional_params"]) + "."
    for name, options in action["param_enums"].items():
        line += f" {name}: {', '.join(options)}."
    return line
