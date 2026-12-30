"""Run a command on Live's main thread with a bounded wait on its client thread."""

import queue
import select
import socket
import threading
import time
from collections import deque
from typing import Callable, Deque, Generator, Optional, Tuple

Schedule = Callable[[int, Callable[[], None]], None]


def run_on_main_thread(
    schedule: Schedule, operation: Callable[[], object], timeout: float
) -> object:
    """Return one result or propagate one error. Never replay a timed-out mutation."""
    responses: "queue.Queue[Tuple[object, Optional[Exception]]]" = queue.Queue(maxsize=1)
    lock = threading.Lock()
    pending = True

    def task() -> None:
        # Both the scheduled callback and the fallback run on the main thread.
        # An assertion can occur after Live has already retained the callback.
        nonlocal pending
        with lock:
            if not pending:
                return
            pending = False
        try:
            result = operation()
        except Exception as error:  # noqa: BLE001 - pass the original error to the waiting thread
            responses.put((None, error))
        else:
            responses.put((result, None))

    try:
        try:
            schedule(0, task)
        except AssertionError:
            # Live may refuse to schedule from its main thread. Never fall back
            # to mutating a Live object on a socket worker.
            if threading.current_thread() is not threading.main_thread():
                raise
            task()

        try:
            value, failure = responses.get(timeout=timeout)
        except queue.Empty as error:
            raise TimeoutError(
                "Operation timed out after {0:g} seconds - main thread may be busy".format(timeout)
            ) from error
    finally:
        # Live can retain a callback after a scheduling failure or timeout.
        # Cancel unclaimed work. An operation already in progress must finish.
        with lock:
            pending = False
    if failure is not None:
        raise failure
    return value


class SchedulingError(RuntimeError):
    """Distinguish refusal from an in-flight operation with unknown outcome."""

    def __init__(self, reason: str, started: bool = False) -> None:
        self.code = "outcome_unknown" if started else "not_executed"
        suffix = "outcome unknown, inspect before retrying" if started else "command not executed"
        super().__init__(reason + ": " + suffix)


MAX_PENDING = 64
PER_TICK = 8
Stepper = Generator[None, None, object]


def _peer_closed(client: Optional[socket.socket]) -> bool:
    if client is None:
        return False
    try:
        readable = select.select([client], (), (), 0)[0]
        return bool(readable) and not client.recv(1, socket.MSG_PEEK)
    except (OSError, ValueError):
        return True


class _Request:
    def __init__(
        self, steps: Stepper, client: Optional[socket.socket], timeout: float, exclusive: bool
    ) -> None:
        self.steps = steps
        self.client = client
        self.deadline = time.monotonic() + timeout
        self.exclusive = exclusive
        self.started = False
        self.done = threading.Event()
        self.lock = threading.Lock()
        self.error: Optional[Exception] = None
        self.value: object = None

    def cancel(self, reason: str) -> None:
        with self.lock:
            if not self.done.is_set():
                self.error = SchedulingError(reason, self.started)
                self.done.set()

    def check(self) -> None:
        if time.monotonic() >= self.deadline:
            self.cancel("Main-thread deadline expired")
        elif _peer_closed(self.client):
            self.cancel("Client disconnected")

    def wait(self) -> object:
        while not self.done.wait(max(0.0, min(0.05, self.deadline - time.monotonic()))):
            self.check()
        if self.error is not None:
            raise self.error
        return self.value

    def advance(self) -> bool:
        """Called only on the Live thread. Claim before running any user code."""
        self.check()
        with self.lock:
            if self.done.is_set():
                return True
            self.started = True
        try:
            next(self.steps)
            return False
        except StopIteration as done:
            value, failure = done.value, None
        except Exception as exc:  # noqa: BLE001 - propagate to the waiting worker
            value, failure = None, exc
        # Native host calls can keep the GIL while the worker's deadline passes.
        self.check()
        with self.lock:
            if not self.done.is_set():
                self.value, self.error = value, failure
                self.done.set()
        return True


class MainThreadQueue:
    """Live's display timer advances each selected task at most once per tick."""

    def __init__(self, log: Callable[[str], None]) -> None:
        self._owner = threading.get_ident()
        self._log = log
        self._lock = threading.Lock()
        self._pending: Deque[_Request] = deque()
        self._exclusive: Optional[_Request] = None
        self._count = 0
        self._closed = False

    def submit(
        self,
        steps: Stepper,
        timeout: float,
        *,
        exclusive: bool,
        client: Optional[socket.socket] = None,
    ) -> object:
        task = _Request(steps, client, timeout, exclusive)
        with self._lock:
            if self._closed:
                raise SchedulingError("Remote Script disconnected")
            if self._count >= MAX_PENDING:
                raise SchedulingError("Main-thread queue full")
            self._pending.append(task)
            self._count += 1
        # Direct calls from the control surface on its own thread must never
        # wait for their own next display tick.
        if threading.get_ident() == self._owner:
            self.tick()
            task.cancel("A deferred request requires a socket worker")
        return task.wait()

    def _close(self, task: _Request) -> None:
        try:
            task.steps.close()
        except Exception as exc:  # noqa: BLE001 - cleanup must not break Live's display timer
            self._log("Command cleanup failed: " + type(exc).__name__)
        with self._lock:
            self._count -= 1

    def tick(self) -> None:
        if threading.get_ident() != self._owner:
            raise RuntimeError("Commands must run on the Live thread")
        if self._exclusive:
            if self._exclusive.advance():
                self._close(self._exclusive)
                self._exclusive = None
            return
        with self._lock:
            budget = min(PER_TICK, len(self._pending))
        for _ in range(budget):
            with self._lock:
                task = self._pending.popleft()
            if task.advance():
                self._close(task)
            elif task.exclusive:
                self._exclusive = task
                break
            else:
                with self._lock:
                    self._pending.append(task)

    def shutdown(self) -> None:
        # Called by disconnect on Live's thread. Closing a paused generator
        # unwinds its rollback and undo guards on the same thread as the edit.
        with self._lock:
            self._closed = True
            pending = list(self._pending)
            self._pending.clear()
            if self._exclusive:
                pending.append(self._exclusive)
                self._exclusive = None
        for task in pending:
            task.cancel("Remote Script disconnected")
            self._close(task)
