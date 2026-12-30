"""Lease connections for complete operations and replace stale sockets."""

import logging
import queue
import select
import socket
import threading
import time
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from ableton_mcp.transport.connection import AbletonConnection
from ableton_mcp.transport.protocol import ConnectionLost, TransportError

logger = logging.getLogger(__name__)


class PoolTimeout(TransportError):
    """There are no free pool slots."""


class AbletonConnectionPool:
    def __init__(self, pool_size: int = 4) -> None:
        self.pool_size = pool_size
        self.available_connections: queue.Queue[AbletonConnection] = queue.Queue()
        self.all_connections: list[AbletonConnection] = []
        self.lock = threading.Lock()
        self.active_requests: dict[int, dict[str, str | float]] = {}
        self._closed = False
        self._initialize_pool()

    def _initialize_pool(self) -> None:
        for _ in range(self.pool_size):
            connection = AbletonConnection()
            if connection.connect():
                self.all_connections.append(connection)
                self.available_connections.put(connection)
        if not self.all_connections:
            raise ConnectionLost("Failed to establish any connections to Ableton Live")

    @contextmanager
    def get_connection(
        self, timeout: float = 5.0, request_id: str | None = None
    ) -> Generator[AbletonConnection, None, None]:
        """Lease exactly one slot, even when acquisition or communication fails."""
        try:
            conn = self.available_connections.get(timeout=timeout)
        except queue.Empty as exc:
            raise PoolTimeout(
                f"No available connections in pool (timeout after {timeout}s)"
            ) from exc
        with self.lock:
            if self._closed:
                raise ConnectionLost("Connection pool is closed")
            if request_id:
                self.active_requests[id(conn)] = {
                    "request_id": request_id,
                    "start_time": time.time(),
                }
        try:
            if not self._test_connection(conn):
                self.refresh_connection(conn)
            yield conn
        finally:
            self._release(conn)

    def _release(self, conn: AbletonConnection) -> None:
        with self.lock:
            self.active_requests.pop(id(conn), None)
            if self._closed:
                conn.disconnect()
                return
            if self._test_connection(conn):
                self.available_connections.put(conn)
                return
        self._replace_broken_connection(conn)

    def _replace_broken_connection(self, broken_conn: AbletonConnection) -> None:
        broken_conn.disconnect()
        replacement = AbletonConnection()
        # Make a fresh attempt outside the pool lock. Keep the slot if Live is
        # restarting so the next checkout can recover without restarting MCP.
        if not replacement.connect():
            logger.warning("Connection unavailable, will reconnect on next checkout")
        with self.lock:
            if self._closed or broken_conn not in self.all_connections:
                replacement.disconnect()
                return
            self.all_connections.remove(broken_conn)
            self.all_connections.append(replacement)
            self.available_connections.put(replacement)

    @staticmethod
    def _test_connection(conn: AbletonConnection) -> bool:
        sock = conn.sock
        if sock is None:
            return False
        try:
            if sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR):
                return False
            sock.getpeername()
            readable, writable, _ = select.select([sock], [sock], (), 0)
        except (OSError, ValueError):
            return False
        # A TCP socket in CLOSE_WAIT remains writable with SO_ERROR == 0.
        # Between requests readability means either EOF or an old reply.
        # Neither can safely serve the next request.
        return bool(writable) and not readable

    def close_all(self) -> None:
        with self.lock:
            self._closed = True
            connections = self.all_connections.copy()
            self.all_connections.clear()
            self.active_requests.clear()
            while not self.available_connections.empty():
                try:
                    self.available_connections.get_nowait()
                except queue.Empty:
                    break
        for conn in connections:
            conn.disconnect()

    def get_pool_status(self) -> dict[str, Any]:
        with self.lock:
            total = len(self.all_connections)
            available = self.available_connections.qsize()
            return {
                "total_connections": total,
                "available_connections": available,
                "in_use_connections": total - available,
                "active_requests": dict(self.active_requests),
            }

    def refresh_connection(self, conn: AbletonConnection) -> None:
        conn.disconnect()
        if not conn.connect():
            raise ConnectionLost("Failed to refresh connection")
