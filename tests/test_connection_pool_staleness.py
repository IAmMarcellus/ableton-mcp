"""Regression tests for stale pooled connections.

Offline-safe: every socket here is a local pair or a fake. Nothing contacts Live.

The failure these cover, observed 2026-08-29: Live's Remote Script reloaded and rebound
port 9877 while the MCP server held pooled sockets opened fourteen hours earlier. The
pool's validation passed them as healthy, and the user's next action came back as
"Connection to Ableton lost: [Errno 32] Broken pipe".
"""
import socket
import time

import pytest

from MCP_Server.connection import AbletonConnection, AbletonConnectionPool


class _Conn:
    """Just enough of AbletonConnection for _test_connection to inspect."""

    def __init__(self, sock):
        self.sock = sock


def _pool():
    """A pool object without its constructor's side effects.

    `__init__` builds real connections to Live; these tests only exercise
    `_test_connection`, which touches nothing else.
    """
    return AbletonConnectionPool.__new__(AbletonConnectionPool)


def _tcp_pair():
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


def test_a_healthy_connection_still_validates():
    client, server = _tcp_pair()
    try:
        assert _pool()._test_connection(_Conn(client)) is True
    finally:
        client.close()
        server.close()


def test_a_socket_whose_peer_has_gone_away_is_rejected():
    """The regression.

    A peer that closes leaves this socket in CLOSE_WAIT, where SO_ERROR is 0, the send
    buffer is writable and getpeername() still answers -- so all three of the original
    checks passed and the pool handed the socket out. Only the EOF check sees it.
    """
    client, server = _tcp_pair()
    try:
        server.close()  # Live's Remote Script reloading and rebinding 9877
        time.sleep(0.05)  # let the FIN land
        assert _pool()._test_connection(_Conn(client)) is False
    finally:
        client.close()


def test_a_connection_holding_an_unread_response_is_rejected():
    """A command that timed out can leave its response behind in the buffer.

    Reusing that connection answers the *next* command with the previous one's result,
    which is worse than a visible failure because nothing downstream can detect it.
    """
    client, server = _tcp_pair()
    try:
        server.sendall(b'{"status":"success","result":{"stale":true}}')
        time.sleep(0.05)
        assert _pool()._test_connection(_Conn(client)) is False
    finally:
        client.close()
        server.close()


def test_a_closed_connection_is_rejected():
    assert _pool()._test_connection(_Conn(None)) is False


_CANNED_RESPONSE = b'{"status":"success","result":{"ok":true}}'


class _FakeSocket:
    """Records what it was asked to do and fails where the test tells it to.

    Backed by a real socketpair because `receive_full_response` selects on the socket, so
    a pure stub without a `fileno()` never gets as far as the behaviour under test.
    """

    def __init__(self, fail_on_send=False, fail_on_receive=False):
        self.fail_on_send = fail_on_send
        self.fail_on_receive = fail_on_receive
        self.sent = []
        self.closed = False
        self._near, self._far = socket.socketpair()
        # Something to read either way: on the failing socket so `select` wakes and the
        # recv below can raise, on the healthy one so the command gets its answer.
        self._far.sendall(b"x" if fail_on_receive else _CANNED_RESPONSE)

    def fileno(self):
        return self._near.fileno()

    def settimeout(self, timeout):
        self._near.settimeout(timeout)

    def gettimeout(self):
        return self._near.gettimeout()

    def sendall(self, payload):
        if self.fail_on_send:
            raise BrokenPipeError(32, "Broken pipe")
        self.sent.append(payload)

    def recv(self, *args, **kwargs):
        if self.fail_on_receive:
            raise ConnectionResetError(54, "Connection reset by peer")
        return self._near.recv(*args, **kwargs)

    def close(self):
        self.closed = True
        self._near.close()
        self._far.close()


def _connection_with(sockets, monkeypatch):
    """An AbletonConnection whose connect() hands out `sockets` in order."""
    connection = AbletonConnection()
    handed_out = []

    def fake_connect():
        if connection.sock is not None:
            return True
        if not sockets:
            return False
        connection.sock = sockets.pop(0)
        handed_out.append(connection.sock)
        return True

    monkeypatch.setattr(connection, "connect", fake_connect)
    return connection, handed_out


def test_a_send_that_never_reached_ableton_is_retried_once(monkeypatch):
    """The residual race the EOF check cannot close.

    If the peer goes away between validation and the send, nothing reached Ableton, so
    re-sending on a fresh connection cannot repeat an edit.
    """
    dead, alive = _FakeSocket(fail_on_send=True), _FakeSocket()
    connection, handed_out = _connection_with([dead, alive], monkeypatch)

    result = connection.send_command("get_session_info")

    assert result == {"ok": True}
    assert len(handed_out) == 2, "should have reconnected exactly once"
    assert alive.sent, "the retry should have sent the command on the fresh socket"


def test_a_state_modifying_command_is_also_retried_when_it_never_left(monkeypatch):
    """The gate is delivery, not the command name.

    `start_audio_capture` is as safe to retry as any read *provided* it never reached
    Ableton -- and a send that raised is exactly that proof. Gating on a
    modifying-command list instead would refuse this and would silently mis-handle any
    command added to the wire later without being added to the list.
    """
    dead, alive = _FakeSocket(fail_on_send=True), _FakeSocket()
    connection, handed_out = _connection_with([dead, alive], monkeypatch)

    assert connection.send_command("start_audio_capture") == {"ok": True}
    assert len(handed_out) == 2


def test_a_failure_after_the_send_is_not_retried(monkeypatch):
    """The other half of the gate, and the more important one.

    Once the command has left, a lost response is indistinguishable from a lost
    acknowledgement. Replaying `start_audio_capture` here would arm the track and start a
    second recording over the user's set.
    """
    half_sent, spare = _FakeSocket(fail_on_receive=True), _FakeSocket()
    connection, handed_out = _connection_with([half_sent, spare], monkeypatch)

    with pytest.raises(Exception) as excinfo:
        connection.send_command("start_audio_capture")

    assert "Connection to Ableton lost" in str(excinfo.value)
    assert len(handed_out) == 1, "must not reconnect and replay a command that may have applied"
    assert not spare.sent


def test_the_retry_is_not_repeated_when_the_replacement_also_fails(monkeypatch):
    """Two dead sockets in a row report the failure rather than recursing."""
    first, second = _FakeSocket(fail_on_send=True), _FakeSocket(fail_on_send=True)
    connection, handed_out = _connection_with([first, second], monkeypatch)

    with pytest.raises(Exception) as excinfo:
        connection.send_command("get_session_info")

    assert "Connection to Ableton lost" in str(excinfo.value)
    assert len(handed_out) == 2, "exactly one retry, then report"
