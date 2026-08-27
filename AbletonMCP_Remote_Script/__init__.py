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
from .drum_rack import DrumRackMixin
from .automation import AutomationMixin
from .audio_capture import AudioCaptureMixin
from .midi_program_change import MidiProgramChangeMixin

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
DEFAULT_MAIN_THREAD_TIMEOUT = 10.0
AUDIO_CAPTURE_MAIN_THREAD_TIMEOUT = 25.0
BROWSER_LOAD_MAIN_THREAD_TIMEOUT = 30.0
MAIN_THREAD_COMMAND_TIMEOUTS = {
    "start_audio_capture": AUDIO_CAPTURE_MAIN_THREAD_TIMEOUT,
    "finish_audio_capture": AUDIO_CAPTURE_MAIN_THREAD_TIMEOUT,
    "load_browser_item": BROWSER_LOAD_MAIN_THREAD_TIMEOUT,
    "drum_rack_management": BROWSER_LOAD_MAIN_THREAD_TIMEOUT,
}


def create_instance(c_instance):
    """Create and return the AbletonMCP script instance"""
    return AbletonMCP(c_instance)


class AbletonMCP(ControlSurface, SessionMixin, TrackMixin, DeviceMixin, BrowserMixin, DrumRackMixin, AutomationMixin, AudioCaptureMixin, MidiProgramChangeMixin):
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
    
    def disconnect(self):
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
            except:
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
            # Set a timeout to allow regular checking of running flag and shutdown event
            self.server.settimeout(1.0)
            
            while self.running and not self.shutdown_event.is_set():
                try:
                    client, addr = self.server.accept()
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
                except Exception as e:
                    if self.running and not self.shutdown_event.is_set():  # Only log if we're still supposed to be running
                        self.log_message("Error accepting client connection: " + str(e))
                    break
                    
        except Exception as e:
            self.log_message("Server thread error: " + str(e))
        finally:
            self.log_message("Server thread stopped")
    
    def _handle_client(self, client):
        """Handle communication with a connected client"""
        try:
            # Set a shorter timeout to check shutdown event more frequently
            client.settimeout(5.0)
            
            while self.running and not self.shutdown_event.is_set():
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
                    # Timeout is expected, continue to check shutdown event
                    continue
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
            # Ensure client is always closed
            try:
                client.close()
            except:
                pass
            self.log_message("Client disconnected")
    
    def _process_command(self, command):
        """Process a command from the client and return a response"""
        command_type = command.get("type", "")
        params = command.get("params", {})
        
        # Initialize response
        response = {
            "status": "success",
            "result": {}
        }
        
        try:
            # Route the command to the appropriate handler
            if command_type == "get_session_info":
                response["result"] = self._get_session_info()
            elif command_type == "get_group_info":
                track_index = params.get("track_index", 0)
                response["result"] = self._get_group_info(track_index)
            elif command_type == "get_track_info":
                track_index = params.get("track_index", 0)
                response["result"] = self._get_track_info(track_index)
            elif command_type == "get_notes":
                track_index = params.get("track_index", 0)
                clip_index = params.get("clip_index", 0)
                response["result"] = self._get_notes_from_clip(track_index, clip_index)
            # Read-only arrangement clip commands
            elif command_type == "get_arrangement_clips":
                track_index = params.get("track_index", 0)
                response["result"] = self._get_arrangement_clips(track_index)
            elif command_type == "get_arrangement_clip_notes":
                track_index = params.get("track_index", 0)
                clip_index = params.get("clip_index", 0)
                response["result"] = self._get_arrangement_clip_notes(track_index, clip_index)
            elif command_type == "get_cue_points":
                response["result"] = self._get_cue_points()
            # Commands that modify Live's state should be scheduled on the main thread
            elif command_type in ["create_midi_track", "create_audio_track", "set_track_name", 
                                 "create_clip", "add_notes_to_clip", "remove_notes_extended", "set_clip_name", "set_clip_length", "set_clip_loop", "set_clip_program_change", "send_clip_program_change", "send_native_program_change", "inspect_clip_program_change_debug", "fire_clip", "stop_clip",
                                 "load_audio_sample", "load_simpler_with_sample", "arm_track", "start_recording", "stop_recording",
                                 "set_tempo", "fire_clip", "stop_clip",
                                 "start_playback", "stop_playback", "load_browser_item", "drum_rack_management", "create_return_track", "set_send_level", "set_track_volume",
                                 "set_device_parameter", "select_plugin_preset", "set_eq_band", "set_eq_global", "apply_eq_preset",
                                 "set_track_monitoring", "set_track_input_routing", "set_sidechain_routing",
                                 "set_clip_envelope", "clear_clip_envelope", "set_arrangement_automation", "clear_arrangement_automation",
                                 "start_automation_recording", "stop_automation_recording", "draw_automation_curve", "add_automation_points",
                                 "group_tracks", "ungroup_tracks",
                                 "create_arrangement_midi_clip", "duplicate_clip_to_arrangement",
                                 "add_notes_to_arrangement_clip", "remove_arrangement_clip_notes",
                                 "delete_arrangement_clip", "set_arrangement_clip_name",
                                 "set_song_time", "jump_by", "jump_to_cue_point",
                                 "continue_playing", "set_loop_range", "set_loop_enabled",
                                 "prepare_audio_capture", "start_audio_capture", "finish_audio_capture",
                                 "ensure_midi_program_change_bridge", "send_midi_program_change"]:
                # Use a thread-safe approach with a response queue
                response_queue = queue.Queue()
                
                # Define a function to execute on the main thread
                def main_thread_task():
                    try:
                        result = None
                        if command_type == "create_midi_track":
                            index = params.get("index", -1)
                            result = self._create_midi_track(index)
                        elif command_type == "create_audio_track":
                            index = params.get("index", -1)
                            result = self._create_audio_track(index)
                        elif command_type == "set_track_name":
                            track_index = params.get("track_index", 0)
                            name = params.get("name", "")
                            result = self._set_track_name(track_index, name)
                        elif command_type == "create_clip":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            length = params.get("length", 4.0)
                            result = self._create_clip(track_index, clip_index, length)
                        elif command_type == "add_notes_to_clip":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            notes = params.get("notes", [])
                            result = self._add_notes_to_clip(track_index, clip_index, notes)
                        elif command_type == "remove_notes_extended":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            from_time = params.get("from_time", 0.0)
                            time_span = params.get("time_span", 1e9)
                            from_pitch = params.get("from_pitch", 0)
                            pitch_span = params.get("pitch_span", 128)
                            result = self._remove_notes_extended(track_index, clip_index, from_time, time_span, from_pitch, pitch_span)
                        elif command_type == "set_clip_name":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            name = params.get("name", "")
                            result = self._set_clip_name(track_index, clip_index, name)
                        elif command_type == "set_clip_length":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            length = params.get("length", 4.0)
                            result = self._set_clip_length(track_index, clip_index, length)
                        elif command_type == "set_clip_loop":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            loop = params.get("loop", True)
                            result = self._set_clip_loop(track_index, clip_index, loop)
                        elif command_type == "set_clip_program_change":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            result = self._set_clip_program_change(track_index, clip_index, params)
                        elif command_type == "send_clip_program_change":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            result = self._send_clip_program_change(track_index, clip_index, params)
                        elif command_type == "send_native_program_change":
                            result = self._send_native_program_change(params)
                        elif command_type == "inspect_clip_program_change_debug":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            result = self._inspect_clip_program_change_debug(track_index, clip_index)
                        elif command_type == "load_audio_sample":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            sample_path = params.get("sample_path", "")
                            result = self._load_audio_sample(track_index, clip_index, sample_path)
                        elif command_type == "load_simpler_with_sample":
                            track_index = params.get("track_index", 0)
                            sample_path = params.get("sample_path", "")
                            device_type = params.get("device_type", "Simpler")
                            result = self._load_simpler_with_sample(track_index, sample_path, device_type)
                        elif command_type == "arm_track":
                            track_index = params.get("track_index", 0)
                            arm_state = params.get("arm_state", True)
                            result = self._arm_track(track_index, arm_state)
                        elif command_type == "start_recording":
                            result = self._start_recording()
                        elif command_type == "stop_recording":
                            result = self._stop_recording()
                        elif command_type == "prepare_audio_capture":
                            result = self._prepare_audio_capture(params)
                        elif command_type == "start_audio_capture":
                            result = self._start_audio_capture(params)
                        elif command_type == "finish_audio_capture":
                            result = self._finish_audio_capture(params)
                        elif command_type == "ensure_midi_program_change_bridge":
                            result = self._ensure_midi_program_change_bridge(params)
                        elif command_type == "send_midi_program_change":
                            result = self._send_midi_program_change(params)
                        elif command_type == "set_tempo":
                            tempo = params.get("tempo", 120.0)
                            result = self._set_tempo(tempo)
                        elif command_type == "fire_clip":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            result = self._fire_clip(track_index, clip_index)
                        elif command_type == "stop_clip":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            result = self._stop_clip(track_index, clip_index)
                        elif command_type == "start_playback":
                            result = self._start_playback()
                        elif command_type == "stop_playback":
                            result = self._stop_playback()
                        elif command_type == "load_browser_item":
                            track_index = params.get("track_index", 0)
                            item_uri = params.get("item_uri", "")
                            result = self._load_browser_item(track_index, item_uri)
                        elif command_type == "drum_rack_management":
                            result = self._drum_rack_management(params)
                        elif command_type == "create_return_track":
                            result = self._create_return_track()
                        elif command_type == "set_send_level":
                            track_index = params.get("track_index", 0)
                            send_index = params.get("send_index", 0)
                            value = params.get("value", 0.0)
                            result = self._set_send_level(track_index, send_index, value)
                        elif command_type == "set_track_volume":
                            track_index = params.get("track_index", 0)
                            value = params.get("value", 0.0)
                            result = self._set_track_volume(track_index, value)
                        elif command_type == "set_device_parameter":
                            track_index = params.get("track_index", 0)
                            device_index = params.get("device_index", 0)
                            parameter_name = params.get("parameter_name", None)
                            parameter_index = params.get("parameter_index", None)
                            value = params.get("value", None)
                            result = self._set_device_parameter(track_index, device_index, parameter_name, parameter_index, value)
                        elif command_type == "select_plugin_preset":
                            track_index = params.get("track_index", 0)
                            device_index = params.get("device_index", 0)
                            preset_index = params.get("preset_index", None)
                            preset_name = params.get("preset_name", None)
                            result = self._select_plugin_preset(track_index, device_index, preset_index, preset_name)
                        elif command_type == "set_eq_band":
                            track_index = params.get("track_index", 0)
                            device_index = params.get("device_index", 0)
                            band_index = params.get("band_index", 0)
                            frequency = params.get("frequency", None)
                            gain = params.get("gain", None)
                            q = params.get("q", None)
                            filter_type = params.get("filter_type", None)
                            result = self._set_eq_band(track_index, device_index, band_index, frequency, gain, q, filter_type)
                        elif command_type == "set_eq_global":
                            track_index = params.get("track_index", 0)
                            device_index = params.get("device_index", 0)
                            scale = params.get("scale", None)
                            mode = params.get("mode", None)
                            oversampling = params.get("oversampling", None)
                            result = self._set_eq_global(track_index, device_index, scale, mode, oversampling)
                        elif command_type == "apply_eq_preset":
                            track_index = params.get("track_index", 0)
                            device_index = params.get("device_index", 0)
                            preset_type = params.get("preset_type", "")
                            result = self._apply_eq_preset(track_index, device_index, preset_type)
                        elif command_type == "set_track_volume":
                            track_index = params.get("track_index", 0)
                            value = params.get("value", 0.0)
                            result = self._set_track_volume(track_index, value)
                        elif command_type == "set_track_monitoring":
                            track_index = params.get("track_index", 0)
                            monitoring_state = params.get("monitoring_state", "Auto")
                            result = self._set_track_monitoring(track_index, monitoring_state)
                        elif command_type == "set_track_input_routing":
                            track_index = params.get("track_index", 0)
                            input_type = params.get("input_type", "")
                            input_channel = params.get("input_channel", None)
                            result = self._set_track_input_routing(track_index, input_type, input_channel)
                        elif command_type == "set_sidechain_routing":
                            track_index = params.get("track_index", 0)
                            device_index = params.get("device_index", 0)
                            sidechain_track_index = params.get("sidechain_track_index", 0)
                            result = self._set_sidechain_routing(track_index, device_index, sidechain_track_index)
                        # Automation commands
                        elif command_type == "set_clip_envelope":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            device_name = params.get("device_name", "")
                            parameter_name = params.get("parameter_name", "")
                            envelope_points = params.get("envelope_points", [])
                            result = self._set_clip_envelope(track_index, clip_index, device_name, parameter_name, envelope_points)
                        elif command_type == "clear_clip_envelope":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            device_name = params.get("device_name", "")
                            parameter_name = params.get("parameter_name", "")
                            result = self._clear_clip_envelope(track_index, clip_index, device_name, parameter_name)
                        elif command_type == "set_arrangement_automation":
                            track_index = params.get("track_index", 0)
                            device_name = params.get("device_name", "")
                            parameter_name = params.get("parameter_name", "")
                            envelope_points = params.get("envelope_points", [])
                            result = self._set_arrangement_automation(track_index, device_name, parameter_name, envelope_points)
                        elif command_type == "clear_arrangement_automation":
                            track_index = params.get("track_index", 0)
                            device_name = params.get("device_name", "")
                            parameter_name = params.get("parameter_name", "")
                            result = self._clear_arrangement_automation(track_index, device_name, parameter_name)
                        elif command_type == "start_automation_recording":
                            track_index = params.get("track_index", None)
                            result = self._start_automation_recording(track_index)
                        elif command_type == "stop_automation_recording":
                            result = self._stop_automation_recording()
                        elif command_type == "draw_automation_curve":
                            track_index = params.get("track_index", 0)
                            device_name = params.get("device_name", "")
                            parameter_name = params.get("parameter_name", "")
                            start_time = params.get("start_time", 0.0)
                            end_time = params.get("end_time", 4.0)
                            start_value = params.get("start_value", 0.0)
                            end_value = params.get("end_value", 1.0)
                            curve_type = params.get("curve_type", "linear")
                            num_points = params.get("num_points", 10)
                            result = self._draw_automation_curve(track_index, device_name, parameter_name, start_time, end_time, start_value, end_value, curve_type, num_points)
                        elif command_type == "add_automation_points":
                            track_index = params.get("track_index", 0)
                            device_name = params.get("device_name", "")
                            parameter_name = params.get("parameter_name", "")
                            points = params.get("points", [])
                            target = params.get("target", "arrangement")
                            result = self._add_automation_points(track_index, device_name, parameter_name, points, target)
                        elif command_type == "group_tracks":
                            track_indices = params.get("track_indices", [])
                            result = self._group_tracks(track_indices)
                        elif command_type == "ungroup_tracks":
                            group_track_index = params.get("group_track_index", 0)
                            result = self._ungroup_tracks(group_track_index)
                        # Arrangement clip commands
                        elif command_type == "create_arrangement_midi_clip":
                            track_index = params.get("track_index", 0)
                            start_time = params.get("start_time", 0.0)
                            length = params.get("length", 4.0)
                            result = self._create_arrangement_midi_clip(track_index, start_time, length)
                        elif command_type == "duplicate_clip_to_arrangement":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            destination_time = params.get("destination_time", 0.0)
                            result = self._duplicate_clip_to_arrangement(track_index, clip_index, destination_time)
                        elif command_type == "add_notes_to_arrangement_clip":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            notes = params.get("notes", [])
                            result = self._add_notes_to_arrangement_clip(track_index, clip_index, notes)
                        elif command_type == "remove_arrangement_clip_notes":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            from_time = params.get("from_time", 0.0)
                            time_span = params.get("time_span", 1e9)
                            from_pitch = params.get("from_pitch", 0)
                            pitch_span = params.get("pitch_span", 128)
                            result = self._remove_arrangement_clip_notes(track_index, clip_index, from_time, time_span, from_pitch, pitch_span)
                        elif command_type == "delete_arrangement_clip":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            result = self._delete_arrangement_clip(track_index, clip_index)
                        elif command_type == "set_arrangement_clip_name":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            name = params.get("name", "")
                            result = self._set_arrangement_clip_name(track_index, clip_index, name)
                        # Transport / arrangement navigation commands
                        elif command_type == "set_song_time":
                            time = params.get("time", 0.0)
                            result = self._set_song_time(time)
                        elif command_type == "jump_by":
                            beats = params.get("beats", 0.0)
                            result = self._jump_by(beats)
                        elif command_type == "jump_to_cue_point":
                            index = params.get("index", 0)
                            result = self._jump_to_cue_point(index)
                        elif command_type == "continue_playing":
                            result = self._continue_playing()
                        elif command_type == "set_loop_range":
                            start = params.get("start", 0.0)
                            length = params.get("length", 4.0)
                            result = self._set_loop_range(start, length)
                        elif command_type == "set_loop_enabled":
                            enabled = params.get("enabled", True)
                            result = self._set_loop_enabled(enabled)

                        # Put the result in the queue
                        response_queue.put({"status": "success", "result": result})
                    except Exception as e:
                        self.log_message("Error in main thread task: " + str(e))
                        self.log_message(traceback.format_exc())
                        response_queue.put({"status": "error", "message": str(e)})
                
                # Schedule the task to run on the main thread
                try:
                    self.schedule_message(0, main_thread_task)
                except AssertionError:
                    # If we're already on the main thread, execute directly
                    main_thread_task()
                
                # Wait for the response with a timeout
                try:
                    task_timeout = MAIN_THREAD_COMMAND_TIMEOUTS.get(command_type, DEFAULT_MAIN_THREAD_TIMEOUT)
                    task_response = response_queue.get(timeout=task_timeout)
                    if task_response.get("status") == "error":
                        response["status"] = "error"
                        response["message"] = task_response.get("message", "Unknown error")
                    else:
                        response["result"] = task_response.get("result", {})
                except queue.Empty:
                    response["status"] = "error"
                    response["message"] = "Operation timed out after {0:g} seconds - main thread may be busy".format(task_timeout)
                    self.log_message(f"Timeout for command: {command_type}")
            elif command_type == "get_browser_item":
                uri = params.get("uri", None)
                path = params.get("path", None)
                response["result"] = self._get_browser_item(uri, path)
            elif command_type == "audio_capture_status":
                response["result"] = self._audio_capture_status(params)
            elif command_type == "midi_program_change_status":
                response["result"] = self._midi_program_change_status(params)
            elif command_type == "native_program_change_status":
                response["result"] = self._native_program_change_status(params)
            elif command_type == "get_browser_categories":
                category_type = params.get("category_type", "all")
                response["result"] = self._get_browser_categories(category_type)
            elif command_type == "get_browser_items":
                path = params.get("path", "")
                item_type = params.get("item_type", "all")
                response["result"] = self._get_browser_items(path, item_type)
            # Add the new browser commands
            elif command_type == "get_browser_tree":
                category_type = params.get("category_type", "all")
                response["result"] = self.get_browser_tree(category_type)
            elif command_type == "get_browser_items_at_path":
                path = params.get("path", "")
                response["result"] = self.get_browser_items_at_path(path)
            elif command_type == "get_device_parameters":
                track_index = params.get("track_index", 0)
                device_index = params.get("device_index", 0)
                response["result"] = self._get_device_parameters(track_index, device_index)
            elif command_type == "get_plugin_presets":
                track_index = params.get("track_index", 0)
                device_index = params.get("device_index", 0)
                response["result"] = self._get_plugin_presets(track_index, device_index)
            elif command_type == "get_clip_program_change":
                track_index = params.get("track_index", 0)
                clip_index = params.get("clip_index", 0)
                response["result"] = self._get_clip_program_change(track_index, clip_index)
            elif command_type == "get_track_monitoring":
                track_index = params.get("track_index", 0)
                response["result"] = self._get_track_monitoring(track_index)
            elif command_type == "get_track_input_routing":
                track_index = params.get("track_index", 0)
                response["result"] = self._get_track_input_routing(track_index)
            elif command_type == "get_sidechain_routing":
                track_index = params.get("track_index", 0)
                device_index = params.get("device_index", 0)
                response["result"] = self._get_sidechain_routing(track_index, device_index)
            elif command_type == "get_track_routing_info":
                track_index = params.get("track_index", 0)
                response["result"] = self._get_track_routing_info(track_index)
            elif command_type == "get_group_info":
                track_index = params.get("track_index", 0)
                response["result"] = self._get_group_info(track_index)
            # Read-only automation commands
            elif command_type == "get_clip_envelope":
                track_index = params.get("track_index", 0)
                clip_index = params.get("clip_index", 0)
                device_name = params.get("device_name", "")
                parameter_name = params.get("parameter_name", "")
                response["result"] = self._get_clip_envelope(track_index, clip_index, device_name, parameter_name)
            elif command_type == "get_arrangement_automation":
                track_index = params.get("track_index", 0)
                device_name = params.get("device_name", "")
                parameter_name = params.get("parameter_name", "")
                response["result"] = self._get_arrangement_automation(track_index, device_name, parameter_name)
            elif command_type == "get_automation_recording_status":
                response["result"] = self._get_automation_recording_status()
            else:
                response["status"] = "error"
                response["message"] = "Unknown command: " + command_type
        except Exception as e:
            self.log_message("Error processing command: " + str(e))
            self.log_message(traceback.format_exc())
            response["status"] = "error"
            response["message"] = str(e)
        
        return response
