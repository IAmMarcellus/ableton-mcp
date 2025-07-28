# Track and clip-related functionality for AbletonMCP
import json
import logging
from typing import List, Dict, Union
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def get_track_info(ctx: Context, track_index: int) -> str:
    """
    Get detailed information about a specific track in Ableton.
    
    Parameters:
    - track_index: The index of the track to get information about
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_track_info", {"track_index": track_index})
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting track info from Ableton: {str(e)}")
        return f"Error getting track info: {str(e)}"

@mcp.tool()
def create_midi_track(ctx: Context, index: int = -1) -> str:
    """
    Create a new MIDI track in the Ableton session.
    
    Parameters:
    - index: The index to insert the track at (-1 = end of list)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("create_midi_track", {"index": index})
        return f"Created new MIDI track: {result.get('name', 'unknown')}"
    except Exception as e:
        logger.error(f"Error creating MIDI track: {str(e)}")
        return f"Error creating MIDI track: {str(e)}"

@mcp.tool()
def create_audio_track(ctx: Context, index: int = -1) -> str:
    """
    Create a new audio track in the Ableton session.
    
    Parameters:
    - index: The index to insert the track at (-1 = end of list)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("create_audio_track", {"index": index})
        return f"Created new audio track: {result.get('name', 'unknown')} (has_audio_input: {result.get('has_audio_input', False)}, has_midi_input: {result.get('has_midi_input', False)})"
    except Exception as e:
        logger.error(f"Error creating audio track: {str(e)}")
        return f"Error creating audio track: {str(e)}"

@mcp.tool()
def create_return_track(ctx: Context) -> str:
    """
    Create a new return track in the Ableton session.
    
    Return tracks are used for send effects and are added to the end of the return track list.
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("create_return_track", {})
        return f"Created new return track: {result.get('name', 'unknown')}"
    except Exception as e:
        logger.error(f"Error creating return track: {str(e)}")
        return f"Error creating return track: {str(e)}"

@mcp.tool()
def set_track_name(ctx: Context, track_index: int, name: str) -> str:
    """
    Set the name of a track.
    
    Parameters:
    - track_index: The index of the track to rename
    - name: The new name for the track
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("set_track_name", {"track_index": track_index, "name": name})
        return f"Renamed track to: {result.get('name', name)}"
    except Exception as e:
        logger.error(f"Error setting track name: {str(e)}")
        return f"Error setting track name: {str(e)}"

@mcp.tool()
def set_track_volume(ctx: Context, track_index: int, value: float) -> str:
    """
    Set the volume of a track.
    
    Parameters:
    - track_index: The index of the track to set the volume for
    - value: The volume value (0.0 to 1.0)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("set_track_volume", {
            "track_index": track_index, 
            "value": value
        })
        
        volume_db = result.get('volume_db', 'unknown')
        if volume_db == float('-inf'):
            volume_db_str = "-∞ dB"
        else:
            volume_db_str = f"{volume_db:.1f} dB"
            
        return f"Set volume of track {result.get('track_name', 'unknown')} to {volume_db_str}"
    except Exception as e:
        logger.error(f"Error setting track volume: {str(e)}")
        return f"Error setting track volume: {str(e)}"

@mcp.tool()
def create_clip(ctx: Context, track_index: int, clip_index: int, length: float = 4.0) -> str:
    """
    Create a new MIDI clip in the specified track and clip slot.
    
    Parameters:
    - track_index: The index of the track to create the clip in
    - clip_index: The index of the clip slot to create the clip in
    - length: The length of the clip in beats (default: 4.0)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("create_clip", {
            "track_index": track_index, 
            "clip_index": clip_index, 
            "length": length
        })
        return f"Created new clip at track {track_index}, slot {clip_index} with length {length} beats"
    except Exception as e:
        logger.error(f"Error creating clip: {str(e)}")
        return f"Error creating clip: {str(e)}"

@mcp.tool()
def load_audio_sample(ctx: Context, track_index: int, clip_index: int, sample_path: str) -> str:
    """
    Load an audio sample into a clip slot.
    
    Parameters:
    - track_index: The index of the track to load the sample into
    - clip_index: The index of the clip slot to load the sample into
    - sample_path: The file path to the audio sample
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("load_audio_sample", {
            "track_index": track_index,
            "clip_index": clip_index,
            "sample_path": sample_path
        })
        return f"Loaded audio sample '{sample_path}' into clip slot {clip_index} on track {track_index}: {result.get('name', 'unknown')}"
    except Exception as e:
        logger.error(f"Error loading audio sample: {str(e)}")
        return f"Error loading audio sample: {str(e)}"

@mcp.tool()
def load_simpler_with_sample(ctx: Context, track_index: int, sample_path: str, device_type: str = "Simpler") -> str:
    """
    Load a Simpler or Sampler device with an audio sample.
    
    Parameters:
    - track_index: The index of the track to load the device onto
    - sample_path: The file path to the audio sample
    - device_type: The type of device to load ("Simpler" or "Sampler")
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("load_simpler_with_sample", {
            "track_index": track_index,
            "sample_path": sample_path,
            "device_type": device_type
        })
        return f"Loaded {device_type} with sample '{sample_path}' on track {result.get('track_name', 'unknown')}: {result.get('device_name', 'unknown')}"
    except Exception as e:
        logger.error(f"Error loading {device_type} with sample: {str(e)}")
        return f"Error loading {device_type} with sample: {str(e)}"

@mcp.tool()
def arm_track(ctx: Context, track_index: int, arm_state: bool = True) -> str:
    """
    Arm or disarm a track for recording.
    
    Parameters:
    - track_index: The index of the track to arm/disarm
    - arm_state: True to arm, False to disarm (default: True)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("arm_track", {
            "track_index": track_index,
            "arm_state": arm_state
        })
        arm_status = "armed" if result.get('armed', False) else "disarmed"
        return f"Track {result.get('track_name', 'unknown')} is now {arm_status} for recording"
    except Exception as e:
        logger.error(f"Error arming track: {str(e)}")
        return f"Error arming track: {str(e)}"

@mcp.tool()
def start_recording(ctx: Context) -> str:
    """
    Start recording in the Ableton session.
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("start_recording", {})
        status = "Recording started" if result.get('recording', False) else "Failed to start recording"
        return f"{status} (playing: {result.get('playing', False)})"
    except Exception as e:
        logger.error(f"Error starting recording: {str(e)}")
        return f"Error starting recording: {str(e)}"

@mcp.tool()
def stop_recording(ctx: Context) -> str:
    """
    Stop recording in the Ableton session.
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("stop_recording", {})
        status = "Recording stopped" if not result.get('recording', True) else "Failed to stop recording"
        return f"{status} (playing: {result.get('playing', False)})"
    except Exception as e:
        logger.error(f"Error stopping recording: {str(e)}")
        return f"Error stopping recording: {str(e)}"

@mcp.tool()
def add_notes_to_clip(
    ctx: Context, 
    track_index: int, 
    clip_index: int, 
    notes: List[Dict[str, Union[int, float, bool]]]
) -> str:
    """
    Add MIDI notes to a clip.
    
    Parameters:
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot containing the clip
    - notes: List of note dictionaries, each with pitch, start_time, duration, velocity, and mute
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("add_notes_to_clip", {
            "track_index": track_index,
            "clip_index": clip_index,
            "notes": notes
        })
        return f"Added {len(notes)} notes to clip at track {track_index}, slot {clip_index}"
    except Exception as e:
        logger.error(f"Error adding notes to clip: {str(e)}")
        return f"Error adding notes to clip: {str(e)}"

@mcp.tool()
def set_clip_name(ctx: Context, track_index: int, clip_index: int, name: str) -> str:
    """
    Set the name of a clip.
    
    Parameters:
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot containing the clip
    - name: The new name for the clip
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("set_clip_name", {
            "track_index": track_index,
            "clip_index": clip_index,
            "name": name
        })
        return f"Renamed clip at track {track_index}, slot {clip_index} to '{name}'"
    except Exception as e:
        logger.error(f"Error setting clip name: {str(e)}")
        return f"Error setting clip name: {str(e)}"

@mcp.tool()
def fire_clip(ctx: Context, track_index: int, clip_index: int) -> str:
    """
    Start playing a clip.
    
    Parameters:
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot containing the clip
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("fire_clip", {
            "track_index": track_index,
            "clip_index": clip_index
        })
        return f"Started playing clip at track {track_index}, slot {clip_index}"
    except Exception as e:
        logger.error(f"Error firing clip: {str(e)}")
        return f"Error firing clip: {str(e)}"

@mcp.tool()
def stop_clip(ctx: Context, track_index: int, clip_index: int) -> str:
    """
    Stop playing a clip.
    
    Parameters:
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot containing the clip
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("stop_clip", {
            "track_index": track_index,
            "clip_index": clip_index
        })
        return f"Stopped clip at track {track_index}, slot {clip_index}"
    except Exception as e:
        logger.error(f"Error stopping clip: {str(e)}")
        return f"Error stopping clip: {str(e)}"

@mcp.tool()
def set_send_level(ctx: Context, track_index: int, send_index: int, value: float) -> str:
    """
    Set the level of a send from a track to a return track.
    
    Parameters:
    - track_index: The index of the track containing the send
    - send_index: The index of the send (corresponds to the return track index)
    - value: The value to set the send level to (0.0 to 1.0)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("set_send_level", {
            "track_index": track_index, 
            "send_index": send_index, 
            "value": value
        })
        return f"Set send level from track {result.get('track_name', 'unknown')} to {result.get('return_track_name', 'unknown')} to {result.get('value', value)}"
    except Exception as e:
        logger.error(f"Error setting send level: {str(e)}")
        return f"Error setting send level: {str(e)}"

@mcp.tool()
def set_track_monitoring(ctx: Context, track_index: int, monitoring_state: str) -> str:
    """
    Set the monitoring state of a track.
    
    Parameters:
    - track_index: The index of the track to set monitoring for
    - monitoring_state: The monitoring state ('In', 'Auto', or 'Off')
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("set_track_monitoring", {
            "track_index": track_index,
            "monitoring_state": monitoring_state
        })
        return f"Set monitoring state of track {result.get('track_name', 'unknown')} to {result.get('monitoring_state', monitoring_state)}"
    except Exception as e:
        logger.error(f"Error setting track monitoring: {str(e)}")
        return f"Error setting track monitoring: {str(e)}"

@mcp.tool()
def get_track_monitoring(ctx: Context, track_index: int) -> str:
    """
    Get the current monitoring state of a track.
    
    Parameters:
    - track_index: The index of the track to get monitoring state for
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_track_monitoring", {
            "track_index": track_index
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting track monitoring: {str(e)}")
        return f"Error getting track monitoring: {str(e)}"

@mcp.tool()
def set_track_input_routing(ctx: Context, track_index: int, input_type: str, input_channel: int = None) -> str:
    """
    Set the input routing for a track.
    
    Parameters:
    - track_index: The index of the track to set input routing for
    - input_type: The input type (e.g., 'Ext. In', 'Resampling', track name)
    - input_channel: Optional input channel index
    """
    try:
        ableton = get_ableton_connection()
        params = {
            "track_index": track_index,
            "input_type": input_type
        }
        if input_channel is not None:
            params["input_channel"] = input_channel
            
        result = ableton.send_command("set_track_input_routing", params)
        return f"Set input routing of track {result.get('track_name', 'unknown')} to {result.get('input_type', input_type)} - {result.get('input_channel', 'default')}"
    except Exception as e:
        logger.error(f"Error setting track input routing: {str(e)}")
        return f"Error setting track input routing: {str(e)}"

@mcp.tool()
def get_track_input_routing(ctx: Context, track_index: int) -> str:
    """
    Get the current input routing configuration for a track.
    
    Parameters:
    - track_index: The index of the track to get input routing for
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_track_input_routing", {
            "track_index": track_index
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting track input routing: {str(e)}")
        return f"Error getting track input routing: {str(e)}"

@mcp.tool()
def set_sidechain_routing(ctx: Context, track_index: int, device_index: int, sidechain_track_index: int) -> str:
    """
    Configure sidechain routing for a compressor device.
    
    Parameters:
    - track_index: The index of the track containing the compressor device
    - device_index: The index of the compressor device on the track
    - sidechain_track_index: The index of the track to use as sidechain input
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("set_sidechain_routing", {
            "track_index": track_index,
            "device_index": device_index,
            "sidechain_track_index": sidechain_track_index
        })
        return f"Set sidechain routing for {result.get('device_name', 'device')} on track {result.get('track_name', 'unknown')} to use {result.get('sidechain_track_name', 'unknown')} as sidechain input"
    except Exception as e:
        logger.error(f"Error setting sidechain routing: {str(e)}")
        return f"Error setting sidechain routing: {str(e)}"

@mcp.tool()
def get_sidechain_routing(ctx: Context, track_index: int, device_index: int) -> str:
    """
    Get the current sidechain routing configuration for a device.
    
    Parameters:
    - track_index: The index of the track containing the device
    - device_index: The index of the device on the track
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_sidechain_routing", {
            "track_index": track_index,
            "device_index": device_index
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting sidechain routing: {str(e)}")
        return f"Error getting sidechain routing: {str(e)}"

@mcp.tool()
def get_track_routing_info(ctx: Context, track_index: int) -> str:
    """
    Get comprehensive routing information for a track including monitoring, input routing, and sends.
    
    Parameters:
    - track_index: The index of the track to get routing information for
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_track_routing_info", {
            "track_index": track_index
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting track routing info: {str(e)}")
        return f"Error getting track routing info: {str(e)}"

@mcp.tool()
def group_tracks(ctx: Context, track_indices: List[int]) -> str:
    """
    Group multiple tracks together in Ableton Live.
    
    Parameters:
    - track_indices: List of track indices to group together (minimum 2 tracks required)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("group_tracks", {
            "track_indices": track_indices
        })
        
        if result.get("success", False):
            return f"Successfully grouped {len(result.get('grouped_track_names', []))} tracks into '{result.get('group_track_name', 'Group')}'"
        else:
            return f"Failed to group tracks: {result.get('message', 'Unknown error')}"
    except Exception as e:
        logger.error(f"Error grouping tracks: {str(e)}")
        return f"Error grouping tracks: {str(e)}"

@mcp.tool()
def ungroup_tracks(ctx: Context, group_track_index: int) -> str:
    """
    Ungroup a group track back into individual tracks.
    
    Parameters:
    - group_track_index: The index of the group track to ungroup
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("ungroup_tracks", {
            "group_track_index": group_track_index
        })
        
        if result.get("success", False):
            return f"Successfully ungrouped '{result.get('original_group_name', 'Group')}' into {len(result.get('ungrouped_track_names', []))} individual tracks"
        else:
            return f"Failed to ungroup tracks: {result.get('message', 'Unknown error')}"
    except Exception as e:
        logger.error(f"Error ungrouping tracks: {str(e)}")
        return f"Error ungrouping tracks: {str(e)}"

@mcp.tool()
def get_group_info(ctx: Context, track_index: int) -> str:
    """
    Get information about a track's group status and relationships.
    
    Parameters:
    - track_index: The index of the track to get group information for
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_group_info", {
            "track_index": track_index
        })
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting group info: {str(e)}")
        return f"Error getting group info: {str(e)}"
