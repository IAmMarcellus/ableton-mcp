# AbletonMCP Remote Script - Modular Version
from __future__ import absolute_import, print_function, unicode_literals

from _Framework.ControlSurface import ControlSurface
import socket
import json
import threading
import traceback
from typing import Tuple

# Change queue import for Python 2
try:
    import Queue as queue  # Python 2
except ImportError:
    import queue  # Python 3

# Import our modular components
from .session import SessionMixin
from .track import TrackMixin
from .device import DeviceMixin
from .browser import BrowserMixin

def get_ableton_connection_details(port: int = 9877) -> Tuple[str, int]:
    """Get the appropriate host and port for Ableton connection based on environment
    
    Args:
        port: The port to use (default: 9877)
        
    Returns:
        Tuple of (host, port) - host will be localhost for standard environments,
        or the WSL host IP for Windows environments connecting to WSL
    """
    import socket
    import platform
    
    # Check if we're running on Windows (where Ableton Live runs)
    if platform.system() == "Windows":
        # When Ableton runs on Windows, it needs to connect to the MCP server in WSL
        # Try common WSL IP addresses
        potential_hosts = [
            "172.25.64.1",    # Your specific WSL gateway
            "172.20.240.1",   # Common WSL2 gateway
            "172.16.0.1",     # Another common WSL2 gateway
            "localhost"       # Fallback
        ]
        
        # Test connectivity to find the working host
        for host in potential_hosts:
            try:
                # Quick connection test
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(1)  # 1 second timeout
                result = sock.connect_ex((host, port))
                sock.close()
                if result == 0:  # Connection successful
                    return host, port
            except Exception:
                continue
        
        # If no connection works, return the most likely candidate
        return "172.25.64.1", port
    else:
        # Running on Linux/WSL - use localhost
        return "localhost", port

# Constants for socket communication
HOST, DEFAULT_PORT = get_ableton_connection_details()


def create_instance(c_instance):
    """Create and return the AbletonMCP script instance"""
    return AbletonMCP(c_instance)


class AbletonMCP(ControlSurface, SessionMixin, TrackMixin, DeviceMixin, BrowserMixin):
    """AbletonMCP Remote Script for Ableton Live - Modular Version"""
    
    def __init__(self, c_instance):
        """Initialize the control surface"""
        ControlSurface.__init__(self, c_instance)
        self.log_message("AbletonMCP Remote Script initializing...")
        
        # Socket server for communication
        self.server = None
        self.client_threads = []
        self.server_thread = None
        self.running = False
        
        # Cache the song reference for easier access
        self._song = self.song()
        
        # Start the socket server
        self.start_server()
        
        self.log_message("AbletonMCP initialized")
        
        # Show a message in Ableton
        self.show_message("AbletonMCP: Listening for commands on port " + str(DEFAULT_PORT))
    
    def disconnect(self):
        """Called when Ableton closes or the control surface is removed"""
        self.log_message("AbletonMCP disconnecting...")
        self.running = False
        
        # Stop the server
        if self.server:
            try:
                self.server.close()
            except:
                pass
        
        # Wait for the server thread to exit
        if self.server_thread and self.server_thread.is_alive():
            self.server_thread.join(1.0)
            
        # Clean up any client threads
        for client_thread in self.client_threads[:]:
            if client_thread.is_alive():
                # We don't join them as they might be stuck
                self.log_message("Client thread still alive during disconnect")
        
        ControlSurface.disconnect(self)
        self.log_message("AbletonMCP disconnected")
    
    def start_server(self):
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
        except Exception as e:
            self.log_message("Error starting server: " + str(e))
            self.show_message("AbletonMCP: Error starting server - " + str(e))
    
    def _server_thread(self):
        """Server thread implementation - handles client connections"""
        try:
            self.log_message("Server thread started")
            # Set a timeout to allow regular checking of running flag
            self.server.settimeout(1.0)
            
            while self.running:
                try:
                    client, addr = self.server.accept()
                    self.log_message("Client connected from " + str(addr))
                    
                    # Create a new thread to handle this client
                    client_thread = threading.Thread(target=self._handle_client, args=(client,))
                    client_thread.daemon = True
                    client_thread.start()
                    
                    # Keep track of client threads
                    self.client_threads.append(client_thread)
                    
                    # Clean up finished threads
                    self.client_threads = [t for t in self.client_threads if t.is_alive()]
                    
                except socket.timeout:
                    # Timeout is expected, just continue the loop
                    continue
                except Exception as e:
                    if self.running:  # Only log if we're still supposed to be running
                        self.log_message("Error accepting client connection: " + str(e))
                    break
                    
        except Exception as e:
            self.log_message("Server thread error: " + str(e))
        finally:
            self.log_message("Server thread stopped")
    
    def _handle_client(self, client):
        """Handle communication with a connected client"""
        try:
            # Set a timeout for client operations
            client.settimeout(30.0)
            
            while self.running:
                try:
                    # Receive data from client
                    data = client.recv(4096)
                    if not data:
                        break
                    
                    # Decode the JSON command
                    try:
                        command = json.loads(data.decode('utf-8'))
                    except (json.JSONDecodeError, UnicodeDecodeError) as e:
                        self.log_message("Invalid JSON received: " + str(e))
                        response = {"error": "Invalid JSON: " + str(e)}
                        client.send(json.dumps(response).encode('utf-8'))
                        continue
                    
                    # Process the command
                    response = self._process_command(command)
                    
                    # Send response back to client
                    response_json = json.dumps(response)
                    client.send(response_json.encode('utf-8'))
                    
                except socket.timeout:
                    # Client timeout, close connection
                    self.log_message("Client connection timed out")
                    break
                except socket.error as e:
                    self.log_message("Client socket error: " + str(e))
                    break
                except Exception as e:
                    self.log_message("Error handling client: " + str(e))
                    self.log_message(traceback.format_exc())
                    try:
                        error_response = {"error": "Server error: " + str(e)}
                        client.send(json.dumps(error_response).encode('utf-8'))
                    except:
                        pass
                    break
                    
        except Exception as e:
            self.log_message("Client handler error: " + str(e))
        finally:
            try:
                client.close()
            except:
                pass
            self.log_message("Client disconnected")
    
    def _process_command(self, command):
        """Process a command from the client and return a response"""
        try:
            command_name = command.get("command")
            args = command.get("args", {})
            
            if not command_name:
                return {"error": "No command specified"}
            
            # Use a queue to get the result from the main thread
            result_queue = queue.Queue()
            
            def main_thread_task():
                try:
                    # Route commands to appropriate methods from mixins
                    if command_name == "get_session_info":
                        result = self._get_session_info()
                    elif command_name == "set_tempo":
                        result = self._set_tempo(args.get("tempo"))
                    elif command_name == "start_playback":
                        result = self._start_playback()
                    elif command_name == "stop_playback":
                        result = self._stop_playback()
                    elif command_name == "get_track_info":
                        result = self._get_track_info(args.get("track_index"))
                    elif command_name == "create_midi_track":
                        result = self._create_midi_track(args.get("index", -1))
                    elif command_name == "create_return_track":
                        result = self._create_return_track()
                    elif command_name == "set_track_name":
                        result = self._set_track_name(args.get("track_index"), args.get("name"))
                    elif command_name == "set_track_volume":
                        result = self._set_track_volume(args.get("track_index"), args.get("value"))
                    elif command_name == "create_clip":
                        result = self._create_clip(args.get("track_index"), args.get("clip_index"), args.get("length", 4.0))
                    elif command_name == "add_notes_to_clip":
                        result = self._add_notes_to_clip(args.get("track_index"), args.get("clip_index"), args.get("notes"))
                    elif command_name == "set_clip_name":
                        result = self._set_clip_name(args.get("track_index"), args.get("clip_index"), args.get("name"))
                    elif command_name == "fire_clip":
                        result = self._fire_clip(args.get("track_index"), args.get("clip_index"))
                    elif command_name == "stop_clip":
                        result = self._stop_clip(args.get("track_index"), args.get("clip_index"))
                    elif command_name == "set_send_level":
                        result = self._set_send_level(args.get("track_index"), args.get("send_index"), args.get("value"))
                    elif command_name == "get_device_parameters":
                        result = self._get_device_parameters(args.get("track_index"), args.get("device_index"))
                    elif command_name == "set_device_parameter":
                        result = self._set_device_parameter(
                            args.get("track_index"), args.get("device_index"),
                            args.get("parameter_name"), args.get("parameter_index"), args.get("value")
                        )
                    elif command_name == "set_eq_band":
                        result = self._set_eq_band(
                            args.get("track_index"), args.get("device_index"), args.get("band_index"),
                            args.get("frequency"), args.get("gain"), args.get("q"), args.get("filter_type")
                        )
                    elif command_name == "set_eq_global":
                        result = self._set_eq_global(
                            args.get("track_index"), args.get("device_index"),
                            args.get("scale"), args.get("mode"), args.get("oversampling")
                        )
                    elif command_name == "apply_eq_preset":
                        result = self._apply_eq_preset(args.get("track_index"), args.get("device_index"), args.get("preset_type"))
                    elif command_name == "get_browser_tree":
                        result = self.get_browser_tree(args.get("category_type", "all"))
                    elif command_name == "get_browser_items_at_path":
                        result = self.get_browser_items_at_path(args.get("path"))
                    elif command_name == "load_browser_item":
                        result = self._load_browser_item(args.get("track_index"), args.get("item_uri"))
                    else:
                        result = {"error": "Unknown command: " + command_name}
                    
                    result_queue.put({"success": True, "result": result})
                except Exception as e:
                    error_msg = "Error executing command '" + command_name + "': " + str(e)
                    self.log_message(error_msg)
                    self.log_message(traceback.format_exc())
                    result_queue.put({"success": False, "error": error_msg})
            
            # Schedule the task to run on the main thread
            self.schedule_message(1, main_thread_task)
            
            # Wait for the result with a timeout
            try:
                result = result_queue.get(timeout=10.0)  # 10 second timeout
                if result["success"]:
                    return result["result"]
                else:
                    return {"error": result["error"]}
            except queue.Empty:
                return {"error": "Command timed out"}
                
        except Exception as e:
            error_msg = "Error processing command: " + str(e)
            self.log_message(error_msg)
            self.log_message(traceback.format_exc())
            return {"error": error_msg}
