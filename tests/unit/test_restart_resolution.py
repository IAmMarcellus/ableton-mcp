"""Restart selection is separate from the script destination. No Live processes run."""

from unittest.mock import Mock

import pytest

from ableton_mcp.cli import restart


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    run = Mock()
    monkeypatch.setattr(restart.subprocess, "run", run)
    monkeypatch.setattr(restart, "running_in_wsl", lambda: False)
    monkeypatch.setattr(restart, "_application_roots", lambda: [tmp_path, tmp_path])
    scripts = tmp_path / "Custom Library/Remote Scripts"
    scripts.mkdir(parents=True)
    return scripts, run


def test_library_install_finds_unique_mac_bundle(sandbox, monkeypatch, tmp_path):
    scripts, run = sandbox
    monkeypatch.setattr(restart.sys, "platform", "darwin")
    bundle = tmp_path / "Ableton Live 12 Standard.app"
    (bundle / "Contents/App-Resources/MIDI Remote Scripts").mkdir(parents=True)
    restart.restart_live(scripts)
    assert run.call_count == 2
    assert run.call_args.args[0] == ["open", str(bundle.resolve())]


def test_library_install_finds_unique_windows_program(sandbox, monkeypatch, tmp_path):
    scripts, run = sandbox
    monkeypatch.setattr(restart.sys, "platform", "win32")
    exe = tmp_path / "Live 12 Lite/Program/Ableton Live 12 Lite.exe"
    exe.parent.mkdir(parents=True)
    exe.touch()
    restart.restart_live(scripts)
    run.assert_called_once()
    assert run.call_args.kwargs["input"] == str(exe.resolve()) + "\n"


@pytest.mark.parametrize("platform", ["darwin", "win32"])
def test_missing_or_ambiguous_application_requires_manual_restart(
    sandbox, monkeypatch, tmp_path, platform, capsys
):
    scripts, run = sandbox
    monkeypatch.setattr(restart.sys, "platform", platform)
    restart.restart_live(scripts)
    run.assert_not_called()
    assert "restart Live manually" in capsys.readouterr().out
    for version in (11, 12):
        if platform == "darwin":
            base = tmp_path / f"Ableton Live {version} Suite.app/Contents/App-Resources"
        else:
            app = tmp_path / f"Live {version} Suite"
            (app / "Program").mkdir(parents=True)
            (app / f"Program/Ableton Live {version} Suite.exe").touch()
            base = app / "Resources"
        selected = base / "MIDI Remote Scripts"
        selected.mkdir(parents=True)
    restart.restart_live(scripts)
    run.assert_not_called()
    assert "restart Live manually" in capsys.readouterr().out
    restart.restart_live(selected)
    assert run.called
    assert "Live 12 Suite" in str(run.call_args)


def test_library_install_in_wsl_converts_the_discovered_executable(sandbox, monkeypatch, tmp_path):
    scripts, run = sandbox
    monkeypatch.setattr(restart.sys, "platform", "linux")
    monkeypatch.setattr(restart, "running_in_wsl", lambda: True)
    exe = tmp_path / "Live 12/Program/Ableton Live 12.exe"
    exe.parent.mkdir(parents=True)
    exe.touch()
    windows_path = r"C:\Ableton\Live 12\Program\Ableton Live 12.exe"
    convert = Mock(return_value=windows_path + "\n")
    monkeypatch.setattr(restart.subprocess, "check_output", convert)
    restart.restart_live(scripts)
    convert.assert_called_once_with(["wslpath", "-w", str(exe.resolve())], text=True, timeout=5)
    assert run.call_args.kwargs["input"] == windows_path + "\n"
