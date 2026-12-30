"""Locate user preferences and relocated libraries without importing Live."""

import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _preferences() -> list[Path]:
    home = Path.home()
    if sys.platform == "darwin":
        roots = [home / "Library/Preferences/Ableton"]
    elif sys.platform == "win32":
        roots = [Path(os.environ.get("APPDATA", home / "AppData/Roaming")) / "Ableton"]
    else:
        roots = [home / ".config/ableton", home / ".local/share/Ableton"]
    return sorted(
        (d for root in roots for d in root.glob("Live *") if d.is_dir()),
        key=lambda d: tuple(map(int, re.findall(r"\d+", d.name))),
        reverse=True,
    )


def _configured_library(config: Path) -> Path | None:
    try:
        if not config.is_file() or config.stat().st_size > 4 * 1024 * 1024:
            return None
        root = ET.parse(config)
        for block in root.findall(".//UserLibrary"):
            parent = block.find(".//ProjectPath")
            name = block.find(".//ProjectName")
            if parent is None:
                continue
            path = Path(parent.get("Value", "")).expanduser()
            if name is not None:
                path /= name.get("Value", "")
            if path.is_absolute() and path.is_dir():
                return path
    except (OSError, RuntimeError, ET.ParseError, ValueError):
        pass
    return None


def discover_libraries() -> list[Path]:
    """Prefer the newest Live library settings, then existing platform defaults."""
    configured = [
        path
        for base in _preferences()
        for name in ("Library.cfg", "Preferences/Library.cfg")
        if (path := _configured_library(base / name)) is not None
    ]
    for folder in ("Music", "Documents"):
        default = Path.home() / folder / "Ableton/User Library"
        if default.is_dir():
            configured.append(default)
    return list(dict.fromkeys(p.resolve() for p in configured))


def script_version(path: Path) -> str:
    """Compare deployed copies without executing any of their Python code."""
    if not path.exists():
        return "absent"
    metadata = path / "version.py"
    if metadata.is_file():
        with metadata.open(encoding="utf8", errors="replace") as stream:
            match = re.search(
                r"""^SCRIPT_VERSION\s*=\s*["']([\w.+-]+)["']""", stream.read(4096), re.MULTILINE
            )
        if match:
            return match[1]
    return "legacy/unknown"
