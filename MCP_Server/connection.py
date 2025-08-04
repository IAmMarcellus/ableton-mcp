import socket
import json
import logging
import platform
import time
import queue
import threading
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
    def get_connection(self, timeout: float = 5.0):
        """Get a connection from the pool with automatic return"""
        conn = None
        broken_conn = None  # Track broken connections separately
        try:
            conn = self.available_connections.get(timeout=timeout)
            logger.debug("Acquired connection from pool")
            
            # Test connection is still valid
            if not self._test_connection(conn):
                logger.warning("Connection failed validation, attempting to reconnect")
                if not conn.connect():
                    raise Exception("Failed to reconnect invalid connection")
            
            yield conn
            
        except queue.Empty:
            raise Exception(f"No available connections in pool (timeout after {timeout}s)")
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
            # Handle broken connection cleanup and replacement in a single lock acquisition
            replacement_conn = None
            needs_replacement = False
            
            if conn:
                # Only return connection to pool if it's still valid
                if self._test_connection(conn):
                    self.available_connections.put(conn)
                    logger.debug("Returned valid connection to pool")
                else:
                    logger.warning("Connection failed final validation, not returning to pool")
                    broken_conn = conn  # Mark for cleanup
                    needs_replacement = True
            elif broken_conn:
                # Connection was marked as broken in except block
                needs_replacement = True
            
            # Handle broken connection cleanup and replacement with single lock
            if broken_conn or needs_replacement:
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
                    # Remove broken connection from all_connections if it exists
                    if broken_conn:
                        try:
                            self.all_connections.remove(broken_conn)
                            logger.debug("Removed broken connection from pool")
                        except ValueError:
                            logger.debug("Broken connection not found in all_connections list")
                    
                    # Add replacement connection to all_connections if we created one
                    if replacement_conn:
                        self.all_connections.append(replacement_conn)
                        logger.info("Created replacement connection for pool")
                        # Put replacement connection in available queue (inside the lock to prevent race condition)
                        self.available_connections.put(replacement_conn)
    
    def _test_connection(self, conn: "AbletonConnection") -> bool:
        """Test if a connection is still valid"""
        original_timeout = None
        try:
            if conn.sock is None:
                return False
            
            # Store original timeout to restore it later
            original_timeout = conn.sock.gettimeout()
            
            # Use SO_ERROR to check for socket errors - more reliable than sending empty data
            conn.sock.settimeout(0.1)
            error = conn.sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
            if error != 0:
                # Restore original timeout before returning
                conn.sock.settimeout(original_timeout)
                return False
            
            # Additional check: try to get peer name to ensure connection is established
            conn.sock.getpeername()
            
            # Restore original timeout before returning
            conn.sock.settimeout(original_timeout)
            return True
        except:
            # Restore original timeout in case of exception
            try:
                if conn.sock is not None and original_timeout is not None:
                    conn.sock.settimeout(original_timeout)
            except:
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
                _connection_pool = AbletonConnectionPool(pool_size=4)
    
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

def get_ableton_connection():
    """Get a connection context manager from the pool"""
    return get_ableton_connection_pool().get_connection()

class LegacyConnectionWrapper:
    """Wrapper for legacy connections that ensures proper cleanup"""
    def __init__(self, connection, pool):
        self.connection = connection
        self.pool = pool
        self._returned = False
    
    def __getattr__(self, name):
        # Delegate all attribute access to the underlying connection
        return getattr(self.connection, name)
    
    def __del__(self):
        # Ensure connection is returned to pool when object is garbage collected
        self.return_to_pool()
    
    def return_to_pool(self):
        """Manually return the connection to the pool"""
        if not self._returned and self.connection:
            if self.pool._test_connection(self.connection):
                self.pool.available_connections.put(self.connection)
                logger.debug("Legacy connection returned to pool via manual return")
            else:
                logger.warning("Legacy connection failed validation, not returning to pool")
            self._returned = True

def get_ableton_connection_legacy():
    """Legacy function - now uses connection pooling internally
    
    WARNING: This function is deprecated and can cause connection leaks.
    Please migrate to using get_ableton_connection() which returns a context manager.
    
    If you must use this function, ensure you call return_to_pool() on the 
    returned connection when done, or use it in a with statement.
    """
    import warnings
    warnings.warn(
        "get_ableton_connection_legacy() is deprecated and may cause connection leaks. "
        "Use get_ableton_connection() which returns a context manager instead.",
        DeprecationWarning,
        stacklevel=2
    )
    
    pool = get_ableton_connection_pool()
    try:
        conn = pool.available_connections.get(timeout=2.0)
        # Wrap in a class that can return connection to pool
        return LegacyConnectionWrapper(conn, pool)
    except queue.Empty:
        raise Exception("No available connections in pool")

# Global connection instance for persistence - DEPRECATED but kept for compatibility
_ableton_connection = None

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
            logger.info(f"Using standard localhost connection")
            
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

    def receive_full_response(self, sock, buffer_size=8192):
        """Receive the complete response, potentially in multiple chunks"""
        chunks = []
        sock.settimeout(15.0)  # Increased timeout for operations that might take longer
        
        try:
            while True:
                try:
                    chunk = sock.recv(buffer_size)
                    if not chunk:
                        if not chunks:
                            raise Exception("Connection closed before receiving any data")
                        break
                    
                    chunks.append(chunk)
                    
                    # Check if we've received a complete JSON object
                    try:
                        data = b''.join(chunks)
                        json.loads(data.decode('utf-8'))
                        logger.info(f"Received complete response ({len(data)} bytes)")
                        return data
                    except json.JSONDecodeError:
                        # Incomplete JSON, continue receiving
                        continue
                except socket.timeout:
                    logger.warning("Socket timeout during chunked receive")
                    break
                except (ConnectionError, BrokenPipeError, ConnectionResetError) as e:
                    logger.error(f"Socket connection error during receive: {str(e)}")
                    raise
        except Exception as e:
            logger.error(f"Error during receive: {str(e)}")
            raise
            
        # If we get here, we either timed out or broke out of the loop
        if chunks:
            data = b''.join(chunks)
            logger.info(f"Returning data after receive completion ({len(data)} bytes)")
            try:
                json.loads(data.decode('utf-8'))
                return data
            except json.JSONDecodeError:
                raise Exception("Incomplete JSON response received")
        else:
            raise Exception("No data received")

    def send_command(self, command_type: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Send a command to Ableton and return the response"""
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
            "load_audio_sample", "load_simpler_with_sample", "arm_track", "start_recording", "stop_recording",
            "set_tempo", "fire_clip", "stop_clip", "start_playback", "stop_playback",
            "load_browser_item", "load_drum_kit", "set_device_parameter",
            "set_eq_band", "set_eq_global", "apply_eq_preset", "create_return_track",
            "set_send_level", "set_track_volume"
        ]
        
        try:
            logger.info(f"Sending command: {command_type} with params: {params}")
            
            # Send the command
            self.sock.sendall(json.dumps(command).encode('utf-8'))
            logger.info(f"Command sent, waiting for response...")
            
            # For state-modifying commands, add a small delay to give Ableton time to process
            if is_modifying_command:
                import time
                time.sleep(0.1)  # 100ms delay
            
            # Set timeout based on command type
            timeout = 15.0 if is_modifying_command else 10.0
            self.sock.settimeout(timeout)
            
            # Receive the response
            response_data = self.receive_full_response(self.sock)
            logger.info(f"Received {len(response_data)} bytes of data")
            
            # Parse the response
            response = json.loads(response_data.decode('utf-8'))
            logger.info(f"Response parsed, status: {response.get('status', 'unknown')}")
            
            if response.get("status") == "error":
                logger.error(f"Ableton error: {response.get('message')}")
                raise Exception(response.get("message", "Unknown error from Ableton"))
            
            # For state-modifying commands, add another small delay after receiving response
            if is_modifying_command:
                import time
                time.sleep(0.1)  # 100ms delay
            
            return response.get("result", {})
        except socket.timeout:
            logger.error("Socket timeout while waiting for response from Ableton")
            self.sock = None
            raise Exception("Timeout waiting for Ableton response")
        except (ConnectionError, BrokenPipeError, ConnectionResetError) as e:
            logger.error(f"Socket connection error: {str(e)}")
            self.sock = None
            raise Exception(f"Connection to Ableton lost: {str(e)}")
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON response from Ableton: {str(e)}")
            if 'response_data' in locals() and response_data:
                logger.error(f"Raw response (first 200 bytes): {response_data[:200]}")
            self.sock = None
            raise Exception(f"Invalid response from Ableton: {str(e)}")
        except Exception as e:
            logger.error(f"Error communicating with Ableton: {str(e)}")
            self.sock = None
            raise Exception(f"Communication error with Ableton: {str(e)}")
