"""Compare the client-visible API to the pre-migration v1 release."""

import asyncio
import json
from pathlib import Path

from ableton_mcp.contracts.catalog import TOOL_CONTRACTS, description, tool_contract_catalog
from ableton_mcp.server.app import create_server
from ableton_mcp.tools.bindings import OPERATIONS
from ableton_mcp.tools.dispatch import selectors
from ableton_mcp.transport.connection import _SETTLE_COMMANDS
from ableton_mcp.transport.protocol import MAX_NEGOTIATED_BYTES, MAX_REQUEST_BYTES
from AbletonMCP_Remote_Script.dispatch import COMMANDS
from AbletonMCP_Remote_Script.transport import MAX_REQUEST_BYTES as REMOTE_LIMIT
from MCP_Server.server.tool_contracts import tool_contracts

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_catalog_has_no_unreviewed_wire_changes():
    baseline = json.loads((FIXTURES / "catalog_production_v1.json").read_text())
    assert tool_contract_catalog() == baseline
    assert json.loads(tool_contracts(None)) == baseline


def test_registered_input_schemas_and_order_match_reviewed_extensions():
    baseline = json.loads((FIXTURES / "schemas_v1.json").read_text())
    tools = asyncio.run(create_server().list_tools())
    assert [tool.name for tool in tools] == list(baseline)
    assert {tool.name: tool.inputSchema for tool in tools} == baseline
    assert {tool.name for tool in tools} == {*OPERATIONS, "tool_contracts"}
    for tool in tools:
        if tool.name != "tool_contracts":
            assert tool.description == description(tool.name)


def test_registration_binds_each_selector_exactly_once():
    assert len(TOOL_CONTRACTS) == len(OPERATIONS)
    for tool in TOOL_CONTRACTS:
        name = tool["name"]
        choices = selectors(name)
        assert len(choices) == len(set(choices))
        assert set(choices) == OPERATIONS[name].keys()
        for choice in choices:
            assert choice in description(name)


def test_transport_policies_refer_to_registered_remote_commands():
    assert MAX_REQUEST_BYTES == 4096
    assert MAX_NEGOTIATED_BYTES == REMOTE_LIMIT == 16 * 1024 * 1024
    assert _SETTLE_COMMANDS <= COMMANDS.keys()
    assert all(COMMANDS[name].main_thread for name in _SETTLE_COMMANDS)


def test_legacy_tool_constants_are_still_importable():
    from MCP_Server.server import consolidated_audio_capture as capture
    from MCP_Server.server import consolidated_browser as browser
    from MCP_Server.server import consolidated_drum_rack as rack

    assert capture.SUPPORTED_CAPTURE_ACTIONS == "status, capture_master, capture_session_clip"
    assert capture.DEFAULT_CAPTURE_DIR.endswith("ableton-mcp-captures")
    assert browser.BROWSER_COMMAND_TIMEOUT_SECONDS == 60
    assert browser.PLAYABLE_DEVICE_TYPES and browser.PLAYABLE_CLASS_NAMES
    assert browser.PLAYABLE_NAME_PARTS
    assert rack.DEFAULT_DRUM_RACK_URI == "query:Drums#Drum%20Rack"


def test_caller_cannot_mutate_the_authoritative_catalog():
    original = json.loads((FIXTURES / "catalog_production_v1.json").read_text())
    snapshot = tool_contract_catalog()
    actions = snapshot["tools"][0]["actions"]
    assert actions is not TOOL_CONTRACTS[0]["actions"]
    actions.clear()
    assert tool_contract_catalog() == original


def test_duplicate_action_definitions_are_rejected():
    from copy import deepcopy

    import pytest

    from ableton_mcp.tools.bindings import _bind

    tool = deepcopy(TOOL_CONTRACTS[0])
    tool["actions"].append(deepcopy(tool["actions"][0]))
    with pytest.raises(ValueError, match="Duplicate"):
        _bind(tool)


def test_every_invalid_selector_lists_catalog_options_without_a_checkout():
    from ableton_mcp.tools.dispatch import invoke
    from tests.helpers.operations import FakeClient

    client = FakeClient()
    for tool in TOOL_CONTRACTS:
        name = tool["name"]
        choices = [action["name"] for action in tool["actions"]]
        if name == "track_creation":
            choices = tool["top_level_enums"]["track_type"]
        result = invoke(name, "missing", {}, client.connection)
        assert result.startswith("Error: Unknown ")
        assert result.endswith(", ".join(choices))
    assert client.borrow_count == 0
