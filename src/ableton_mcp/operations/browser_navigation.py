"""Operations for browser navigation."""

import json

from ableton_mcp.operations.context import Arguments, CommandClient, Operation
from ableton_mcp.operations.playability import BROWSER_COMMAND_TIMEOUT_SECONDS, format_tree


def get_tree(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    category_type = params.get("category_type", "all")
    result = ableton.send_command(
        "get_browser_tree",
        {"category_type": category_type},
        max_total_seconds=BROWSER_COMMAND_TIMEOUT_SECONDS,
    )

    # Check if we got any categories
    if "available_categories" in result and len(result.get("categories", [])) == 0:
        available_cats = result.get("available_categories", [])
        return (
            f"No categories found for '{category_type}'. "
            f"Available browser categories: {', '.join(available_cats)}"
        )

    # Format the tree in a more readable way
    total_folders = result.get("total_folders", 0)
    formatted_output = f"Browser tree for '{category_type}' (showing {total_folders} folders):\n\n"

    # Format each category
    for category in result.get("categories", []):
        formatted_output += format_tree(category)
        formatted_output += "\n"

    return formatted_output


def get_items_at_path(ableton: CommandClient, arguments: Arguments) -> str:
    params = arguments["params"]
    path = params.get("path")
    if path is None:
        return "Error: path parameter is required for get_items_at_path action"

    result = ableton.send_command(
        "get_browser_items_at_path",
        {"path": path},
        max_total_seconds=BROWSER_COMMAND_TIMEOUT_SECONDS,
    )

    # Check if there was an error with available categories
    if "error" in result and "available_categories" in result:
        error = result.get("error", "")
        available_cats = result.get("available_categories", [])
        return f"Error: {error}\nAvailable browser categories: {', '.join(available_cats)}"

    return json.dumps(result, indent=2)


ACTIONS: dict[str, Operation] = {
    "get_tree": get_tree,
    "get_items_at_path": get_items_at_path,
}
