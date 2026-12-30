"""Only parse arguments and inspect package resources. Never install or start Live."""

import os
import sys
import types
from pathlib import Path

import pytest

from ableton_mcp.cli import app
from ableton_mcp.cli.installer import helper_paths, remote_script_source


def test_live_restart_requires_a_separate_flag() -> None:
    assert not app.parse_args(["install"]).restart
    assert not app.parse_args(["install", "--force"]).restart
    assert app.parse_args(["install", "--restart"]).restart


def test_helper_destinations_are_in_the_user_library(tmp_path: Path) -> None:
    targets = dict(helper_paths(tmp_path))
    presets = tmp_path / "Presets"
    for ext in ("amxd", "js"):
        audio = f"AbletonMCP_AudioCapture.{ext}"
        midi = f"AbletonMCP_ProgramChange.{ext}"
        assert targets[audio] == presets / "Audio Effects/Max Audio Effect/AbletonMCP" / audio
        assert targets[midi] == presets / "MIDI Effects/Max MIDI Effect/AbletonMCP" / midi


def test_remote_script_resources_can_be_found_without_live(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(sys.modules, "AbletonMCP_Remote_Script", raising=False)
    root = remote_script_source()
    assert "AbletonMCP_Remote_Script" not in sys.modules
    assert (root / "__init__.py").is_file()
    for name, _ in helper_paths(Path("unused")):
        assert (root / "MaxForLive" / name).is_file()


def test_server_configuration_writes_nothing_to_stdout(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in ("MCP_HOST", "MCP_PORT", "ABLETON_MCP_POOL_SIZE", "ABLETON_MCP_POOL_TIMEOUT"):
        monkeypatch.delenv(name, raising=False)
    args = app.parse_args(["server", "--pool-size", "2", "--pool-timeout", "3.5"])
    app._configure_server(args)
    assert os.environ["ABLETON_MCP_POOL_SIZE"] == "2"
    assert os.environ["ABLETON_MCP_POOL_TIMEOUT"] == "3.5"
    assert capsys.readouterr().out == ""


def test_info_lists_the_catalog_and_discovery_tool_without_a_server(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    catalog = types.ModuleType("ableton_mcp.contracts.catalog")
    monkeypatch.setattr(
        catalog,
        "tool_contract_catalog",
        lambda: {"tools": [{"name": "session_control"}]},
        raising=False,
    )
    monkeypatch.setitem(sys.modules, catalog.__name__, catalog)
    monkeypatch.setitem(sys.modules, "ableton_mcp.server.app", None)
    monkeypatch.setattr(sys, "argv", ["ableton-mcp", "info"])
    app.main()
    output = capsys.readouterr().out
    assert "session_control" in output
    assert "tool_contracts" in output
    assert "http://" not in output


def test_staged_copy_replaces_only_the_sandbox_destination(tmp_path):
    from ableton_mcp.cli.installer import _copy_script

    src = tmp_path / "source"
    src.mkdir()
    (src / "__init__.py").write_text("new")
    target = tmp_path / "destination"
    target.mkdir()
    (target / "retired").touch()
    _copy_script(src, target)
    assert (target / "__init__.py").read_text() == "new"
    assert not (target / "retired").exists()


def test_restart_stops_after_cancelled_quit(monkeypatch):
    from unittest.mock import Mock

    from ableton_mcp.cli import restart

    run = Mock(side_effect=restart.subprocess.TimeoutExpired("quit", 65))
    monkeypatch.setattr(restart.subprocess, "run", run)
    monkeypatch.setattr(restart.sys, "platform", "darwin")
    restart.restart_live(
        Path("/example/Ableton Live 12 Suite.app/Contents/App-Resources/MIDI Remote Scripts")
    )
    run.assert_called_once()
    assert run.call_args.args[0][0] == "osascript"
