"""Check both independent runtimes without probing a network interface."""

import pytest

from ableton_mcp.transport import environment
from AbletonMCP_Remote_Script import utils


@pytest.mark.parametrize(
    ("configured", "expected"),
    [
        (None, "localhost"),
        ("172.25.64.1", "172.25.64.1"),
        ("0.0.0.0", "localhost"),
        ("::", "localhost"),
        ("example.invalid", "localhost"),
        ("8.8.8.8", "localhost"),
        ("169.254.1.1", "localhost"),
    ],
)
def test_wsl_endpoint_is_explicit_and_private(monkeypatch, configured, expected):
    monkeypatch.setattr(utils.platform, "system", lambda: "Windows")
    if configured is None:
        monkeypatch.delenv("ABLETON_MCP_WSL_HOST", raising=False)
    else:
        monkeypatch.setenv("ABLETON_MCP_WSL_HOST", configured)
    assert utils.get_ableton_connection_details() == (expected, 9877)
    assert environment.get_ableton_connection_details(is_wsl=True) == (expected, 9877)


def test_native_clients_use_loopback(monkeypatch):
    monkeypatch.setenv("ABLETON_MCP_WSL_HOST", "172.25.64.1")
    monkeypatch.setattr(utils.platform, "system", lambda: "Darwin")
    assert utils.get_ableton_connection_details(9999) == ("localhost", 9999)
    assert environment.get_ableton_connection_details(9999) == ("localhost", 9999)
