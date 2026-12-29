"""Public catalog adapter."""

import json

from ableton_mcp.contracts.catalog import tool_contract_catalog
from ableton_mcp.tools.context import ToolContext


def tool_contracts(ctx: ToolContext) -> str:
    """Return machine-readable tool names, actions, parameters and enum fields."""
    return json.dumps(tool_contract_catalog(), indent=2)
