"""Regression tests for stale pooled connections.

Offline-safe: every socket here is a local pair or a fake. Nothing contacts Live.

The failure these cover, observed 2026-08-29: Live's Remote Script reloaded and rebound
port 9877 while the MCP server held pooled sockets opened fourteen hours earlier. The
pool's validation passed them as healthy, and the user's next action came back as
"Connection to Ableton lost: [Errno 32] Broken pipe".
"""

import select
import socket

import pytest
from typing_extensions import Buffer, override

from ableton_mcp.transport.client import (
    AbletonConnection,
    AbletonConnectionPool,
    ConnectionLost,
)


def _tcp_pair() -> tuple[socket.socket, socket.socket]:
    """A connected TCP pair over loopback, as (client, server).

    Deliberately TCP rather than `socket.socketpair()`. The bug is specific to how a TCP
    socket behaves in CLOSE_WAIT -- SO_ERROR stays 0, the send buffer stays writable and
    getpeername() keeps answering. An AF_UNIX socketpair does not reproduce that, and a
    version of this test written with one passed against the unfixed code.
    """
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    client = socket.create_connection(listener.getsockname())
    server, _ = listener.accept()
    listener.close()
    return client, server


def test_a_healthy_connection_still_validates() -> None:
    client, server = _tcp_pair()
    try:
        assert AbletonConnectionPool._test_connection(AbletonConnection(client)) is True
    finally:
        client.close()
        server.close()


def test_a_socket_whose_peer_has_gone_away_is_rejected() -> None:
    """The regression.

    A peer that closes leaves this socket in CLOSE_WAIT, where SO_ERROR is 0, the send
    buffer is writable and getpeername() still answers -- so all three of the original
    checks passed and the pool handed the socket out. Only the EOF check sees it.
    """
    client, server = _tcp_pair()
    try:
        server.close()  # Live's Remote Script reloading and rebinding 9877
        assert select.select([client], (), (), 1.0)[0]  # let the FIN land
        assert AbletonConnectionPool._test_connection(AbletonConnection(client)) is False
    finally:
        client.close()


def test_a_connection_holding_an_unread_response_is_rejected() -> None:
    """A command that timed out can leave its response behind in the buffer.

    Reusing that connection answers the *next* command with the previous one's result,
    which is worse than a visible failure because nothing downstream can detect it.
    """
    client, server = _tcp_pair()
    try:
        server.sendall(b'{"status":"success","result":{"stale":true}}')
        assert select.select([client], (), (), 1.0)[0]
        assert AbletonConnectionPool._test_connection(AbletonConnection(client)) is False
    finally:
        client.close()
        server.close()


def test_a_closed_connection_is_rejected() -> None:
    assert AbletonConnectionPool._test_connection(AbletonConnection(None)) is False


_CANNED_RESPONSE = b'{"status":"success","result":{"ok":true}}'


class _FakeSocket(socket.socket):
    """Select against a real descriptor while simulating controlled writes and reads."""

    def __init__(
        self, *, fail_on_send: bool = False, fail_on_receive: bool = False, partial: bool = False
    ) -> None:
        near, self._far = socket.socketpair()
        super().__init__(near.family, near.type, near.proto, fileno=near.detach())
        self.fail_on_send = fail_on_send
        self.fail_on_receive = fail_on_receive
        self.partial = partial
        self.sent: list[bytes] = []
        self._far.sendall(b"x" if fail_on_receive else _CANNED_RESPONSE)

    @override
    def send(self, data: Buffer, flags: int = 0) -> int:
        if self.fail_on_send:
            raise BrokenPipeError(32, "Broken pipe")
        payload = bytes(data)
        if self.partial:
            self.fail_on_send = True
            payload = payload[:5]
        self.sent.append(payload)
        return len(payload)

    @override
    def recv(self, bufsize: int, flags: int = 0) -> bytes:
        if self.fail_on_receive:
            raise ConnectionResetError(54, "Connection reset by peer")
        return super().recv(bufsize, flags)

    @override
    def close(self) -> None:
        self._far.close()
        super().close()


def _connection_with(
    sockets: list[_FakeSocket], monkeypatch: pytest.MonkeyPatch
) -> tuple[AbletonConnection, list[_FakeSocket]]:
    """A connection whose connect() hands out the supplied sockets in order."""
    connection = AbletonConnection()
    handed_out: list[_FakeSocket] = []

    def fake_connect() -> bool:
        if connection.sock is not None:
            return True
        if not sockets:
            return False
        next_socket = sockets.pop(0)
        connection.sock = next_socket
        handed_out.append(next_socket)
        return True

    monkeypatch.setattr(connection, "connect", fake_connect)
    return connection, handed_out


def test_a_send_that_never_reached_ableton_is_retried_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """The residual race the EOF check cannot close.

    If the peer goes away between validation and the send, nothing reached Ableton, so
    re-sending on a fresh connection cannot repeat an edit.
    """
    dead, alive = _FakeSocket(fail_on_send=True), _FakeSocket()
    connection, handed_out = _connection_with([dead, alive], monkeypatch)

    result = connection.send_command("get_session_info")

    assert result == {"ok": True}
    assert len(handed_out) == 2, "should have reconnected exactly once"
    connection.disconnect()
    assert alive.sent, "the retry should have sent the command on the fresh socket"


def test_a_state_modifying_command_is_also_retried_when_it_never_left(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The gate is delivery, not the command name.

    `start_audio_capture` is as safe to retry as any read *provided* it never reached
    Ableton -- and the byte counter verifies this. Gating on a
    modifying-command list instead would refuse this and would silently mis-handle any
    command added to the wire later without being added to the list.
    """
    dead, alive = _FakeSocket(fail_on_send=True), _FakeSocket()
    connection, handed_out = _connection_with([dead, alive], monkeypatch)

    assert connection.send_command("start_audio_capture") == {"ok": True}
    assert len(handed_out) == 2
    connection.disconnect()


def test_a_failure_after_the_send_is_not_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    """The other half of the gate, and the more important one.

    Once the command has left, a lost response is indistinguishable from a lost
    acknowledgement. Replaying `start_audio_capture` here would arm the track and start a
    second recording over the user's set.
    """
    half_sent, spare = _FakeSocket(fail_on_receive=True), _FakeSocket()
    connection, handed_out = _connection_with([half_sent, spare], monkeypatch)

    with pytest.raises(ConnectionLost) as excinfo:
        connection.send_command("start_audio_capture")

    assert "Connection to Ableton lost" in str(excinfo.value)
    assert len(handed_out) == 1, "must not reconnect and replay a command that may have applied"
    spare.close()
    assert not spare.sent


def test_the_retry_is_not_repeated_when_the_replacement_also_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two dead sockets in a row report the failure rather than recursing."""
    first, second = _FakeSocket(fail_on_send=True), _FakeSocket(fail_on_send=True)
    connection, handed_out = _connection_with([first, second], monkeypatch)

    with pytest.raises(ConnectionLost) as excinfo:
        connection.send_command("get_session_info")

    assert "Connection to Ableton lost" in str(excinfo.value)
    assert len(handed_out) == 2, "exactly one retry, then report"


def test_partial_send_is_not_replayed(monkeypatch: pytest.MonkeyPatch) -> None:
    with _FakeSocket(partial=True) as partial, _FakeSocket() as spare:
        connection, handed_out = _connection_with([partial, spare], monkeypatch)
        with pytest.raises(ConnectionLost):
            connection.send_command("create_clip")
        assert partial.sent
        assert handed_out == [partial]
        assert not spare.sent
