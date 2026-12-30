"""Bounded fake display ticks, executed on the test thread (no Live host)."""

import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest

from AbletonMCP_Remote_Script import scheduling
from AbletonMCP_Remote_Script.scheduling import MainThreadQueue, SchedulingError


def _wait(q, count):
    deadline = time.monotonic() + 2
    while q._count < count:
        assert time.monotonic() < deadline
        time.sleep(0.001)


def _action(log, tag, ticks=0):
    try:
        for _ in range(ticks):
            log.append((tag, "wait"))
            yield
        log.append((tag, "done"))
        return threading.get_ident()
    finally:
        log.append((tag, "closed"))


def test_bounded_queue_and_fair_reads(monkeypatch):
    monkeypatch.setattr(scheduling, "MAX_PENDING", 3)
    monkeypatch.setattr(scheduling, "PER_TICK", 2)
    q = MainThreadQueue(Mock())
    log = []
    with ThreadPoolExecutor(max_workers=3) as workers:
        jobs = []
        for i in range(3):
            jobs.append(
                workers.submit(q.submit, _action(log, i, 1 if i == 0 else 0), 2, exclusive=False)
            )
            _wait(q, i + 1)
        with pytest.raises(SchedulingError, match="queue full"):
            q.submit(_action(log, 4), 1, exclusive=False)
        q.tick()
        assert log == [(0, "wait"), (1, "done"), (1, "closed")]
        q.tick()
        assert [x.result() for x in jobs] == [threading.get_ident()] * 3
        assert log[-4:] == [(2, "done"), (2, "closed"), (0, "done"), (0, "closed")]


def test_cancelled_mutation_closes_on_main_thread_before_any_further_access():
    q = MainThreadQueue(Mock())
    log = []
    with ThreadPoolExecutor(max_workers=2) as workers:
        edit = workers.submit(q.submit, _action(log, "a", 5), 2, exclusive=True)
        _wait(q, 1)
        read = workers.submit(q.submit, _action(log, "b"), 2, exclusive=False)
        _wait(q, 2)
        q.tick()
        q.tick()
        assert log == [("a", "wait")] * 2
        q.shutdown()
        assert log[-1] == ("a", "closed")
        with pytest.raises(SchedulingError, match="outcome unknown"):
            edit.result()
        with pytest.raises(SchedulingError, match="not executed"):
            read.result()
    with pytest.raises(SchedulingError, match="disconnected"):
        q.submit(_action(log, "c"), 1, exclusive=False)


def test_cancel_queued_command_before_first_tick():
    q = MainThreadQueue(Mock())
    log = []
    first, second = socket.socketpair()
    with ThreadPoolExecutor(max_workers=1) as workers, first, second:
        job = workers.submit(q.submit, _action(log, 1), 2, exclusive=True, client=first)
        _wait(q, 1)
        second.close()
        q.tick()
        with pytest.raises(SchedulingError, match="disconnected"):
            job.result()
        timed = workers.submit(q.submit, _action(log, 2), 0.01, exclusive=True)
        with pytest.raises(SchedulingError, match="deadline"):
            timed.result()
        q.tick()
    assert not log


def test_buffered_peer_negotiates_then_dispatches_over_the_same_socket(tmp_path, monkeypatch):
    """Exercise both JSON implementations and the actual queue, using a private socket pair."""
    from types import SimpleNamespace

    from ableton_mcp.transport.connection import AbletonConnection
    from ableton_mcp.transport.protocol import RemoteError
    from AbletonMCP_Remote_Script.dispatch import process_command
    from AbletonMCP_Remote_Script.transport import handle_client

    cfg = tmp_path / "safety.json"
    cfg.write_text("{}")
    monkeypatch.setenv("ABLETON_MCP_SAFETY_CONFIG", str(cfg))
    q = MainThreadQueue(Mock())
    surface = SimpleNamespace(
        _command_queue=q,
        _production_instance="local",
        _song=SimpleNamespace(file_path=""),
        _set_track_name=Mock(return_value={"index": 0}),
    )
    stop = threading.Event()
    near, far = socket.socketpair()
    with ThreadPoolExecutor(max_workers=2) as workers, near, far:
        conn = AbletonConnection(near)
        handler = workers.submit(
            handle_client, far, stop, lambda cmd: process_command(surface, cmd, far), Mock()
        )
        try:

            def exchange(command, params):
                job = workers.submit(conn.send_command, command, params)
                _wait(q, 1)
                q.tick()
                return job.result(timeout=1)

            info = exchange("get_script_info", {})
            assert info["max_request_bytes"] == 16 * 1024 * 1024
            assert info["permissions"]["set_track_name"]
            params = {"track_index": 0, "name": "🎹" * 700}
            assert exchange("set_track_name", params) == {"index": 0}
            cfg.write_text('{"read_only": true}')
            assert not exchange("get_script_info", {})["permissions"]["set_track_name"]
            with pytest.raises(RemoteError, match="refuses") as error:
                exchange("set_track_name", params)
            assert error.value.error["code"] == "safety_refused"
            surface._set_track_name.assert_called_once_with(0, params["name"])
        finally:
            q.shutdown()
            conn.disconnect()
            stop.set()
        handler.result(timeout=2)
