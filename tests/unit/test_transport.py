"""Wire-level checks use in-memory fixtures or a private local socket pair."""

import json
import socket
from contextlib import ExitStack

import pytest

from ableton_mcp.transport.client import (
    MAX_REQUEST_BYTES,
    AbletonConnection,
    AbletonConnectionPool,
    CommandTooLarge,
    ConnectionLost,
    InvalidResponse,
    PoolTimeout,
    RemoteError,
    ResponseTimeout,
    encode_command,
)
from ableton_mcp.transport.protocol import decode_response


def test_preflight_sizes_the_exact_encoded_request(monkeypatch: pytest.MonkeyPatch) -> None:
    command = "add_notes_to_clip"
    prefix = "🎼"
    space = MAX_REQUEST_BYTES - len(encode_command(command, {"name": prefix}))
    name = prefix + "x" * space
    encoded = encode_command(command, {"name": name})
    assert len(encoded) == MAX_REQUEST_BYTES
    assert json.loads(encoded) == {"type": command, "params": {"name": name}}

    def unexpected_connect() -> None:
        pytest.fail("oversize request reached connect()")

    conn = AbletonConnection()
    monkeypatch.setattr(conn, "connect", unexpected_connect)
    with pytest.raises(CommandTooLarge, match="4096"):
        conn.send_command(command, {"name": name + "x"})


@pytest.mark.parametrize(
    "reply",
    [
        b"[]",
        b"{}",
        b'{"result":{}}',
        b'{"status":"unknown","result":{}}',
        b'{"status":"success"}',
        b'{"status":"success","result":null}',
        b'{"status":"success","result":[]}',
        b'{"status":',
    ],
)
def test_invalid_envelopes_are_never_successful(reply: bytes) -> None:
    with pytest.raises(InvalidResponse):
        decode_response(reply)


def test_error_is_distinct_from_explicitly_empty_success() -> None:
    with pytest.raises(RemoteError, match="unsupported"):
        decode_response(b'{"status":"error","message":"unsupported"}')
    assert decode_response(b'{"status":"success","result":{}}') == {}


def test_json_split_within_unicode_and_nested_objects() -> None:
    near, far = socket.socketpair()
    with near, far:
        near.settimeout(None)
        payload = '{"status":"success","result":{"nested":{},"name":"🎼"}}'.encode()
        far.sendall(payload)
        data = AbletonConnection().receive_full_response(near, buffer_size=1)
        assert data == payload
        assert near.gettimeout() is None


def test_peer_closing_during_response_invalidates_connection() -> None:
    near, far = socket.socketpair()
    with near, far:
        far.sendall(b'{"status":"success",')
        far.shutdown(socket.SHUT_WR)
        conn = AbletonConnection(near)
        with pytest.raises(InvalidResponse, match="Incomplete"):
            conn.send_command("get_session_info")
        assert conn.sock is None


def test_eof_before_reply_is_a_delivery_failure() -> None:
    near, far = socket.socketpair()
    with near, far:
        far.shutdown(socket.SHUT_WR)
        conn = AbletonConnection(near)
        with pytest.raises(ConnectionLost, match="Connection closed"):
            conn.send_command("get_session_info")
        assert conn.sock is None


def test_receive_deadline_applies_even_to_a_partial_response() -> None:
    near, far = socket.socketpair()
    with near, far:
        far.sendall(b"{")
        conn = AbletonConnection(near)
        with pytest.raises(ResponseTimeout):
            conn.send_command("get_session_info", max_total_seconds=0.02)
        assert conn.sock is None


def test_pool_survives_a_stale_connection_and_releases_a_failed_lease(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with ExitStack() as stack:
        peers: list[socket.socket] = []

        def connect(conn: AbletonConnection) -> bool:
            near, far = socket.socketpair()
            conn.sock = stack.enter_context(near)
            peers.append(stack.enter_context(far))
            return True

        monkeypatch.setattr(AbletonConnection, "connect", connect)
        pool = AbletonConnectionPool(pool_size=1)
        stack.callback(pool.close_all)
        peers[0].close()

        def fail_during_lease():
            with pool.get_connection(request_id="one") as conn:
                assert len(peers) == 2
                status = pool.get_pool_status()
                assert status["active_requests"][id(conn)]["request_id"] == "one"
                with pytest.raises(PoolTimeout), pool.get_connection(timeout=0):
                    pytest.fail("same slot was leased twice")
                raise ValueError("bad input")

        with pytest.raises(ValueError, match="bad input"):
            fail_during_lease()

        assert not pool.get_pool_status()["active_requests"]
        assert pool.get_pool_status()["available_connections"] == 1
        with pool.get_connection(timeout=0) as next_conn:
            assert next_conn.sock is not None


def test_response_size_is_bounded_before_decode_and_closes_connection(monkeypatch):
    from ableton_mcp.transport import connection

    payload = b'{"status":"success","result":{"name":"long"}}'
    monkeypatch.setattr(connection, "MAX_RESPONSE_BYTES", len(payload) - 1)
    near, far = socket.socketpair()
    with near, far:
        far.sendall(payload)
        conn = AbletonConnection(near)
        with pytest.raises(InvalidResponse, match="byte limit"):
            conn.send_command("get_session_info")
        assert conn.sock is None


def test_fragmented_response_can_fill_the_entire_limit(monkeypatch):
    from ableton_mcp.transport import connection

    payload = b'{"status":"success","result":{"name":"large"}}'
    monkeypatch.setattr(connection, "MAX_RESPONSE_BYTES", len(payload))
    near, far = socket.socketpair()
    with near, far:
        far.sendall(payload)
        body = AbletonConnection().receive_full_response(near, buffer_size=3)
        assert decode_response(body) == {"name": "large"}


@pytest.mark.parametrize(
    "payload",
    [
        b'{"status":"error","status":"success","result":{}}',
        b'{"status":"success","result":null,"result":{}}',
        b'{"status":"success","result":{"value":1,"value":2}}',
    ],
)
def test_duplicate_response_keys_are_ambiguous(payload):
    with pytest.raises(InvalidResponse, match="Duplicate"):
        decode_response(payload)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_preflight_rejects_nonfinite_edit_values(value):
    with pytest.raises(ValueError, match="JSON"):
        encode_command("set_tempo", {"tempo": value})


def test_silent_track_legacy_db_readback_remains_supported():
    reply = b'{"status":"success","result":{"volume_db":-Infinity}}'
    assert decode_response(reply) == {"volume_db": float("-inf")}
