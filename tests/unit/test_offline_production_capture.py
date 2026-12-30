import asyncio
import subprocess
import threading
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from ableton_mcp import offline
from ableton_mcp.offline import loopback


def audio(action, **params):
    return offline.execute("audio_analysis", action, params)


def test_missing_dependencies_are_optional(monkeypatch):
    monkeypatch.setattr(offline, "find_spec", lambda module: None)
    monkeypatch.setattr(loopback, "sys", SimpleNamespace(platform="linux"))
    assert offline.capabilities() == {"analysis": False, "loopback": False}
    with pytest.raises(RuntimeError, match="analysis"):
        audio("analyze_file", path="example.wav")
    with pytest.raises(RuntimeError, match="macOS"):
        audio("list_inputs")
    assert offline.execute("midi_transform", "preview", {"notes": [], "ops": {}, "clip_length": 1})[
        "preview_only"
    ]


@pytest.fixture
def virtual_device(monkeypatch):
    # The worker imports MCP lazily. Keep its platform-specific imports native.
    monkeypatch.setattr(loopback, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setattr(loopback, "shutil", SimpleNamespace(which=lambda _: "ffmpeg"))
    monkeypatch.delenv("ABLETON_MCP_LOOPBACK_DEVICE", raising=False)
    devices = """[AVFoundation indev @ 0x5] AVFoundation video devices:
[AVFoundation indev @ 0x5] [0] BlackHole camera
[AVFoundation indev @ 0x5] AVFoundation audio devices:
[AVFoundation indev @ 0x5] [0] Internal Microphone
[AVFoundation indev @ 0x5] [1] BlackHole 2ch
"""
    paths = []

    def invoke(command, **kwargs):
        process = MagicMock()
        assert not kwargs.get("shell")
        if "-list_devices" in command:
            process.returncode = 1
            process.communicate.return_value = (None, devices)
            return process
        assert command[command.index("-i") + 1] == ":1"
        assert "-n" in command
        paths.append(Path(command[-1]))
        with wave.open(command[-1], "wb") as wav:
            wav.setparams((2, 2, 44100, 0, "NONE", ""))
            wav.writeframes(b"\0" * 1000)
        process.returncode = 0
        process.communicate.return_value = (None, "")
        return process

    monkeypatch.setattr(loopback, "Popen", invoke)
    yield paths
    offline.cleanup()


def test_virtual_inputs_and_explicit_device(virtual_device):
    assert audio("list_inputs")["devices"] == ["BlackHole 2ch"]
    with pytest.raises(ValueError, match="device"):
        audio("record_loopback", device="Internal Microphone")
    with pytest.raises(ValueError, match="seconds"):
        audio("record_loopback", device="BlackHole 2ch", seconds=31)
    assert not virtual_device
    result = audio("record_loopback", device="BlackHole 2ch", seconds=1)
    assert virtual_device[0].is_file() and result["path"] == str(virtual_device[0])
    offline.cleanup()
    assert not virtual_device[0].exists()


def test_release_only_owns_its_own_recording(virtual_device, tmp_path):
    file = tmp_path / "user-owned.wav"
    file.write_bytes(b"private")
    result = audio("record_loopback", device="BlackHole 2ch", seconds=1)
    with pytest.raises(ValueError, match="not an owned"):
        audio("release_recording", path=str(file))
    assert file.read_bytes() == b"private"
    assert audio("release_recording", path=result["path"]) == {"released": True}
    assert not virtual_device[0].exists()


def test_timeout_cleans_temporary_file(virtual_device, monkeypatch):
    invoke = loopback.Popen

    def timeout(command, **kwargs):
        result = invoke(command, **kwargs)
        if "-list_devices" not in command:
            result.communicate.side_effect = [subprocess.TimeoutExpired(command, 2), (None, "")]
        return result

    monkeypatch.setattr(loopback, "Popen", timeout)
    with pytest.raises(RuntimeError, match="timed out"):
        audio("record_loopback", device="BlackHole 2ch")
    assert not virtual_device[0].exists()


def test_cancelled_worker_kills_its_subprocess_and_removes_only_its_output(
    virtual_device, monkeypatch
):
    from ableton_mcp.server.registration import _worker
    from ableton_mcp.tools.production import audio_analysis

    previous = audio("record_loopback", device="BlackHole 2ch")
    started = threading.Event()
    killed = threading.Event()
    invoke = loopback.Popen

    def delayed(command, **kwargs):
        process = invoke(command, **kwargs)
        if "-list_devices" not in command:

            def wait(timeout):
                started.set()
                assert killed.wait(2)
                return None, ""

            process.communicate.side_effect = wait
            process.kill.side_effect = killed.set
            process.returncode = -9
        return process

    monkeypatch.setattr(loopback, "Popen", delayed)

    async def cancel_worker():
        task = asyncio.create_task(
            _worker(audio_analysis)(None, "record_loopback", {"device": "BlackHole 2ch"})
        )
        assert await asyncio.to_thread(started.wait, 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(cancel_worker())
    assert killed.is_set() and not virtual_device[1].exists()
    assert Path(previous["path"]).exists()


def test_cancel_after_success_before_handoff_discards_only_that_source(virtual_device):
    previous = Path(audio("record_loopback", device="BlackHole 2ch")["path"])

    def abandon():
        with loopback.cancellation_scope():
            path = Path(audio("record_loopback", device="BlackHole 2ch")["path"])
            assert path.is_file()
            raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        abandon()
    assert previous.is_file() and not virtual_device[1].exists()


def test_temporary_handoff_expires_if_reply_is_lost_but_regular_calls_do_not(
    virtual_device, monkeypatch
):
    from mcp.types import RequestParams

    from ableton_mcp.server.registration import _worker
    from ableton_mcp.tools.production import audio_analysis

    async def record():
        worker = _worker(audio_analysis)
        params = {"device": "BlackHole 2ch"}
        await worker(None, "record_loopback", params)
        meta = RequestParams.model_validate({"_meta": {"ableton-mcp/temporaryRecording": True}})
        await worker(
            ctx=SimpleNamespace(request_context=meta), action="record_loopback", params=params
        )
        await asyncio.sleep(0)
        await asyncio.sleep(0)

    monkeypatch.setattr(loopback, "_HANDOFF_SECONDS", 0)
    asyncio.run(record())
    assert len(virtual_device) == 2
    assert virtual_device[0].is_file() and not virtual_device[1].exists()
