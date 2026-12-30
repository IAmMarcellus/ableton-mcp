"""Bounded Max for Live requests that yield between nonblocking UDP polls."""

import json
import socket
import time
from typing import Generator

from .host import Payload
from .production_core import Steps, bounded, index


def helper_options(params: Payload, *, default_timeout: float = 1.0) -> tuple[float, int, float]:
    timeout = bounded(params.get("helper_timeout", default_timeout), "helper_timeout", 0.05, 2.0)
    attempts = index(params.get("helper_status_attempts", 1), "helper_status_attempts", 6)
    delay = bounded(params.get("helper_retry_delay", 0.25), "helper_retry_delay", 0, 1.0)
    if attempts < 1 or attempts * timeout + (attempts - 1) * delay > 5:
        raise ValueError("Helper status attempts must fit within five seconds")
    return timeout, attempts, delay


def port_number(value: object) -> int:
    if isinstance(value, str) and value.isdecimal():
        value = int(value)
    port = index(value, "helper_port", 65536)
    if port == 0:
        raise ValueError("Invalid helper_port")
    return port


def wait_delay(seconds: float) -> Generator[None, None, None]:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        yield None


def _wait_reply(reply: socket.socket, deadline: float) -> Steps:
    while time.monotonic() < deadline:
        try:
            data, addr = reply.recvfrom(8192)
        except BlockingIOError:
            yield None
            continue
        if addr[0] != "127.0.0.1":
            raise ValueError("Invalid helper reply address")
        response = json.loads(data.decode("utf8"))
        if not isinstance(response, dict):
            raise ValueError("Expected a JSON object from the helper")
        if response.get("status") == "error":
            raise RuntimeError(response.get("message", "Max helper returned an error"))
        return response
    raise TimeoutError("No reply before deadline")


def exchange(label: str, payload: Payload, helper_port: int | str, timeout: float) -> Steps:
    """Send exactly once. Closing a cancelled stepper closes both sockets."""
    port = port_number(helper_port)
    deadline = time.monotonic() + bounded(timeout, "helper_timeout", 0.05, 2)
    try:
        with (
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as reply,
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as request,
        ):
            reply.setblocking(False)
            request.setblocking(False)
            reply.bind(("127.0.0.1", 0))
            host, reply_port = reply.getsockname()
            message = {**payload, "reply_host": host, "reply_port": reply_port}
            request.sendto(json.dumps(message, allow_nan=False).encode(), ("127.0.0.1", port))
            try:
                return (yield from _wait_reply(reply, deadline))
            except (GeneratorExit, TimeoutError):
                # A capture may already be recording. Cleanup must not wait for
                # a response while the display queue is closing this operation.
                if payload.get("action") == "start" and payload.get("capture_id"):
                    message["action"] = "stop"
                    try:
                        request.sendto(json.dumps(message).encode(), ("127.0.0.1", port))
                    except OSError:
                        pass
                raise
    except (OSError, ValueError, RuntimeError) as exc:
        suffix = (
            " (outcome unknown, inspect before retrying)"
            if payload.get("action") in ("send", "start")
            else ""
        )
        raise RuntimeError(f"{label} helper did not respond on port {port}: {exc}{suffix}") from exc
