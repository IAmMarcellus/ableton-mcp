"""Install packaged Python and Max files without importing the embedded Live API."""

import os
import shutil
import sys
from collections.abc import Callable, Iterator
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

from ableton_mcp.cli.restart import restart_live
from ableton_mcp.transport.environment import running_in_wsl

_HELPERS = {"Audio": "AbletonMCP_AudioCapture", "MIDI": "AbletonMCP_ProgramChange"}


def _candidate_dirs() -> Iterator[Path]:
    editions = [f"Live {version}{suffix}" for suffix in (" Suite", "") for version in (12, 11, 10)]
    if running_in_wsl():
        roots = [
            Path("/mnt/c") / name / "Ableton"
            for name in ("ProgramData", "Program Files", "Program Files (x86)")
        ]
    elif sys.platform == "win32":
        roots = [
            Path(os.getenv("PROGRAMDATA", r"C:\ProgramData")) / "Ableton",
            Path(os.getenv("PROGRAMFILES", r"C:\Program Files")) / "Ableton",
            Path(os.getenv("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Ableton",
        ]
    elif sys.platform == "darwin":
        roots = [Path.home() / "Music/Ableton"]
    else:
        roots = [Path.home() / ".config/ableton"]
    for root in roots:
        for edition in editions:
            yield root / edition / "Resources/MIDI Remote Scripts"
    if sys.platform == "darwin":
        for edition in editions:
            yield (
                Path("/Applications")
                / f"Ableton {edition}.app"
                / "Contents/App-Resources/MIDI Remote Scripts"
            )


def find_ableton_script_path() -> str | None:
    return next((str(path) for path in _candidate_dirs() if path.is_dir()), None)


def remote_script_source() -> Path:
    # find_spec on a top-level package locates the installed sources without
    # evaluating __init__.py, which requires Live's embedded Python modules.
    spec = find_spec("AbletonMCP_Remote_Script")
    if spec is None or not spec.origin:
        raise FileNotFoundError("Remote Script package is missing")
    return Path(spec.origin).parent


def helper_paths(user_library: Path) -> Iterator[tuple[str, Path]]:
    """Both devices have a JavaScript companion in the same preset folder."""
    for category, stem in _HELPERS.items():
        folder = (
            user_library
            / "Presets"
            / f"{category} Effects"
            / f"Max {category} Effect"
            / "AbletonMCP"
        )
        for ext in (".amxd", ".js"):
            yield stem + ext, folder / (stem + ext)


def _copy_script(source: Path, target: Path) -> None:
    """Prepare the complete replacement before moving the old script aside."""
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise RuntimeError("Refusing to replace a symlink or non-directory")
    with TemporaryDirectory(dir=target.parent) as temp:
        staged, previous = Path(temp) / "new", Path(temp) / "old"
        shutil.copytree(
            source, staged, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")
        )
        if target.exists():
            target.rename(previous)
        try:
            staged.rename(target)
        except OSError:
            if previous.exists():
                previous.rename(target)
            raise


def _helper_files(source: Path, library: Path) -> list[tuple[Path, Path]]:
    """Validate both helper pairs before replacing any files."""
    helpers = [(source / "MaxForLive" / name, path) for name, path in helper_paths(library)]
    for path, destination in helpers:
        if not path.is_file():
            raise FileNotFoundError(f"Missing packaged Max helper {path.name}")
        if destination.is_symlink() or (destination.exists() and not destination.is_file()):
            raise RuntimeError(f"Refusing to replace unexpected Max helper target {destination}")
    return helpers


def _copy_helpers(library: Path, helpers: list[tuple[Path, Path]]) -> None:
    if not library.is_dir():
        print("Ableton User Library not found. Max helper auto-load may not work.")
        return
    for path, destination in helpers:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        print(f"Installed {destination}")


def _deploy(
    source: Path,
    scripts: Path,
    *,
    user_library: Path,
    force: bool,
    restart: bool,
    request_restart: Callable[[Path], None],
) -> None:
    """Use only the supplied paths and restart callback. Discovery belongs to the CLI."""
    target = scripts / "AbletonMCP"
    if target.exists() and not force:
        print(f"Remote Script already installed at {target}. Use --force to replace it.")
        return

    helpers = _helper_files(source, user_library)
    _copy_script(source, target)
    print(f"Installed Remote Script to {target}")
    _copy_helpers(user_library, helpers)

    if restart:
        request_restart(scripts)
    else:
        print("Save your work and restart Ableton Live to load the new script.")


def install_remote_script(
    ableton_path: str | None = None, force: bool = False, *, restart: bool = False
) -> None:
    base = ableton_path or find_ableton_script_path()
    if not base or not Path(base).is_dir():
        raise FileNotFoundError("Specify the MIDI Remote Scripts directory with --ableton-path")
    _deploy(
        remote_script_source(),
        Path(base),
        user_library=Path.home() / "Music/Ableton/User Library",
        force=force,
        restart=restart,
        request_restart=restart_live,
    )
