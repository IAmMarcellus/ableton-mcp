"""Protect the set even during test collection. Only our own TCP listener may be dialed."""

import socket
from weakref import WeakSet

import pytest

_guard = pytest.MonkeyPatch()
_listeners: WeakSet[socket.socket] = WeakSet()


def _guard_socket_calls() -> None:
    _guard.delenv("ABLETON_MCP_LIVE", raising=False)
    # Never poll the host or append fake test events to an operator's local history.
    _guard.setenv("ABLETON_MCP_LOCAL_FEEDBACK", "0")
    _guard.setenv("ABLETON_MCP_LOCAL_DIAGNOSTICS", "0")
    bind = socket.socket.bind

    def bind_test_listener(sock, address):
        if sock.type != socket.SOCK_STREAM or address != ("127.0.0.1", 0):
            raise RuntimeError("Offline tests may only bind ephemeral loopback listeners")
        bind(sock, address)
        _listeners.add(sock)

    def restrict(connect):
        def dial(sock, address):
            if sock.type != socket.SOCK_STREAM or not any(
                peer.fileno() >= 0 and peer.getsockname() == address for peer in _listeners
            ):
                raise RuntimeError("Network access is disabled in the offline suite")
            return connect(sock, address)

        return dial

    def block_datagrams(*args, **kwargs):
        raise RuntimeError("Network access is disabled in the offline suite")

    _guard.setattr(socket.socket, "sendto", block_datagrams)
    if hasattr(socket.socket, "sendmsg"):
        _guard.setattr(socket.socket, "sendmsg", block_datagrams)
    _guard.setattr(socket.socket, "bind", bind_test_listener)
    _guard.setattr(socket.socket, "connect", restrict(socket.socket.connect))
    _guard.setattr(socket.socket, "connect_ex", restrict(socket.socket.connect_ex))


_guard_socket_calls()


def pytest_unconfigure():
    _guard.undo()
