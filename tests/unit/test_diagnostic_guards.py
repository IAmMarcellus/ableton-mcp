"""Inspect manual Live diagnostics without importing or executing them."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LIVE = ROOT / "scripts" / "live"
DIAGNOSTICS = (
    "arrangement_note",
    "audio_effects",
    "browser_device",
    "note_management",
    "precise_eq",
    "remote_script",
    "return_track",
    "send_control",
    "volume_control",
)


def _parse(name: str) -> ast.Module:
    path = LIVE / f"{name}.py"
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def test_live_diagnostics_are_outside_pytest_collection() -> None:
    assert {p.stem for p in LIVE.glob("*.py") if not p.name.startswith("_")} == set(DIAGNOSTICS)
    for name in DIAGNOSTICS:
        legacy = "test_remote_script.py" if name == "remote_script" else f"{name}_test.py"
        assert not list((ROOT / "tests").rglob(legacy))


@pytest.mark.parametrize("name", DIAGNOSTICS)
def test_entry_points_require_opt_in_before_running(name: str) -> None:
    module = _parse(name)
    guard = module.body[-1]
    assert isinstance(guard, ast.If) and not guard.orelse
    assert ast.unparse(guard.test) == "__name__ == '__main__'"
    assert [ast.unparse(stmt) for stmt in guard.body] == [
        "live.require_opt_in(__name__)",
        "raise SystemExit(main())",
    ]


@pytest.mark.parametrize("name", (*DIAGNOSTICS, "_diagnostics"))
def test_no_import_time_calls(name: str) -> None:
    module = _parse(name)
    for node in module.body:
        if isinstance(node, ast.FunctionDef):
            # Defaults and decorators run at import time, function bodies do not.
            node.body = []
        elif isinstance(node, ast.If) and ast.unparse(node.test) == "__name__ == '__main__'":
            continue
        assert not any(isinstance(item, ast.Call) for item in ast.walk(node)), ast.unparse(node)


def test_live_address_requires_both_script_execution_and_explicit_opt_in() -> None:
    functions = {
        node.name: node for node in _parse("_diagnostics").body if isinstance(node, ast.FunctionDef)
    }
    check = functions["require_opt_in"].body[-1]
    assert isinstance(check, ast.If)
    assert ast.unparse(check.test) == (
        "module_name != '__main__' or os.environ.get('ABLETON_MCP_LIVE') != '1'"
    )
    assert isinstance(check.body[0], ast.Raise)
    assert ast.unparse(functions["address"].body[0]) == "require_opt_in(module_name)"
    assert ast.unparse(functions["exchange"].body[1]) == "require_opt_in(module_name)"


@pytest.mark.parametrize("name", (*DIAGNOSTICS, "_diagnostics"))
def test_socket_calls_follow_the_guarded_address_lookup(name: str) -> None:
    """The script identity must reach the guard even when a helper is called directly."""
    lookup = "address(module_name)" if name == "_diagnostics" else "live.address(__name__)"
    for func in _parse(name).body:
        if not isinstance(func, ast.FunctionDef):
            continue
        calls = [node for node in ast.walk(func) if isinstance(node, ast.Call)]
        for call in calls:
            target = ast.unparse(call.func)
            if target in {"live.send_command", "live.address", "live.exchange"}:
                assert ast.unparse(call.args[0]) == "__name__"
            if target in {"socket.create_connection", "socket.socket", "socket.connect"}:
                assert any(
                    ast.unparse(other) == lookup and other.lineno < call.lineno for other in calls
                ), func.name


def test_offline_guard_blocks_datagrams_even_during_collection():
    import socket

    # A closed socket guarantees that a broken guard cannot transmit a datagram.
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.close()
    with pytest.raises(RuntimeError, match="Network access is disabled"):
        sock.sendto(b"", ("127.0.0.1", 0))
