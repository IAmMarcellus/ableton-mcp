"""Compatibility for clients using the original checkout and import path."""

import sys
from importlib.util import find_spec
from pathlib import Path

# Older editable installations map only MCP_Server. Keep these clients working
# until their environment has been resynchronized with the src layout.
if find_spec("ableton_mcp") is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ableton_mcp.transport.client import AbletonConnection, get_ableton_connection

__version__ = "0.1.0"
__all__ = ["AbletonConnection", "get_ableton_connection"]
