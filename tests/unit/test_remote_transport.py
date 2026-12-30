"""In-memory socket tests. No server, Live instance or network required."""

from __future__ import annotations

import json
import socket
import threading
from unittest.mock import Mock

import pytest

from AbletonMCP_Remote_Script import transport


def _exchange(*chunks: bytes | Exception) -> tuple[Mock, Mock]:
    client = Mock(spec=socket.socket)
    client.recv.side_effect = [*chunks, b""]
    dispatch = Mock(return_value={"status": "success", "result": {"name": "Déjà vu"}})
    transport.handle_client(client, threading.Event(), dispatch, Mock())
    client.send.assert_not_called()
    client.close.assert_called_once()
    return client, dispatch


def _response(client: Mock) -> dict[str, object]:
    client.sendall.assert_called_once()
    result = json.loads(client.sendall.call_args.args[0])
    assert isinstance(result, dict)
    return result


def test_split_object_multibyte_name_and_nested_braces() -> None:
    client, dispatch = _exchange(
        TimeoutError(),
        b'{"type": "set_track_name", "params": {"track_index": 1, "name": "Caf\xc3',
        b'\xa9"}',
        b"}",
    )
    dispatch.assert_called_once_with(
        {"type": "set_track_name", "params": {"track_index": 1, "name": "Café"}}
    )
    assert _response(client) == dispatch.return_value


def test_sequential_requests_on_one_pooled_connection() -> None:
    client, dispatch = _exchange(b'{"type":"get_session_info"}', b'{"type":"get_cue_points"}')
    assert dispatch.call_count == client.sendall.call_count == 2
    assert [call.args[0]["type"] for call in dispatch.call_args_list] == [
        "get_session_info",
        "get_cue_points",
    ]


def _request(byte_count: int) -> bytes:
    start = b'{"type":"set_track_name","params":{"name":"'
    end = b'"}}'
    return start + b"x" * (byte_count - len(start) - len(end)) + end


@pytest.mark.parametrize("size", [4096, 4097, transport.MAX_REQUEST_BYTES])
def test_exact_request_byte_limit_is_accepted(size) -> None:
    request = _request(size)
    client, dispatch = _exchange(
        *(request[start : start + 65536] for start in range(0, size, 65536))
    )
    dispatch.assert_called_once()
    assert _response(client)["status"] == "success"


@pytest.mark.parametrize(
    "data",
    [_request(4097)[:4096], b'{"type":', b'{"type":"\xff"}', b"[]", b"{bad}"],
)
def test_reject_invalid_payload_without_dispatch(data: bytes) -> None:
    client, dispatch = _exchange(data)
    dispatch.assert_not_called()
    response = _response(client)
    assert response["status"] == "error"
    assert response["message"]


def test_partial_request_deadline_does_not_reset_after_fragment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = Mock(side_effect=[10.0, 14.0, 15.1])
    monkeypatch.setattr(transport.time, "monotonic", clock)
    client, dispatch = _exchange(b'{"ty', b'pe":', b'"get_session_info"}')
    dispatch.assert_not_called()
    assert _response(client)["status"] == "error"
    assert client.recv.call_count == 2


@pytest.mark.parametrize(
    "payload",
    [
        b'{"type":"get_track_info","type":"mute_track","params":{"track_index":1}}',
        b'{"type":"mute_track","params":{"track_index":1,"track_index":2}}',
    ],
)
def test_duplicate_request_keys_cannot_dispatch_an_ambiguous_edit(payload):
    client, dispatch = _exchange(payload)
    dispatch.assert_not_called()
    response = _response(client)
    assert response["status"] == "error"
    assert "Duplicate" in response["message"]


@pytest.mark.parametrize("value", [b"NaN", b"Infinity", b"-Infinity", b"1e999"])
def test_nonfinite_edits_are_rejected_before_dispatch(value):
    client, dispatch = _exchange(b'{"type":"set_tempo","params":{"tempo":' + value + b"}}")
    dispatch.assert_not_called()
    assert _response(client)["status"] == "error"


def test_shutdown_during_receive_prevents_late_dispatch():
    shutdown = threading.Event()

    def read_and_shutdown(size):
        shutdown.set()
        return b'{"type":"start_playback"}'

    client = Mock(spec=socket.socket)
    client.recv.side_effect = read_and_shutdown
    dispatch = Mock(return_value={"status": "success", "result": {}})
    transport.handle_client(client, shutdown, dispatch, Mock())
    dispatch.assert_not_called()
    client.close.assert_called_once()


def test_over_limit_declines_before_dispatch():
    client, dispatch = _exchange(_request(transport.MAX_REQUEST_BYTES + 1))
    dispatch.assert_not_called()
    assert "exceeds" in _response(client)["message"]


def test_delimiters_and_escapes_across_fragments():
    payload = {"type": "set_track_name", "params": {"name": 't"est }{\\p"🎧'}}
    encoded = json.dumps(payload, ensure_ascii=False).encode()
    _, dispatch = _exchange(*(bytes([byte]) for byte in encoded))
    dispatch.assert_called_once_with(payload)


def test_large_reply_is_rejected_with_a_short_error(monkeypatch):
    monkeypatch.setattr(transport, "MAX_RESPONSE_BYTES", 160)
    client = Mock(spec=socket.socket)
    client.recv.side_effect = [b'{"type":"get_session_snapshot"}', b""]
    dispatch = Mock(return_value={"status": "success", "result": {"notes": "x" * 200}})
    transport.handle_client(client, threading.Event(), dispatch, Mock())
    assert "smaller page" in _response(client)["message"]
