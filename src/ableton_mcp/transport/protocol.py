"""Encode legacy JSON requests and validate Remote Script reply envelopes."""

import json
from collections.abc import Mapping
from typing import Any

MAX_REQUEST_BYTES = 4096


class CommandTooLarge(ValueError):
    """A request cannot fit the legacy Remote Script receive buffer."""


class TransportError(Exception):
    """Communication with the Remote Script failed."""


class InvalidResponse(TransportError):
    """The peer returned an invalid or incomplete response."""


class RemoteError(TransportError):
    """The Remote Script explicitly rejected an operation."""


class ConnectionLost(TransportError):
    """Delivery or acknowledgement could not be confirmed."""


class ResponseTimeout(TransportError):
    """The peer did not respond before the deadline."""


def encode_command(command_type: str, params: Mapping[str, Any] | None = None) -> bytes:
    """Preflight exactly the bytes used on the wire, before any side effects."""
    payload = json.dumps({"type": command_type, "params": params or {}}, allow_nan=False).encode(
        "utf-8"
    )
    if len(payload) > MAX_REQUEST_BYTES:
        raise CommandTooLarge(
            f"Command exceeds the {MAX_REQUEST_BYTES}-byte Remote Script limit "
            f"({len(payload)} bytes). Reduce the payload."
        )
    return payload


def _response_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    # json.loads otherwise accepts conflicting fields and silently keeps the last.
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InvalidResponse("Duplicate field in Ableton response")
    return result


def decode_response(payload: bytes) -> dict[str, Any]:
    try:
        response = json.loads(payload.decode("utf-8"), object_pairs_hook=_response_object)
    except (ValueError, RecursionError) as exc:
        raise InvalidResponse("Invalid JSON response from Ableton") from exc
    if not isinstance(response, dict):
        raise InvalidResponse("Expected a JSON object from Ableton")
    if response.get("status") == "error":
        raise RemoteError(str(response.get("message") or "Unknown error from Ableton"))
    if response.get("status") != "success":
        raise InvalidResponse("Missing or invalid status in Ableton response")
    result = response.get("result")
    if not isinstance(result, dict):
        raise InvalidResponse("Missing or invalid result in Ableton response")
    return result
