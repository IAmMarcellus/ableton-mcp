"""Lifecycle of the control surface loaded by Ableton Live."""

import socket
import threading
from typing import TYPE_CHECKING, List, Optional, TypeVar

from .audio_capture import AudioCaptureMixin
from .automation import AutomationMixin
from .browser import BrowserMixin
from .device import DeviceMixin
from .dispatch import process_command
from .drum_rack import DrumRackMixin
from .host import Payload
from .midi_program_change import MidiProgramChangeMixin
from .session import SessionMixin
from .track import TrackMixin
from .transport import handle_client
from .utils import get_ableton_connection_details

if TYPE_CHECKING:
    from typing_extensions import override

    from .host import ControlSurface
else:
    from _Framework.ControlSurface import ControlSurface

    _Method = TypeVar("_Method")

    def override(method: _Method) -> _Method:
        """Compatibility with Live interpreters predating typing.override."""
        return method


HOST, DEFAULT_PORT = get_ableton_connection_details()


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
        self.client_threads: List[threading.Thread] = []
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
    def disconnect(self) -> None:
        """Called when Ableton closes or the control surface is removed"""
        self.log_message("AbletonMCP disconnecting...")
        self.running = False

        # Signal all threads to shutdown gracefully
        self.shutdown_event.set()
        if hasattr(self, "_browser_uri_cache"):
            self._browser_uri_cache.clear()

        # Stop the server
        if self.server:
            try:
                self.server.close()
            except OSError:
                pass

        # Wait for the server thread to exit
        if self.server_thread and self.server_thread.is_alive():
            self.server_thread.join(2.0)  # Slightly longer timeout
            if self.server_thread.is_alive():
                self.log_message("Warning: Server thread did not exit cleanly")

        # Join all client threads with timeout
        for client_thread in self.client_threads[:]:
            if client_thread.is_alive():
                client_thread.join(1.0)  # Give them time to cleanup
                if client_thread.is_alive():
                    self.log_message("Warning: Client thread did not exit cleanly")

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
        try:
            self.log_message("Server thread started")
            # Set a timeout to allow regular checking of running flag and shutdown event
            server = self.server
            if server is None:
                return
            server.settimeout(1.0)

            while self.running and not self.shutdown_event.is_set():
                try:
                    client, addr = server.accept()
                    self.log_message("Client connected from " + str(addr))

                    # Create a new thread to handle this client (no longer daemon)
                    client_thread = threading.Thread(target=self._handle_client, args=(client,))
                    client_thread.start()

                    # Keep track of client threads
                    self.client_threads.append(client_thread)

                    # More aggressive cleanup of finished threads
                    self.client_threads = [t for t in self.client_threads if t.is_alive()]

                except socket.timeout:
                    # Timeout is expected, just continue the loop to check shutdown event
                    continue
                except (OSError, RuntimeError) as e:
                    if (
                        self.running and not self.shutdown_event.is_set()
                    ):  # Only log if we're still supposed to be running
                        self.log_message("Error accepting client connection: " + str(e))
                    break

        except (OSError, RuntimeError) as e:
            self.log_message("Server thread error: " + str(e))
        finally:
            self.log_message("Server thread stopped")

    def _handle_client(self, client: socket.socket) -> None:
        handle_client(client, self.shutdown_event, self._process_command, self.log_message)

    def _process_command(self, command: Payload) -> Payload:
        return process_command(self, command)
