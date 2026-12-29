"""Inspect an installed wheel outside the checkout. Never start the server or installer."""

from importlib.metadata import distribution

from ableton_mcp.cli import app
from ableton_mcp.cli.installer import helper_paths, remote_script_source
from ableton_mcp.server.app import main
from AbletonMCP_Remote_Script.dispatch import COMMANDS
from MCP_Server import cli, server

dist = distribution("ableton-mcp")
entry = next(ep for ep in dist.entry_points if ep.name == "ableton-mcp")
assert entry.load() is cli.main is app.main
assert server.main is main
assert "get_session_info" in COMMANDS
source = remote_script_source()
assert (source / "commands" / "__init__.py").is_file()
for filename, _ in helper_paths(source):
    assert (source / "MaxForLive" / filename).is_file(), filename
print(f"Verified {dist.version} wheel, legacy imports and Remote Script resources")
