"""Encode legacy JSON requests and validate Remote Script reply envelopes."""

import json
from collections.abc import Mapping
from typing import Any

# This is the safe default for callers without a negotiated connection.
MAX_REQUEST_BYTES = 4096
MAX_NEGOTIATED_BYTES = 16 * 1024 * 1024
PROTOCOL_VERSION = 1


class CommandTooLarge(ValueError):
    """A request exceeds the current Remote Script limit."""


class TransportError(Exception):
    """Communication with the Remote Script failed."""


class InvalidResponse(TransportError):
    """The peer returned an invalid or incomplete response."""


class RemoteError(TransportError):
    """The Remote Script explicitly rejected an operation."""

    def __init__(self, message: str, error: dict[str, Any] | None = None) -> None:
        self.error = error or {}
        details = self.error.get("details")
        if isinstance(details, dict) and details.get("rollback_complete") is False:
            message += " Rollback incomplete. Inspect the set before another edit."
        super().__init__(message)


class ConnectionLost(TransportError):
    """Delivery or acknowledgement could not be confirmed."""


class ResponseTimeout(TransportError):
    """The peer did not respond before the deadline."""


def encode_command(
    command_type: str,
    params: Mapping[str, Any] | None = None,
    *,
    max_request_bytes: int | None = None,
) -> bytes:
    """Preflight exactly the bytes used on the wire, before any side effects."""
    payload = json.dumps({"type": command_type, "params": params or {}}, allow_nan=False).encode(
        "utf-8"
    )
    limit = (
        MAX_REQUEST_BYTES
        if max_request_bytes is None
        else min(max_request_bytes, MAX_NEGOTIATED_BYTES)
    )
    if len(payload) > limit:
        raise CommandTooLarge(
            f"Command exceeds the {limit}-byte Remote Script limit "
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
        detail = response.get("error")
        raise RemoteError(
            str(response.get("message") or "Unknown error from Ableton"),
            detail if isinstance(detail, dict) else None,
        )
    if response.get("status") != "success":
        raise InvalidResponse("Missing or invalid status in Ableton response")
    result = response.get("result")
    if not isinstance(result, dict):
        raise InvalidResponse("Missing or invalid result in Ableton response")
    return result


def legacy_script_info() -> dict[str, Any]:
    return {
        "script_version": "legacy",
        "protocol_version": 1,
        "instance_id": None,
        "capabilities": [],
        "permissions": {},
        "legacy": True,
        "max_request_bytes": MAX_REQUEST_BYTES,
    }


def validate_script_info(info: dict[str, Any]) -> dict[str, Any]:
    """Only an explicit older peer may use the fallback. Never guess after malformed metadata."""
    for key in ("script_version", "instance_id"):
        if not isinstance(info.get(key), str) or not info[key]:
            raise InvalidResponse(f"Invalid Remote Script {key}")
    protocol = info.get("protocol_version")
    if type(protocol) is not int or protocol != PROTOCOL_VERSION:
        raise InvalidResponse("Incompatible Remote Script protocol")
    cap = info.get("max_request_bytes")
    if type(cap) is not int or cap < MAX_REQUEST_BYTES:
        raise InvalidResponse("Invalid Remote Script request limit")
    names = info.get("capabilities")
    if not isinstance(names, list) or not all(isinstance(n, str) and n for n in names):
        raise InvalidResponse("Invalid Remote Script capabilities")
    permissions = info.get("permissions")
    if not isinstance(permissions, dict) or not all(type(v) is bool for v in permissions.values()):
        raise InvalidResponse("Invalid Remote Script permissions")
    return {**info, "max_request_bytes": min(cap, MAX_NEGOTIATED_BYTES), "legacy": False}
