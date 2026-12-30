"""Optional graceful restart, scoped to the installation the user selected."""

import os
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

from ableton_mcp.transport.environment import running_in_wsl

_MAC_QUIT = """
on run argv
    set appPath to item 1 of argv
    if application appPath is running then
        tell application appPath to quit
        repeat while application appPath is running
            delay 0.5
        end repeat
    end if
end run
"""

_WINDOWS_RESTART = """
$ErrorActionPreference = "Stop"
$exe = [Console]::ReadLine()
$apps = @(Get-Process | Where-Object { $_.Path -eq $exe })
foreach ($app in $apps) {
    if (-not $app.CloseMainWindow() -or -not $app.WaitForExit(60000)) {
        throw "Live is still running"
    }
}
Start-Process -FilePath $exe
"""


def _application_roots() -> list[Path]:
    if sys.platform == "darwin":
        return [Path("/Applications"), Path.home() / "Applications"]
    if running_in_wsl():
        return [
            Path("/mnt/c") / name / "Ableton"
            for name in ("ProgramData", "Program Files", "Program Files (x86)")
        ]
    if sys.platform == "win32":
        return [
            Path(os.getenv("PROGRAMDATA", r"C:\ProgramData")) / "Ableton",
            Path(os.getenv("PROGRAMFILES", r"C:\Program Files")) / "Ableton",
            Path(os.getenv("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Ableton",
        ]
    return []


def _applications() -> Iterator[Path]:
    pattern = "Ableton Live [0-9]*.app" if sys.platform == "darwin" else "Live [0-9]*"
    for root in _application_roots():
        yield from sorted(
            (path for path in root.glob(pattern) if path.is_dir()),
            key=lambda path: tuple(map(int, re.findall(r"\d+", path.name))),
            reverse=True,
        )


def application_script_dirs() -> Iterator[Path]:
    resources = "Contents/App-Resources" if sys.platform == "darwin" else "Resources"
    for app in _applications():
        yield app / resources / "MIDI Remote Scripts"


def _restart_target(directory: Path) -> Path:
    """Honor a selected application. Library scripts can be shared by several editions."""
    mac = sys.platform == "darwin"
    if directory.name == "Remote Scripts":
        apps = list(_applications())
    elif mac:
        apps = [part for part in directory.parents if part.match("Ableton Live *.app")]
    else:
        apps = [directory.parent.parent]
    matches = (
        {app.resolve() for app in apps}
        if mac
        else {
            exe.resolve()
            for app in apps
            for exe in (app / "Program").glob("Ableton Live *.exe")
            if exe.is_file()
        }
    )
    if len(matches) != 1:
        raise RuntimeError("Could not identify a single Live application")
    return matches.pop()


def _restart_mac(app: Path) -> None:
    subprocess.run(["osascript", "-e", _MAC_QUIT, str(app)], check=True, timeout=65)
    subprocess.run(["open", str(app)], check=True, timeout=10)


def _restart_windows(program: Path) -> None:
    exe = str(program)
    if running_in_wsl():
        exe = subprocess.check_output(["wslpath", "-w", exe], text=True, timeout=5).strip()
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _WINDOWS_RESTART],
        input=exe + "\n",
        text=True,
        check=True,
        timeout=65,
    )


def restart_live(directory: Path) -> None:
    """Leave all save prompts to the user. Never force a running session to close."""
    try:
        if sys.platform == "darwin":
            _restart_mac(_restart_target(directory.resolve()))
        elif sys.platform == "win32" or running_in_wsl():
            _restart_windows(_restart_target(directory.resolve()))
        else:
            raise RuntimeError("Automatic restart is unavailable on this platform")
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(f"Restart stopped. {exc}. Save your work and restart Live manually.")
