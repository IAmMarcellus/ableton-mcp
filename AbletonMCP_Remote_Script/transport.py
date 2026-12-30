"""Bounded, sequential JSON request/response transport for the Live socket."""

import json
import math
import socket
import threading
import time
from typing import Callable, List, Optional, Tuple

from .host import Payload

MAX_REQUEST_BYTES = 4096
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


def _parse_request(data: bytearray) -> Optional[Payload]:
    # MCP sends one object, then waits for the response. A fragment may end
    # inside a UTF-8 code point or immediately after a nested closing brace.
    if not data.lstrip().startswith(b"{") and data.strip():
        raise ValueError("Command must be a JSON object")
    if not data.rstrip().endswith(b"}"):
        return None
    try:
        obj = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_request_object,
            parse_constant=_finite_number,
            parse_float=_finite_number,
        )
    except json.JSONDecodeError:
        return None
    if not isinstance(obj, dict):
        raise ValueError("Command must be a JSON object")
    return obj


def read_request(client: socket.socket, shutdown: threading.Event) -> Optional[Payload]:
    """Bound elapsed time from the first byte, leaving idle pooled sockets open."""
    data = bytearray()
    deadline = None
    while not shutdown.is_set():
        remaining = IDLE_POLL_SECONDS if deadline is None else deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("Invalid or incomplete JSON request: deadline exceeded")
        client.settimeout(min(IDLE_POLL_SECONDS, remaining))
        try:
            chunk = client.recv(MAX_REQUEST_BYTES + 1 - len(data))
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
            raise ValueError("Command exceeds 4096 bytes")
        command = _parse_request(data)
        if command is not None:
            return command
        if len(data) == MAX_REQUEST_BYTES:
            raise ValueError("Invalid JSON request at 4096-byte limit")
    return None


def _send(client: socket.socket, response: Payload) -> None:
    encoded = json.dumps(response).encode("utf-8")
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
