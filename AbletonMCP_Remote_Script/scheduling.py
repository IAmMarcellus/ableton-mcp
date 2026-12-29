"""Run a command on Live's main thread with a bounded wait on its client thread."""

import queue
import threading
from typing import Callable, Optional, Tuple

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
