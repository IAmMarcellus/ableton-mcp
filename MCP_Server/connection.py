import socket
import json
import logging
import platform
import queue
import threading
import os
import select
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Dict, Any, Optional
from .utils import get_ableton_connection_details

logger = logging.getLogger(__name__)

is_wsl = 'standard-wsl' in platform.uname().release.lower()

class AbletonConnectionPool:
    """Manages a pool of connections to Ableton Live for concurrent access"""
    
    def __init__(self, pool_size: int = 4):
        self.pool_size = pool_size
        self.available_connections = queue.Queue()
        self.all_connections = []
        self.lock = threading.Lock()
        # Track active request usage per-connection id(conn) -> {request_id, start_time}
        self.active_requests: Dict[int, Dict[str, Any]] = {}
        self._initialize_pool()
    
    def _initialize_pool(self):
        """Create initial pool of connections"""
        logger.info(f"Initializing connection pool with {self.pool_size} connections")
        
        for i in range(self.pool_size):
            try:
                conn = AbletonConnection()
                if conn.connect():
                    with self.lock:
                        self.all_connections.append(conn)
                    self.available_connections.put(conn)
                    logger.info(f"Connection {i+1}/{self.pool_size} established")
                else:
                    logger.warning(f"Failed to establish connection {i+1}/{self.pool_size}")
            except Exception as e:
                logger.error(f"Error creating connection {i+1}: {str(e)}")
        
        with self.lock:
            all_connections_count = len(self.all_connections)
        
        if all_connections_count == 0:
            raise Exception("Failed to establish any connections to Ableton Live")
        
        logger.info(f"Connection pool initialized with {all_connections_count} connections")
    
    @contextmanager
    def get_connection(self, timeout: float = 5.0, request_id: Optional[str] = None):
        """Get a connection from the pool with automatic return
        Optionally pass request_id for tracking.
        """
        conn = None
        broken_conn = None  # Track broken connections separately
        tracked_conn_id: Optional[int] = None
        try:
            conn = self.available_connections.get(timeout=timeout)
            logger.debug("Acquired connection from pool")
            # Track request usage
            if request_id:
                tracked_conn_id = id(conn)
                with self.lock:
                    self.active_requests[tracked_conn_id] = {
                        "request_id": request_id,
                        "start_time": time.time(),
                    }
            
            # Test connection is still valid
            if not self._test_connection(conn):
                logger.warning("Connection failed validation, attempting to reconnect")
                if not conn.connect():
                    raise Exception("Failed to reconnect invalid connection")
            
            yield conn
            
        except queue.Empty:
            raise Exception(
                f"No available connections in pool (timeout after {timeout}s). "
                f"Consider increasing the pool size via ABLETON_MCP_POOL_SIZE or reducing contention by making calls asynchronous."
            )
        except Exception as e:
            logger.error(f"Error using pooled connection: {str(e)}")
            # Try to reconnect the connection before returning it
            if conn:
                try:
                    conn.disconnect()
                    if not conn.connect():
                        logger.warning("Failed to reconnect invalid connection, marking as unusable")
                        broken_conn = conn  # Track broken connection for cleanup
                        conn = None  # Don't return broken connection to pool
                except Exception as reconnect_error:
                    logger.error(f"Failed to reconnect connection: {str(reconnect_error)}")
                    broken_conn = conn  # Track broken connection for cleanup
                    conn = None  # Don't return broken connection to pool
            raise
        finally:
            # Clear request tracking
            if tracked_conn_id is not None:
                with self.lock:
                    self.active_requests.pop(tracked_conn_id, None)
            # Handle broken connection cleanup and replacement
            replacement_conn = None
            needs_replacement = False
            final_validation_failed_conn = None  # Track separately from broken_conn
            
            if conn:
                # Only return connection to pool if it's still valid
                if self._test_connection(conn):
                    self.available_connections.put(conn)
                    logger.debug("Returned valid connection to pool")
                else:
                    logger.warning("Connection failed final validation, not returning to pool")
                    final_validation_failed_conn = conn  # Track separately to avoid overwriting broken_conn
                    needs_replacement = True
            elif broken_conn:
                # Connection was marked as broken in except block
                needs_replacement = True
            
            # Explicitly disconnect all broken connections to prevent resource leaks
            connections_to_disconnect = []
            if broken_conn:
                connections_to_disconnect.append(broken_conn)
            if final_validation_failed_conn and final_validation_failed_conn != broken_conn:
                connections_to_disconnect.append(final_validation_failed_conn)
            
            for conn_to_disconnect in connections_to_disconnect:
                try:
                    conn_to_disconnect.disconnect()
                    logger.debug("Explicitly disconnected broken connection")
                except Exception as e:
                    logger.warning(f"Error disconnecting broken connection: {str(e)}")
            
            # Handle broken connection cleanup and replacement with single lock
            if broken_conn or final_validation_failed_conn or needs_replacement:
                # Try to create replacement connection first (outside of lock)
                if needs_replacement:
                    try:
                        replacement_conn = AbletonConnection()
                        if not replacement_conn.connect():
                            replacement_conn = None
                            logger.warning("Failed to create replacement connection")
                    except Exception as e:
                        replacement_conn = None
                        logger.error(f"Error creating replacement connection: {str(e)}")
                
                # Now handle cleanup and replacement in single lock acquisition
                with self.lock:
                    # Remove broken connections from all_connections if they exist
                    for conn_to_remove in connections_to_disconnect:
                        try:
                            self.all_connections.remove(conn_to_remove)
                            logger.debug("Removed broken connection from pool")
                        except ValueError:
                            logger.debug("Broken connection not found in all_connections list")
                    
                    # Add replacement connection to all_connections if we created one
                    if replacement_conn:
                        self.all_connections.append(replacement_conn)
                        logger.info("Created replacement connection for pool")
                        # Put replacement connection in available queue (inside the lock to prevent race condition)
                        self.available_connections.put(replacement_conn)
                    elif needs_replacement:
                        # If we needed a replacement but couldn't create one, log the pool state
                        logger.warning(f"Pool size reduced due to failed replacement. Active connections: {len(self.all_connections)}")
    
    def _replace_broken_connection(self, broken_conn: "AbletonConnection") -> None:
        """Remove a broken connection and attempt to replace it with a fresh one."""
        try:
            broken_conn.disconnect()
        except Exception:
            pass
        replacement_conn = None
        try:
            replacement_conn = AbletonConnection()
            if not replacement_conn.connect():
                replacement_conn = None
        except Exception as e:
            logger.error(f"Error creating replacement connection: {e}")
            replacement_conn = None
        with self.lock:
            try:
                self.all_connections.remove(broken_conn)
            except ValueError:
                pass
            if replacement_conn:
                self.all_connections.append(replacement_conn)
                self.available_connections.put(replacement_conn)
                logger.info("Replaced broken connection in pool")
            else:
                logger.warning("Could not replace broken connection; pool size reduced")
    
    def _test_connection(self, conn: "AbletonConnection") -> bool:
        """Test if a connection is still valid"""
        original_timeout = None
        try:
            if conn.sock is None:
                return False
            
            # Store original timeout to restore it later
            original_timeout = conn.sock.gettimeout()
            
            # Quick health checks
            conn.sock.settimeout(0.1)
            # 1) SO_ERROR for pending errors
            error = conn.sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
            if error != 0:
                conn.sock.settimeout(original_timeout)
                return False
            # 2) fileno must be valid and socket writable (connected)
            try:
                _ = conn.sock.fileno()
            except Exception:
                conn.sock.settimeout(original_timeout)
                return False
            try:
                # Writable implies connected for TCP
                _, writable, _ = select.select([], [conn.sock], [], 0)
                if not writable:
                    conn.sock.settimeout(original_timeout)
                    return False
            except Exception:
                conn.sock.settimeout(original_timeout)
                return False
            # 3) getpeername succeeds for connected sockets
            conn.sock.getpeername()

            # 4) Not at EOF.
            #
            # This is the check that decides whether a pooled connection survives Live's
            # Remote Script reloading underneath it. When the script rebinds port 9877 it
            # closes the sockets it had accepted, leaving ours in CLOSE_WAIT -- where every
            # check above still passes: SO_ERROR is 0, the send buffer is still writable, and
            # the peer address is still known. The first write then succeeds into the buffer
            # and only a later one raises EPIPE, which is why this used to surface to the user
            # as "Connection to Ableton lost: [Errno 32] Broken pipe" from send_command rather
            # than as a connection that simply failed validation and got replaced.
            #
            # Nothing is outstanding on this socket at this point -- it is a request/response
            # protocol and we are between requests -- so anything readable is either EOF (the
            # peer is gone) or an unread response left behind by a command that timed out.
            # Reusing the second would answer the next command with the previous one's result,
            # so neither is reusable.
            readable, _, _ = select.select([conn.sock], [], [], 0)
            if readable:
                try:
                    peeked = conn.sock.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
                except BlockingIOError:
                    # select raced us and there is nothing pending after all; the socket is
                    # fine. Peeking cannot consume anything, so this is safe to shrug off.
                    peeked = None
                if peeked is not None:
                    conn.sock.settimeout(original_timeout)
                    return False

            # Restore original timeout before returning
            conn.sock.settimeout(original_timeout)
            return True
        except Exception:
            # Restore original timeout in case of exception
            try:
                if conn.sock is not None and original_timeout is not None:
                    conn.sock.settimeout(original_timeout)
            except Exception:
                pass  # Ignore errors when trying to restore timeout
            return False
    
    def close_all(self):
        """Close all connections in the pool"""
        logger.info("Closing all connections in pool")
        with self.lock:
            connections_to_close = self.all_connections.copy()
        
        for conn in connections_to_close:
            try:
                conn.disconnect()
            except Exception as e:
                logger.error(f"Error closing connection: {str(e)}")

    def get_pool_status(self) -> Dict[str, Any]:
        """Get current pool status for debugging"""
        with self.lock:
            total = len(self.all_connections)
            active = dict(self.active_requests)
        return {
            "total_connections": total,
            "available_connections": self.available_connections.qsize(),
            "in_use_connections": total - self.available_connections.qsize(),
            "active_requests": active,
        }

    def refresh_connection(self, conn: "AbletonConnection") -> None:
        """Periodically refresh connections to prevent stale sockets"""
        try:
            conn.disconnect()
            if not conn.connect():
                raise Exception("Failed to refresh connection")
        except Exception as e:
            logger.error(f"Error refreshing connection: {e}")
            raise

# Global connection pool instance
_connection_pool: Optional[AbletonConnectionPool] = None
_connection_pool_lock = threading.Lock()

def get_ableton_connection_pool():
    """Get or create the global connection pool"""
    global _connection_pool
    
    # Use double-checked locking pattern to prevent race conditions
    if _connection_pool is None:
        with _connection_pool_lock:
            # Check again after acquiring lock in case another thread created it
            if _connection_pool is None:
                # Allow pool size to be configured via environment variable
                # Default remains 4 if not specified
                try:
                    configured_size = int(os.getenv("ABLETON_MCP_POOL_SIZE", "4"))
                except ValueError:
                    configured_size = 4
                _connection_pool = AbletonConnectionPool(pool_size=configured_size)
    
    return _connection_pool

def reset_connection_pool():
    """Reset the global connection pool to None after proper cleanup"""
    global _connection_pool
    
    with _connection_pool_lock:
        if _connection_pool is not None:
            try:
                _connection_pool.close_all()
            except Exception as e:
                logger.error(f"Error closing connection pool during reset: {str(e)}")
            finally:
                _connection_pool = None
            logger.info("Global connection pool has been reset")

def get_ableton_connection(request_id: Optional[str] = None):
    """Get a connection context manager from the pool
    Timeout can be configured with ABLETON_MCP_POOL_TIMEOUT (seconds, float). Default 5.0s.
    """
    # Read timeout from env, fallback to default
    timeout_env = os.getenv("ABLETON_MCP_POOL_TIMEOUT", "5.0")
    try:
        timeout = float(timeout_env)
    except ValueError:
        timeout = 5.0
    return get_ableton_connection_pool().get_connection(timeout=timeout, request_id=request_id)

@dataclass
class AbletonConnection:
    sock: socket.socket = None
    _host: str = None
    _port: int = 9877
    
    def _get_connection_details(self):
        """Get the appropriate host and port based on environment"""
        host, port = get_ableton_connection_details(self._port, is_wsl=is_wsl)
        
        # Log the details for debugging
        if host != "localhost":
            logger.info(f"Detected WSL environment - using Windows host IP: {host}")
        else:
            logger.info("Using standard localhost connection")
            
        return host, port
    
    def connect(self) -> bool:
        """Connect to the Ableton Remote Script socket server"""
        if self.sock:
            return True
            
        host, port = self._get_connection_details()
        
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((host, port))
            logger.info(f"Connected to Ableton at {host}:{port}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to Ableton at {host}:{port}: {str(e)}")
            self.sock = None
            return False
    
    def disconnect(self):
        """Disconnect from the Ableton Remote Script"""
        if self.sock:
            try:
                self.sock.close()
            except Exception as e:
                logger.error(f"Error disconnecting from Ableton: {str(e)}")
            finally:
                self.sock = None

    def receive_full_response(self, sock, buffer_size=8192, max_total_seconds: float = 30.0):
        """Receive the complete response, potentially in multiple chunks.
        Uses select() to avoid blocking recv and enforces a hard max_total_seconds timeout.
        """
        chunks = []
        original_timeout = sock.gettimeout()
        sock.settimeout(2.0)  # Short per-op timeout; we enforce total deadline below
        start = time.monotonic()
        try:
            while True:
                # Enforce hard timeout
                if time.monotonic() - start > max_total_seconds:
                    raise TimeoutError("Exceeded maximum receive time")
                try:
                    # Wait up to 0.5s for readability to avoid blocking recv
                    readable, _, _ = select.select([sock], [], [], 0.5)
                    if not readable:
                        continue
                    chunk = sock.recv(buffer_size)
                    if not chunk:
                        if not chunks:
                            raise Exception("Connection closed before receiving any data")
                        break
                    chunks.append(chunk)
                    # Check for complete JSON
                    try:
                        data = b"".join(chunks)
                        json.loads(data.decode("utf-8"))
                        logger.info(f"Received complete response ({len(data)} bytes)")
                        return data
                    except json.JSONDecodeError:
                        continue
                except socket.timeout:
                    # Keep looping until total timeout; allow partial accumulation
                    continue
                except (ConnectionError, BrokenPipeError, ConnectionResetError) as e:
                    logger.error(f"Socket connection error during receive: {str(e)}")
                    raise
            # If we get here, loop ended (e.g., remote closed). Validate JSON if any
            if chunks:
                data = b"".join(chunks)
                logger.info(f"Returning data after receive completion ({len(data)} bytes)")
                try:
                    json.loads(data.decode("utf-8"))
                    return data
                except json.JSONDecodeError:
                    raise Exception("Incomplete JSON response received")
            else:
                raise Exception("No data received")
        except Exception as e:
            logger.error(f"Error during receive: {str(e)}")
            raise
        finally:
            try:
                sock.settimeout(original_timeout)
            except Exception:
                pass
        
    def send_command(self, command_type: str, params: Dict[str, Any] = None, max_total_seconds: float = 30.0,
                     _allow_reconnect_retry: bool = True) -> Dict[str, Any]:
        """Send a command to Ableton and return the response.

        `_allow_reconnect_retry` is internal: it is cleared on the one retry this method
        makes so a persistently dead connection cannot recurse.
        """
        if not self.sock and not self.connect():
            raise ConnectionError("Not connected to Ableton")
        
        command = {
            "type": command_type,
            "params": params or {}
        }
        
        # Check if this is a state-modifying command
        is_modifying_command = command_type in [
            "create_midi_track", "create_audio_track", "set_track_name",
            "create_clip", "add_notes_to_clip", "set_clip_name",
            "set_clip_program_change", "send_clip_program_change", "send_native_program_change",
            "inspect_clip_program_change_debug",
            "load_audio_sample", "load_simpler_with_sample", "arm_track", "start_recording", "stop_recording",
            "set_tempo", "fire_clip", "stop_clip", "start_playback", "stop_playback",
            "load_browser_item", "drum_rack_management", "set_device_parameter",
            "select_plugin_preset", "set_eq_band", "set_eq_global", "apply_eq_preset", "create_return_track",
            "set_send_level", "set_track_volume",
            "ensure_midi_program_change_bridge", "send_midi_program_change",
            "prepare_audio_capture", "start_audio_capture", "finish_audio_capture"
        ]
        
        # Whether the command has left this process. Gates the reconnect retry below: it is
        # the difference between "Ableton never saw this" and "Ableton may have applied it".
        command_sent = False

        try:
            logger.info(f"Sending command: {command_type} with params: {params}")

            # Ensure timeout applies to both send and receive phases
            self.sock.settimeout(8.0)

            # Send the command
            self.sock.sendall(json.dumps(command).encode('utf-8'))
            command_sent = True
            logger.info("Command sent, waiting for response...")
            
            # For state-modifying commands, add a small delay to give Ableton time to process
            if is_modifying_command:
                time.sleep(0.1)  # 100ms delay
            
            # Receive the response
            response_data = self.receive_full_response(self.sock, max_total_seconds=max_total_seconds)
            logger.info(f"Received {len(response_data)} bytes of data")
            
            # Parse the response
            response = json.loads(response_data.decode('utf-8'))
            logger.info(f"Response parsed, status: {response.get('status', 'unknown')}")
            
            if response.get("status") == "error":
                logger.error(f"Ableton error: {response.get('message')}")
                raise Exception(response.get("message", "Unknown error from Ableton"))
            
            # For state-modifying commands, add another small delay after receiving response
            if is_modifying_command:
                time.sleep(0.1)  # 100ms delay
            
            return response.get("result", {})
        except socket.timeout:
            logger.error("Socket timeout while waiting for response from Ableton")
            self.disconnect()
            raise Exception("Timeout waiting for Ableton response")
        except TimeoutError as e:
            logger.error(str(e))
            self.disconnect()
            raise Exception("Operation timed out")
        except (ConnectionError, BrokenPipeError, ConnectionResetError) as e:
            logger.error(f"Socket connection error: {str(e)}")
            self.disconnect()

            # A connection that died *before the command left this process* cost nothing but
            # the socket: Ableton never saw the request, so re-sending it once on a fresh
            # connection cannot repeat an edit, re-arm a track, or start a second recording.
            # That is the whole gate -- it is a proof about delivery, not a guess from the
            # command name, so it stays correct for commands added later that no
            # is_modifying_command list would know about.
            #
            # A failure *after* the send is deliberately not retried. The command may have
            # been applied and only the response lost, and replaying `start_audio_capture` or
            # `create_clip` in that state is worse than reporting the error.
            #
            # `_test_connection` should now catch the stale-pool case before we ever get here;
            # this covers the residual race where the peer closes between that check and this
            # send, which no amount of validation can close.
            if not command_sent and _allow_reconnect_retry:
                logger.warning(
                    f"{command_type} was never sent; reconnecting and retrying once"
                )
                if self.connect():
                    return self.send_command(
                        command_type,
                        params,
                        max_total_seconds=max_total_seconds,
                        _allow_reconnect_retry=False,
                    )
                logger.error("Reconnect failed; reporting the original connection loss")

            raise Exception(f"Connection to Ableton lost: {str(e)}")
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON response from Ableton: {str(e)}")
            if 'response_data' in locals() and response_data:
                logger.error(f"Raw response (first 200 bytes): {response_data[:200]}")
            self.disconnect()
            raise Exception(f"Invalid response from Ableton: {str(e)}")
        except Exception as e:
            logger.error(f"Error communicating with Ableton: {str(e)}")
            self.disconnect()
            raise Exception(f"Communication error with Ableton: {str(e)}")
