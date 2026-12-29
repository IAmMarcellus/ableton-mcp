"""Optional graceful restart, scoped to the installation the user selected."""

import subprocess
import sys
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


def _restart_mac(directory: Path) -> None:
    app = next(
        (part for part in directory.parents if part.match("Ableton Live *.app")),
        None,
    )
    if app is None:
        raise RuntimeError("Could not identify the Live application")
    subprocess.run(["osascript", "-e", _MAC_QUIT, str(app)], check=True, timeout=65)
    subprocess.run(["open", str(app)], check=True, timeout=10)


def _restart_windows(directory: Path) -> None:
    matches = list((directory.parent.parent / "Program").glob("Ableton Live *.exe"))
    if len(matches) != 1:
        raise RuntimeError("Could not identify the Live executable")
    exe = str(matches[0])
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
            _restart_mac(directory.resolve())
        elif sys.platform == "win32" or running_in_wsl():
            _restart_windows(directory.resolve())
        else:
            raise RuntimeError("Automatic restart is unavailable on this platform")
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(f"Restart stopped. {exc}. Save your work and restart Live manually.")
