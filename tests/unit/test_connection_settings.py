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


@pytest.mark.parametrize(
    ("host", "port", "expected"),
    [
        ("127.0.0.1", "4567", ("127.0.0.1", 4567)),
        ("192.168.0.1", "7654", ("localhost", 7654)),
        ("0.0.0.0", "0", ("localhost", 9877)),
        ("8.8.8.8", "65536", ("localhost", 9877)),
        ("example.invalid", "invalid", ("localhost", 9877)),
    ],
)
def test_explicit_loopback_and_bounded_port(monkeypatch, host, port, expected):
    monkeypatch.setenv("ABLETON_MCP_HOST", host)
    monkeypatch.setenv("ABLETON_MCP_PORT", port)
    monkeypatch.setattr(utils.platform, "system", lambda: "Darwin")
    assert utils.get_ableton_connection_details() == expected
    assert environment.get_ableton_connection_details() == expected
