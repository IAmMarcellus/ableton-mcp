"""Inspect an installed wheel outside the checkout. Never start the server or installer."""

import asyncio
import json
from importlib.metadata import distribution, version
from pathlib import Path

from ableton_mcp.cli import app
from ableton_mcp.cli.installer import helper_paths, remote_script_source
from ableton_mcp.server.app import create_server, main
from AbletonMCP_Remote_Script.dispatch import COMMANDS
from MCP_Server import cli, server

dist = distribution("ableton-mcp")
entry = next(ep for ep in dist.entry_points if ep.name == "ableton-mcp")
assert entry.load() is cli.main is app.main
assert server.main is main
assert "get_session_info" in COMMANDS
source = remote_script_source()
remote_src = Path(__file__).resolve().parents[1] / "AbletonMCP_Remote_Script"
for module in remote_src.rglob("*.py"):
    relative = module.relative_to(remote_src)
    assert (source / relative).is_file(), relative
assert dist.files and not any(file.parts[0] == "typings" for file in dist.files)
for filename, _ in helper_paths(source):
    assert (source / "MaxForLive" / filename).is_file(), filename
# The wheel resolves a fresh dependency set. Confirm that FastMCP still
# generates the same schemas without opening a stdio session.
fixture = Path(__file__).resolve().parents[1] / "tests/fixtures/schemas_v1.json"
schemas = json.loads(fixture.read_text(encoding="utf-8"))
tools = asyncio.run(create_server().list_tools())
assert [tool.name for tool in tools] == list(schemas)
for tool in tools:
    # Some Pydantic releases spell out the JSON Schema default for dict[str, Any].
    # Accept that spelling only for the unrestricted object branch of params.
    params = tool.inputSchema["properties"].get("params", {})
    for branch in params.get("anyOf", []):
        if branch == {"type": "object", "additionalProperties": True}:
            del branch["additionalProperties"]
    assert tool.inputSchema == schemas[tool.name], tool.name
print(
    f"Verified {dist.version} wheel with mcp {version('mcp')}, {len(tools)} schemas, "
    "legacy imports and Remote Script resources"
)
