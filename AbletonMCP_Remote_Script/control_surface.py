"""Lifecycle of the control surface loaded by Ableton Live."""

import logging
import socket
import threading
import uuid
from contextlib import suppress
from typing import TYPE_CHECKING, Optional, Set, TypeVar

from _Framework.ControlSurface import ControlSurface

from .audio_capture import AudioCaptureMixin
from .automation import AutomationMixin
from .browser import BrowserMixin
from .device import DeviceMixin
from .dispatch import process_command
from .drum_rack import DrumRackMixin
from .host import Payload
from .midi_program_change import MidiProgramChangeMixin
from .production_core import Identities
from .scheduling import MAX_PENDING, MainThreadQueue
from .session import SessionMixin
from .track import TrackMixin
from .transport import handle_client
from .utils import get_ableton_connection_details

if TYPE_CHECKING:
    from typing_extensions import override
else:
    _Method = TypeVar("_Method")

    def override(method: _Method) -> _Method:
        """Compatibility with Live interpreters predating typing.override."""
        return method


HOST, DEFAULT_PORT = get_ableton_connection_details()
_LOG = logging.getLogger(__name__)


class AbletonMCP(
    ControlSurface,
    SessionMixin,
    TrackMixin,
    DeviceMixin,
    BrowserMixin,
    DrumRackMixin,
    AutomationMixin,
    AudioCaptureMixin,
    MidiProgramChangeMixin,
):
    """AbletonMCP Remote Script for Ableton Live - Modular Version"""

    def __init__(self, c_instance: object) -> None:
        """Initialize the control surface"""
        ControlSurface.__init__(self, c_instance)
        self.log_message("AbletonMCP Remote Script initializing...")

        # Socket server for communication
        self.server: Optional[socket.socket] = None
        self._clients: Set[socket.socket] = set()
        self._client_lock = threading.Lock()
        self._command_queue = MainThreadQueue(self.log_message)
        self._production_instance = uuid.uuid4().hex
        self._production_identities: Optional[Identities] = None
        self.server_thread: Optional[threading.Thread] = None
        self.running = False

        # Event for graceful shutdown signaling
        self.shutdown_event = threading.Event()

        # Cache the song reference for easier access
        self._song = self.song()
        self._browser_uri_cache = {}

        # Start the socket server
        self.start_server()

        self.log_message("AbletonMCP initialized")

        # Show a message in Ableton
        self.show_message("AbletonMCP: Listening for commands on port " + str(DEFAULT_PORT))

    @override
    def update_display(self) -> None:
        super().update_display()
        self._command_queue.tick()

    @override
    def disconnect(self) -> None:
        """Called when Ableton closes or the control surface is removed"""
        self.log_message("AbletonMCP disconnecting...")
        self.running = False

        from .observer import stop_observing

        self.shutdown_event.set()
        self._command_queue.shutdown()
        stop_observing(self)
        self._production_identities = None
        self._browser_uri_cache.clear()
        if self.server:
            with suppress(OSError):
                self.server.close()

        # Wake idle readers. Never join workers on the Live thread.
        with self._client_lock:
            clients = tuple(self._clients)
        for client in clients:
            with suppress(OSError):
                client.shutdown(socket.SHUT_RDWR)
            with suppress(OSError):
                client.close()
        ControlSurface.disconnect(self)
        self.log_message("AbletonMCP disconnected")

    def start_server(self) -> None:
        """Start the socket server in a separate thread"""
        try:
            self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server.bind((HOST, DEFAULT_PORT))
            self.server.listen(5)  # Allow up to 5 pending connections

            self.running = True
            self.server_thread = threading.Thread(target=self._server_thread)
            self.server_thread.daemon = True
            self.server_thread.start()

            self.log_message("Server started on port " + str(DEFAULT_PORT))
        except (OSError, RuntimeError) as e:
            self.log_message("Error starting server: " + str(e))
            self.show_message("AbletonMCP: Error starting server - " + str(e))

    def _server_thread(self) -> None:
        """Server thread implementation - handles client connections"""
        server = self.server
        if server is None:
            return
        server.settimeout(1.0)
        while not self.shutdown_event.is_set():
            try:
                client, _ = server.accept()
            except socket.timeout:
                continue
            except OSError:
                if not self.shutdown_event.is_set():
                    _LOG.warning("Error accepting Live client")
                break
            with self._client_lock:
                if self.shutdown_event.is_set() or len(self._clients) >= MAX_PENDING:
                    client.close()
                    continue
                self._clients.add(client)
            try:
                threading.Thread(target=self._handle_client, args=(client,), daemon=True).start()
            except RuntimeError:
                self._release_client(client)
                client.close()

    def _release_client(self, client: socket.socket) -> None:
        with self._client_lock:
            self._clients.discard(client)

    def _handle_client(self, client: socket.socket) -> None:
        try:
            handle_client(
                client,
                self.shutdown_event,
                lambda command: process_command(self, command, client),
                _LOG.debug,
            )
        finally:
            self._release_client(client)

    def _process_command(self, command: Payload) -> Payload:
        return process_command(self, command)
