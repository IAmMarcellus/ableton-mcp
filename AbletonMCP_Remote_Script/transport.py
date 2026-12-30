"""Bounded, sequential JSON request/response transport for the Live socket."""

import json
import math
import re
import socket
import threading
import time
from typing import Callable, List, Optional, Tuple

from .host import Payload

MAX_REQUEST_BYTES = 16 * 1024 * 1024
MAX_RESPONSE_BYTES = 128 * 1024 * 1024
READ_CHUNK = 64 * 1024
REQUEST_TIMEOUT = 5.0
IDLE_POLL_SECONDS = 1.0


def _finite_number(raw: str) -> float:
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError("Command numbers must be finite")
    return value


def _request_object(pairs: List[Tuple[str, object]]) -> Payload:
    # Conflicting type or index fields must never select an edit by key order.
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate field in command")
    return result


class _ObjectBoundary:
    """Scan each byte once and decode only when the root object is complete."""

    _delimiters = re.compile(rb'["{}\\]')

    def __init__(self) -> None:
        self._depth = 0
        self._quoted = False
        self._escaped = False
        self._started = False

    def _start(self, chunk: bytes) -> bool:
        if not chunk.strip():
            return False
        if not chunk.lstrip().startswith(b"{"):
            raise ValueError("Command must be a JSON object")
        self._started = True
        return True

    def complete(self, chunk: bytes) -> bool:
        if not self._started and not self._start(chunk):
            return False

        # Backslashes may escape a delimiter or end a TCP fragment.
        skip = 1 if self._escaped else 0
        for match in self._delimiters.finditer(chunk):
            if match.start() < skip:
                continue
            token = match[0]
            if token == b'"':
                self._quoted = not self._quoted
            elif self._quoted:
                if token == b"\\":
                    skip = match.end() + 1
            elif token == b"{":
                self._depth += 1
            else:
                self._depth -= 1
                if not self._depth:
                    return True
        self._escaped = skip > len(chunk)
        return False


def _parse_request(data: bytearray) -> Payload:
    obj = json.loads(
        data.decode("utf-8"),
        object_pairs_hook=_request_object,
        parse_constant=_finite_number,
        parse_float=_finite_number,
    )
    if not isinstance(obj, dict):
        raise ValueError("Command must be a JSON object")
    return obj


def read_request(client: socket.socket, shutdown: threading.Event) -> Optional[Payload]:
    """Bound elapsed time from the first byte, leaving idle pooled sockets open."""
    data = bytearray()
    boundary = _ObjectBoundary()
    deadline = None
    while not shutdown.is_set():
        remaining = IDLE_POLL_SECONDS if deadline is None else deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("Invalid or incomplete JSON request: deadline exceeded")
        client.settimeout(min(IDLE_POLL_SECONDS, remaining))
        try:
            chunk = client.recv(min(READ_CHUNK, MAX_REQUEST_BYTES + 1 - len(data)))
        except socket.timeout:
            continue
        if not chunk:
            if data:
                raise ValueError("Invalid or incomplete JSON request")
            return None
        if deadline is None:
            deadline = time.monotonic() + REQUEST_TIMEOUT
        data.extend(chunk)
        if len(data) > MAX_REQUEST_BYTES:
            raise ValueError(f"Command exceeds {MAX_REQUEST_BYTES} bytes")
        if boundary.complete(chunk):
            return _parse_request(data)
        if len(data) == MAX_REQUEST_BYTES:
            raise ValueError(f"Invalid JSON request at {MAX_REQUEST_BYTES}-byte limit")
    return None


def _send(client: socket.socket, response: Payload) -> None:
    encoded = json.dumps(response).encode("utf-8")
    if len(encoded) > MAX_RESPONSE_BYTES:
        raise ValueError(f"Response exceeds {MAX_RESPONSE_BYTES} bytes. Request a smaller page.")
    client.settimeout(REQUEST_TIMEOUT)
    client.sendall(encoded)


def handle_client(
    client: socket.socket,
    shutdown: threading.Event,
    dispatch: Callable[[Payload], Payload],
    log: Callable[[str], None],
) -> None:
    """Close a malformed stream after a single error response to avoid desynchronization."""
    try:
        while not shutdown.is_set():
            try:
                request = read_request(client, shutdown)
                if request is None or shutdown.is_set():
                    break
                _send(client, dispatch(request))
            except (ValueError, TypeError, RecursionError, OverflowError) as error:
                _send(client, {"status": "error", "message": str(error)})
                break
    except OSError as error:
        log("Client socket error: " + str(error))
    finally:
        client.close()
        log("Client disconnected")
