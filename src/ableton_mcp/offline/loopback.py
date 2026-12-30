"""Bounded macOS loopback capture. Never change Live's routing or playback."""

import asyncio
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import wave
from collections.abc import Generator
from contextlib import contextmanager, suppress
from contextvars import Context, ContextVar
from dataclasses import dataclass
from pathlib import Path
from subprocess import Popen

from ableton_mcp.offline.validation import Params, number, text

_VIRTUAL = re.compile(r"\b(BlackHole|Loopback|Soundflower|VB[- ]?Cable)\b", re.IGNORECASE)
_DEVICE = re.compile(r"\[(\d+)\]\s+(.+)$")
_OWNED: dict[Path, tempfile.TemporaryDirectory[str]] = {}
_LOCK = threading.Lock()
_MAX_CAPTURES = 16
_HANDOFF_SECONDS = 60


@dataclass
class _Capture:
    cancelled: bool = False
    process: Popen[str] | None = None
    path: Path | None = None
    folder: tempfile.TemporaryDirectory[str] | None = None


_ACTIVE: ContextVar[_Capture | None] = ContextVar("loopback_capture", default=None)


def _discard(capture: _Capture) -> None:
    # A late cancellation or timer must never release a different recording,
    # even if a temporary directory name was reused after explicit release.
    with _LOCK:
        path = capture.path
        if path is not None and capture.folder is not None and _OWNED.get(path) is capture.folder:
            _OWNED.pop(path).cleanup()


@contextmanager
def cancellation_scope(*, temporary: bool = False) -> Generator[None, None, None]:
    """asyncio.to_thread propagates context but cannot stop a running subprocess."""
    capture = _Capture()
    token = _ACTIVE.set(capture)
    try:
        yield
        if temporary and capture.path is not None:
            # A client copying the result immediately can opt into bounded
            # retention if the response or its release acknowledgement is lost.
            asyncio.get_running_loop().call_later(
                _HANDOFF_SECONDS, _discard, capture, context=Context()
            )
    except asyncio.CancelledError:
        with _LOCK:
            capture.cancelled = True
            if capture.process is not None:
                with suppress(ProcessLookupError):
                    capture.process.kill()
        # The worker handles partial output. This also covers a cancellation
        # racing the return of an already successful recording.
        _discard(capture)
        raise
    finally:
        _ACTIVE.reset(token)


def _ffmpeg() -> str | None:
    return shutil.which("ffmpeg") if sys.platform == "darwin" else None


def available() -> bool:
    return _ffmpeg() is not None


def _run(args: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
    binary = _ffmpeg()
    if not binary:
        raise RuntimeError("Loopback requires macOS and ffmpeg with AVFoundation")
    capture = _ACTIVE.get() or _Capture()
    with _LOCK:
        if capture.cancelled:
            raise RuntimeError("Loopback request was cancelled")
    command = [binary, "-hide_banner", "-nostdin", "-f", "avfoundation", *args]
    try:
        process = Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
        )
    except OSError as exc:
        raise RuntimeError("Loopback command unavailable") from exc
    with process:
        with _LOCK:
            capture.process = process
            if capture.cancelled:
                process.kill()
        try:
            _, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            process.kill()
            process.communicate()
            raise RuntimeError("Loopback command timed out") from exc
        finally:
            with _LOCK:
                capture.process = None
        return subprocess.CompletedProcess(command, process.returncode, stderr=stderr)


def _devices() -> dict[str, list[int]]:
    # AVFoundation's listing exits with a non-zero status even when enumeration succeeded.
    output = _run(["-list_devices", "true", "-i", ""], 5).stderr
    audio = output.partition("AVFoundation audio devices:")[2]
    inputs: dict[str, list[int]] = {}
    allowed = os.environ.get("ABLETON_MCP_LOOPBACK_DEVICE", "")
    for line in audio.splitlines():
        match = _DEVICE.search(line.strip())
        if match:
            name = match.group(2)
            if _VIRTUAL.search(name) or name == allowed:
                inputs.setdefault(name, []).append(int(match.group(1)))
    return inputs


def cleanup(path: Path | None = None) -> bool:
    """Forget only captures this server created in private temporary directories."""
    with _LOCK:
        if path is not None and path not in _OWNED:
            return False
        targets = list(_OWNED) if path is None else [path]
        for target in targets:
            _OWNED.pop(target).cleanup()
        return bool(targets)


def _reserve() -> Path:
    with _LOCK:
        active = _ACTIVE.get()
        if active is not None and active.cancelled:
            raise RuntimeError("Loopback request was cancelled")
        if len(_OWNED) >= _MAX_CAPTURES:
            raise RuntimeError("Analyze a previous capture before recording another")
        folder = tempfile.TemporaryDirectory(prefix="ableton-loopback-")
        path = Path(folder.name) / "capture.wav"
        _OWNED[path] = folder
        if active is not None:
            active.path = path
            active.folder = folder
        return path


def execute(action: str, params: Params) -> Params:
    if action == "release_recording":
        if not cleanup(Path(text(params.get("path"), "path", 4096))):
            raise ValueError("Path is not an owned loopback recording")
        return {"released": True}
    if action == "list_inputs":
        return {"devices": list(_devices())}
    if action != "record_loopback":
        raise ValueError("Unknown loopback action")
    seconds = number(params.get("seconds", 4), "seconds", 0.01, 30)
    device = text(params.get("device"), "device", 256)
    selected = _devices().get(device, [])
    if len(selected) != 1:
        raise ValueError("Choose one uniquely named loopback device from list_inputs")
    path = _reserve()
    ok = False
    try:
        capture = _run(
            [
                "-i",
                f":{selected[0]}",
                "-t",
                str(seconds),
                "-vn",
                "-ar",
                "44100",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                "-n",
                str(path),
            ],
            seconds + 10,
        )
        if capture.returncode:
            raise RuntimeError(
                "Loopback recording failed. Check the selected input and permissions."
            )
        with wave.open(str(path), "rb") as stream:
            if not stream.getnframes():
                raise RuntimeError("Loopback recording produced no samples")
            duration = stream.getnframes() / stream.getframerate()
        ok = True
        return {"path": str(path), "duration_s": duration, "device": device}
    finally:
        if not ok:
            cleanup(path)
