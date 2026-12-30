"""Install packaged Python and Max files without importing the embedded Live API."""

import shutil
import sys
from collections.abc import Callable, Iterator
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

from ableton_mcp.cli.libraries import discover_libraries, script_version
from ableton_mcp.cli.restart import application_script_dirs, restart_live
from ableton_mcp.transport.environment import running_in_wsl

_HELPERS = {"Audio": "AbletonMCP_AudioCapture", "MIDI": "AbletonMCP_ProgramChange"}


def _candidate_dirs() -> Iterator[Path]:
    # Retain legacy script locations in addition to installed applications.
    if sys.platform == "darwin" or (sys.platform != "win32" and not running_in_wsl()):
        root = Path.home() / ("Music/Ableton" if sys.platform == "darwin" else ".config/ableton")
        for suffix in (" Suite", ""):
            for version in (12, 11, 10):
                yield root / f"Live {version}{suffix}" / "Resources/MIDI Remote Scripts"
    yield from application_script_dirs()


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
        with TemporaryDirectory(dir=destination.parent) as stage:
            temporary = Path(stage) / path.name
            shutil.copy2(path, temporary)
            temporary.replace(destination)
        print(f"Installed {destination}")


def _same_file(source: Path, destination: Path) -> bool:
    return (
        destination.is_file()
        and not destination.is_symlink()
        and source.stat().st_size == destination.stat().st_size
        and source.read_bytes() == destination.read_bytes()
    )


def _files(root: Path) -> set[Path]:
    return {
        file.relative_to(root)
        for file in root.rglob("*")
        if file.is_file()
        and "__pycache__" not in file.parts
        and file.suffix != ".pyc"
        and file.name != ".DS_Store"
    }


def _matches(source: Path, target: Path, helpers: list[tuple[Path, Path]]) -> bool:
    expected = _files(source)
    return (
        target.is_dir()
        and _files(target) == expected
        and all(_same_file(source / file, target / file) for file in expected)
        and all(_same_file(src, dest) for src, dest in helpers)
    )


def _backup(target: Path, helpers: list[tuple[Path, Path]]) -> Path | None:
    if not target.exists() and not any(dest.exists() for _, dest in helpers):
        return None
    # Outside Remote Scripts so Live cannot discover this as another control surface.
    backup = Path(mkdtemp(prefix="AbletonMCP-backup-", dir=target.parent.parent))
    if target.exists():
        shutil.copytree(target, backup / target.name, symlinks=True)
    (backup / "MaxForLive").mkdir()
    for src, dest in helpers:
        if dest.is_file():
            shutil.copy2(dest, backup / "MaxForLive" / src.name)
    print(f"Backup saved at {backup}")
    return backup


def _restore(backup: Path | None, target: Path, helpers: list[tuple[Path, Path]]) -> None:
    previous = backup / target.name if backup else None
    if previous and previous.is_dir():
        _copy_script(previous, target)
    else:
        shutil.rmtree(target)
    for src, dest in helpers:
        old = backup / "MaxForLive" / src.name if backup else None
        if old and old.is_file():
            shutil.copy2(old, dest)
        else:
            dest.unlink(missing_ok=True)


def _deploy(
    source: Path,
    scripts: Path,
    *,
    user_library: Path,
    force: bool,
    restart: bool,
    request_restart: Callable[[Path], None],
) -> None:
    """Only the selected installation and helper pairs can change."""
    target = scripts / "AbletonMCP"
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise RuntimeError("Refusing to replace a symlink or non-directory")
    helpers: list[tuple[Path, Path]] = _helper_files(source, user_library)
    if not user_library.is_dir():
        helpers = []
    if _matches(source, target, helpers):
        print("Installed files unchanged.")
        return
    if not force and (
        target.exists() or any(dst.exists() and not _same_file(src, dst) for src, dst in helpers)
    ):
        print(f"AbletonMCP or Max helpers already installed at {target}. Use --force to replace.")
        return
    scripts.mkdir(exist_ok=True)
    backup = _backup(target, helpers)
    _copy_script(source, target)
    try:
        _copy_helpers(user_library, helpers)
        if not _matches(source, target, helpers):
            raise RuntimeError("Installation verification failed")
    except (OSError, RuntimeError):
        _restore(backup, target, helpers)
        raise
    print(f"Verified Remote Script at {target}")
    if restart:
        request_restart(scripts)
    else:
        print("Save your work and restart Ableton Live to load the new script.")


def _choose_target(roots: list[Path], override: Path | None) -> Path:
    existing = [path for path in roots if (path / "AbletonMCP").exists()]
    if len(existing) > 1:
        print("Multiple AbletonMCP installations found. Check the active copy before restarting.")
    if override is not None:
        if not override.is_dir() and not (
            override.name == "Remote Scripts" and override.parent.is_dir()
        ):
            raise FileNotFoundError("Select an existing script directory with --ableton-path")
        return override
    if len(existing) > 1:
        raise RuntimeError(
            "Multiple installations. Select one with --ableton-path or --user-library."
        )
    if not roots:
        raise FileNotFoundError("Specify an existing User Library or script directory")
    return (existing or roots)[0]


def plan_installation(
    *,
    ableton_path: str | None = None,
    user_library: str | None = None,
    list_targets: bool = False,
    dry_run: bool = False,
) -> tuple[Path, Path] | None:
    libraries = discover_libraries()
    library = Path(user_library).expanduser().resolve() if user_library else None
    if library and not library.is_dir():
        raise FileNotFoundError("Specify an existing --user-library directory")
    if library:
        libraries.insert(0, library)
    roots = [lib / "Remote Scripts" for lib in libraries]
    roots.extend(path.resolve() for path in _candidate_dirs() if path.is_dir())
    selected = library / "Remote Scripts" if library else None
    if ableton_path:
        selected = Path(ableton_path).expanduser().resolve()
        roots.append(selected)
    roots = list(dict.fromkeys(roots))
    print(f"Packaged Remote Script version {script_version(remote_script_source())}")
    for root in roots:
        print(f"{root} (installed version {script_version(root / 'AbletonMCP')})")
    if list_targets:
        if sum((root / "AbletonMCP").exists() for root in roots) > 1:
            print("Multiple AbletonMCP installations found.")
        return None
    scripts = _choose_target(roots, selected)
    if not library:
        library = (
            scripts.parent
            if scripts.name == "Remote Scripts"
            else next(iter(libraries), Path.home() / "Music/Ableton/User Library")
        )
    print(f"Selected script root {scripts} and User Library {library}")
    if dry_run:
        for _, path in helper_paths(library):
            print(f"Max helper {path} ({'present' if path.is_file() else 'missing'})")
        return None
    return scripts, library


def install_remote_script(
    ableton_path: str | None = None,
    force: bool = False,
    *,
    restart: bool = False,
    user_library: str | None = None,
    list_targets: bool = False,
    dry_run: bool = False,
) -> None:
    plan = plan_installation(
        ableton_path=ableton_path,
        user_library=user_library,
        list_targets=list_targets,
        dry_run=dry_run,
    )
    if plan is None:
        return
    scripts, library = plan
    _deploy(
        remote_script_source(),
        scripts,
        user_library=library,
        force=force,
        restart=restart,
        request_restart=restart_live,
    )
