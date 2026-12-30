"""One ordered request/response exchange per socket at a time."""

import json
import logging
import select
import socket
import time
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from ableton_mcp.transport.environment import get_ableton_connection_details, running_in_wsl
from ableton_mcp.transport.protocol import (
    ConnectionLost,
    InvalidResponse,
    ResponseTimeout,
    TransportError,
    decode_response,
    encode_command,
)

logger = logging.getLogger(__name__)
is_wsl = running_in_wsl()

# Large browser listings and song snapshots may be much bigger than requests.
# Bound memory as well as elapsed time when an unframed reply never completes.
MAX_RESPONSE_BYTES = 128 * 1024 * 1024

# Preserve existing wait times. Thread scheduling is a separate Remote Script concern.
_SETTLE_COMMANDS = frozenset(
    {
        "add_notes_to_clip",
        "apply_eq_preset",
        "arm_track",
        "create_audio_track",
        "create_clip",
        "create_midi_track",
        "create_return_track",
        "drum_rack_management",
        "ensure_midi_program_change_bridge",
        "finish_audio_capture",
        "fire_clip",
        "inspect_clip_program_change_debug",
        "load_audio_sample",
        "load_browser_item",
        "load_simpler_with_sample",
        "prepare_audio_capture",
        "select_plugin_preset",
        "send_clip_program_change",
        "send_midi_program_change",
        "send_native_program_change",
        "set_clip_name",
        "set_clip_program_change",
        "set_device_parameter",
        "set_eq_band",
        "set_eq_global",
        "set_send_level",
        "set_tempo",
        "set_track_name",
        "set_track_volume",
        "start_audio_capture",
        "start_playback",
        "start_recording",
        "stop_clip",
        "stop_playback",
        "stop_recording",
    }
)


class _Unsent(ConnectionLost):
    """No part of this command was accepted by the socket."""


def _send(sock: socket.socket, payload: bytes) -> None:
    # sendall cannot report how much it wrote before raising. Keep the offset so
    # even a partial write permanently disqualifies the request from replay.
    offset = 0
    while offset < len(payload):
        try:
            written = sock.send(payload[offset:])
            if written == 0:
                raise ConnectionResetError("Socket closed during send")
        except ConnectionError as exc:
            if offset == 0:
                raise _Unsent(f"Connection to Ableton lost: {exc}") from exc
            raise
        offset += written


def _complete_json(data: bytearray, chunk: bytes) -> bool:
    # An object may be split inside a UTF-8 codepoint, token or nested value.
    if not chunk.rstrip().endswith(b"}") and data.startswith(b"{"):
        return False
    try:
        json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
    except (ValueError, RecursionError) as exc:
        raise InvalidResponse("Invalid JSON response from Ableton") from exc
    return True


@dataclass(eq=False)
class AbletonConnection:
    sock: socket.socket | None = None
    _host: str | None = None
    _port: int = 9877

    def _get_connection_details(self) -> tuple[str, int]:
        host, port = get_ableton_connection_details(self._port, is_wsl=is_wsl)
        return self._host or host, port

    def connect(self) -> bool:
        if self.sock is not None:
            return True
        try:
            self.sock = socket.create_connection(self._get_connection_details(), timeout=8.0)
        except OSError as exc:
            logger.warning("Could not connect to Ableton: %s", exc)
            return False
        return True

    def disconnect(self) -> None:
        sock, self.sock = self.sock, None
        if sock is not None:
            with suppress(OSError):
                sock.close()

    def receive_full_response(
        self, sock: socket.socket, buffer_size: int = 8192, max_total_seconds: float = 30.0
    ) -> bytes:
        """Read one unframed JSON response within a single monotonic deadline."""
        deadline = time.monotonic() + max_total_seconds
        data = bytearray()
        original_timeout = sock.gettimeout()
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([sock], (), (), remaining)[0]:
                    raise TimeoutError("Exceeded maximum receive time")
                sock.settimeout(remaining)
                chunk = sock.recv(min(buffer_size, MAX_RESPONSE_BYTES - len(data)))
                if not chunk:
                    if data:
                        raise InvalidResponse("Incomplete JSON response received")
                    raise ConnectionResetError("Connection closed before receiving any data")
                data.extend(chunk)
                if _complete_json(data, chunk):
                    return bytes(data)
                if len(data) >= MAX_RESPONSE_BYTES:
                    raise InvalidResponse(
                        f"Ableton response incomplete at the {MAX_RESPONSE_BYTES}-byte limit"
                    )
        finally:
            with suppress(OSError):
                sock.settimeout(original_timeout)

    def _exchange(self, payload: bytes, settle: bool, max_total_seconds: float) -> dict[str, Any]:
        if self.sock is None:
            self.connect()
        sock = self.sock
        if sock is None:
            raise ConnectionLost("Not connected to Ableton")
        sock.settimeout(8.0)
        _send(sock, payload)
        if settle:
            time.sleep(0.1)
        data = self.receive_full_response(sock, max_total_seconds=max_total_seconds)
        result = decode_response(data)
        if settle:
            time.sleep(0.1)
        return result

    def send_command(
        self,
        command_type: str,
        params: Mapping[str, Any] | None = None,
        max_total_seconds: float = 30.0,
        _allow_reconnect_retry: bool = True,
    ) -> dict[str, Any]:
        """Retry once only when no bytes left this process, regardless of operation."""
        payload = encode_command(command_type, params)
        settle = command_type in _SETTLE_COMMANDS
        try:
            return self._exchange(payload, settle, max_total_seconds)
        except _Unsent:
            self.disconnect()
            if not _allow_reconnect_retry:
                raise
            return self.send_command(command_type, params, max_total_seconds, False)
        except TimeoutError as exc:
            self.disconnect()
            raise ResponseTimeout("Timeout waiting for Ableton response") from exc
        except OSError as exc:
            self.disconnect()
            raise ConnectionLost(f"Connection to Ableton lost: {exc}") from exc
        except TransportError:
            self.disconnect()
            raise
