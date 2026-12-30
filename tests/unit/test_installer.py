"""Exercise deployment policy only with disposable files and fake process control."""

from dataclasses import dataclass
from pathlib import Path
from unittest.mock import Mock

import pytest

from ableton_mcp.cli import app, installer


@dataclass
class Sandbox:
    source: Path
    scripts: Path
    library: Path
    restart: Mock

    @property
    def target(self) -> Path:
        return self.scripts / "AbletonMCP"

    def deploy(self, *args: str) -> None:
        parsed = app.parse_args(["install", *args])
        installer._deploy(
            self.source,
            self.scripts,
            user_library=self.library,
            force=parsed.force,
            restart=parsed.restart,
            request_restart=self.restart,
        )

    def existing_copy(self) -> None:
        self.target.mkdir()
        (self.target / "retired.py").touch()

    def assert_original(self) -> None:
        assert list(self.target.iterdir()) == [self.target / "retired.py"]
        self.restart.assert_not_called()

    def assert_copied(self) -> None:
        assert (self.target / "__init__.py").read_text() == "# untouched source\n"
        assert not (self.target / "retired.py").exists()
        for name, destination in installer.helper_paths(self.library):
            assert destination.read_text() == name
            assert (self.target / "MaxForLive" / name).read_text() == name


@pytest.fixture
def sandbox(tmp_path: Path) -> Sandbox:
    source = tmp_path / "package"
    (source / "MaxForLive").mkdir(parents=True)
    (source / "__init__.py").write_text("# untouched source\n")
    for name, _ in installer.helper_paths(tmp_path):
        (source / "MaxForLive" / name).write_text(name)
    scripts = tmp_path / "MIDI Remote Scripts"
    scripts.mkdir()
    library = tmp_path / "User Library"
    library.mkdir()
    return Sandbox(source, scripts, library, Mock())


@pytest.mark.parametrize("flag", ["--r", "--rest", "--f"])
def test_replacement_and_restart_require_the_full_option(flag: str) -> None:
    with pytest.raises(SystemExit) as error:
        app.parse_args(["install", flag])
    assert error.value.code == 2


@pytest.mark.parametrize("force", [False, True])
@pytest.mark.parametrize("restart", [False, True])
def test_restart_only_after_successful_copy(sandbox, force, restart):
    flags = []
    if force:
        sandbox.existing_copy()
        flags.append("--force")
    if restart:
        flags.append("--restart")

    def on_restart(directory: Path) -> None:
        assert directory == sandbox.scripts
        sandbox.assert_copied()

    sandbox.restart.side_effect = on_restart
    sandbox.deploy(*flags)
    sandbox.assert_copied()
    assert sandbox.restart.call_count == int(restart)


@pytest.mark.parametrize("flags", [(), ("--restart",)])
def test_existing_installation_requires_force(sandbox, flags):
    sandbox.existing_copy()
    sandbox.deploy(*flags)
    sandbox.assert_original()
    assert not list(sandbox.library.iterdir())


def test_incomplete_package_preserves_existing_installation(sandbox):
    sandbox.existing_copy()
    (sandbox.source / "MaxForLive" / "AbletonMCP_ProgramChange.js").unlink()
    with pytest.raises(FileNotFoundError, match="Missing packaged Max helper"):
        sandbox.deploy("--force", "--restart")
    sandbox.assert_original()
    assert not list(sandbox.library.iterdir())


def test_missing_library_skips_helper_copy_and_warns(sandbox, capsys):
    sandbox.library.rmdir()
    sandbox.deploy()
    assert not sandbox.library.exists()
    assert (sandbox.target / "__init__.py").exists()
    assert "User Library not found" in capsys.readouterr().out
    sandbox.restart.assert_not_called()


@pytest.mark.parametrize("kind", ["file", "link"])
def test_forced_copy_refuses_unexpected_targets(tmp_path, sandbox, kind):
    other = tmp_path / "unrelated"
    other.mkdir()
    if kind == "file":
        sandbox.target.touch()
    else:
        sandbox.target.symlink_to(other, target_is_directory=True)
    with pytest.raises(RuntimeError, match="Refusing to replace"):
        sandbox.deploy("--force", "--restart")
    sandbox.restart.assert_not_called()
    assert not list(other.iterdir())
    assert sandbox.target.exists()


def test_failed_swap_restores_previous_script(sandbox, monkeypatch):
    sandbox.existing_copy()
    rename = Path.rename

    def fail_replacement(source, destination):
        if source.name == "new" and destination == sandbox.target:
            raise PermissionError("swap refused")
        return rename(source, destination)

    monkeypatch.setattr(Path, "rename", fail_replacement)
    with pytest.raises(PermissionError, match="swap refused"):
        sandbox.deploy("--force", "--restart")
    sandbox.assert_original()
    assert not list(sandbox.library.iterdir())


def test_unexpected_helper_link_is_refused_before_replacement(tmp_path, sandbox):
    sandbox.existing_copy()
    _, destination = list(installer.helper_paths(sandbox.library))[-1]
    destination.parent.mkdir(parents=True)
    unrelated = tmp_path / "unrelated"
    unrelated.write_text("unrelated")
    destination.symlink_to(unrelated)
    with pytest.raises(RuntimeError, match="Refusing to replace"):
        sandbox.deploy("--force", "--restart")
    assert unrelated.read_text() == "unrelated"
    sandbox.assert_original()


def test_discovery_preserves_script_directory_priority(tmp_path, monkeypatch):
    first = tmp_path / "missing"
    second = tmp_path / "Live 12 Suite" / "Resources" / "MIDI Remote Scripts"
    third = tmp_path / "Live 11 Suite" / "Resources" / "MIDI Remote Scripts"
    second.mkdir(parents=True)
    third.mkdir(parents=True)
    monkeypatch.setattr(installer, "_candidate_dirs", lambda: iter((first, second, third)))
    assert installer.find_ableton_script_path() == str(second)


def test_relocated_library_detection_ignores_malformed_config(tmp_path, monkeypatch):
    base = tmp_path / ".config" / "ableton"
    new_cfg = base / "Live 12.2" / "Library.cfg"
    new_cfg.parent.mkdir(parents=True)
    new_cfg.write_text("<broken/>")
    cfg = base / "Live 12.1" / "Preferences" / "Library.cfg"
    cfg.parent.mkdir(parents=True)
    chosen = tmp_path / "Custom Library"
    chosen.mkdir()
    cfg.write_text(
        f'<Ableton><UserLibrary><LibraryProject><ProjectPath Value="{tmp_path}"/><ProjectName Value="{chosen.name}"/></LibraryProject></UserLibrary></Ableton>'
    )
    monkeypatch.setattr(installer.sys, "platform", "linux")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert installer.discover_libraries() == [chosen]


def test_dry_run_listing_and_duplicate_detection(sandbox, monkeypatch, capsys):
    first = sandbox.library / "Remote Scripts"
    monkeypatch.setattr(installer, "discover_libraries", lambda: [sandbox.library])
    monkeypatch.setattr(installer, "_candidate_dirs", lambda: iter([sandbox.scripts]))
    monkeypatch.setattr(installer, "remote_script_source", lambda: sandbox.source)
    (sandbox.source / "version.py").write_text('SCRIPT_VERSION = "2.0.0"')
    installer.plan_installation(list_targets=True)
    installer.plan_installation(dry_run=True)
    assert not first.exists()
    report = capsys.readouterr().out
    assert "2.0.0" in report and str(first) in report
    sandbox.existing_copy()
    (first / "AbletonMCP").mkdir(parents=True)
    with pytest.raises(RuntimeError, match="Multiple"):
        installer.plan_installation()
    assert installer.plan_installation(ableton_path=str(first)) == (first, sandbox.library)


def test_backup_verification_and_idempotent_deploy(sandbox, capsys):
    sandbox.existing_copy()
    _, helper = next(installer.helper_paths(sandbox.library))
    helper.parent.mkdir(parents=True)
    helper.write_text("old helper")
    sandbox.deploy("--force")
    sandbox.assert_copied()
    backup = next(sandbox.scripts.parent.glob("AbletonMCP-backup-*"))
    assert (backup / "AbletonMCP" / "retired.py").is_file()
    assert (backup / "MaxForLive" / helper.name).read_text() == "old helper"
    sandbox.deploy("--force")
    assert "unchanged" in capsys.readouterr().out
    assert len(list(sandbox.scripts.parent.glob("AbletonMCP-backup-*"))) == 1


def test_failed_verification_restores_script_and_helpers(sandbox, monkeypatch):
    sandbox.existing_copy()
    _, helper = next(installer.helper_paths(sandbox.library))
    helper.parent.mkdir(parents=True)
    helper.write_text("old helper")
    copy = installer._copy_helpers

    def corrupt(library, pairs):
        copy(library, pairs)
        helper.write_text("truncated")

    monkeypatch.setattr(installer, "_copy_helpers", corrupt)
    with pytest.raises(RuntimeError, match="verification"):
        sandbox.deploy("--force", "--restart")
    sandbox.assert_original()
    assert helper.read_text() == "old helper"
    assert all(not p.exists() for _, p in list(installer.helper_paths(sandbox.library))[1:])
