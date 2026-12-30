"""Legacy contract imports."""

from ableton_mcp.contracts.catalog import (
    TOOL_CONTRACT_SCHEMA_VERSION,
    TOOL_CONTRACTS,
    tool_contract_catalog,
)
from ableton_mcp.tools.catalog import tool_contracts

__all__ = [
    "TOOL_CONTRACTS",
    "TOOL_CONTRACT_SCHEMA_VERSION",
    "tool_contract_catalog",
    "tool_contracts",
]
