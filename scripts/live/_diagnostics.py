"""Guard and socket helpers for manually invoked Live diagnostics."""

import json
import os
import socket
from collections.abc import Callable, Iterable
from typing import Any


def require_opt_in(module_name: str) -> None:
    if module_name != "__main__" or os.environ.get("ABLETON_MCP_LIVE") != "1":
        raise SystemExit(
            "Live diagnostics are disabled. These scripts may edit the current set. "
            "Run as a script with ABLETON_MCP_LIVE=1 only with a disposable set."
        )


def address(module_name: str) -> tuple[str, int]:
    require_opt_in(module_name)
    from ableton_mcp.transport.environment import get_ableton_connection_details, running_in_wsl

    return get_ableton_connection_details(is_wsl=running_in_wsl())


def exchange(
    module_name: str,
    sock: socket.socket,
    command_type: str,
    params: dict[str, Any] | None = None,
    *,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Keep the full reply envelope for inspection by diagnostics."""
    require_opt_in(module_name)
    from ableton_mcp.transport.connection import AbletonConnection
    from ableton_mcp.transport.protocol import InvalidResponse, encode_command

    sock.sendall(encode_command(command_type, params))
    data = AbletonConnection(sock=sock).receive_full_response(sock, max_total_seconds=timeout)
    response = json.loads(data)
    if not isinstance(response, dict):
        raise InvalidResponse("Expected a JSON object from Ableton")
    return response


def send_command(
    module_name: str, command_type: str, params: dict[str, Any] | None = None
) -> dict[str, Any]:
    destination = address(module_name)
    from ableton_mcp.transport.protocol import TransportError

    print(f"Sending command: {command_type}")
    try:
        with socket.create_connection(destination, timeout=10.0) as sock:
            result = exchange(module_name, sock, command_type, params, timeout=60.0)
    except (OSError, ValueError, TransportError) as exc:
        print(f"Error sending command {command_type}: {exc}")
        return {"status": "error", "message": str(exc)}
    if result.get("status") != "success":
        print(f"Error from Live: {result.get('message', 'Invalid response')}")
    return result


def print_divider(title: str = "") -> None:
    print("\n" + "=" * 80)
    if title:
        print(title.center(80))
    print("=" * 80)


def run_checks(checks: Iterable[tuple[str, Callable[[], bool]]]) -> int:
    """Run independent checks and summarize their results."""
    results = {}
    for name, check in checks:
        print(f"\nRunning test for {name}...")
        try:
            results[name] = check()
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            print(f"❌ Invalid response: {exc}")
            results[name] = False

    print_divider("TEST SUMMARY")
    for name, result in results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{name}: {status}")

    if all(results.values()):
        print("\n✅ All tests passed successfully!")
        return 0
    print("\n⚠️ Some tests failed. See details above.")
    return 1
