# Consolidated browser functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection
from ..utils import format_tree

# Browser commands walk Live's browser tree on Live's **main thread**, so they are the
# slowest thing this server asks for and the only ones that routinely need more than the
# 30s default: a legitimate deep lookup measured 6.6s, and a cold tree can be far worse.
# The Remote Script bounds its own search well inside this (BROWSER_SEARCH_MAX_SECONDS),
# so hitting this ceiling means Live is wedged on something else, not that the search is
# merely slow.
BROWSER_COMMAND_TIMEOUT_SECONDS = 60.0


logger = logging.getLogger("AbletonMCPServer")

PLAYABLE_DEVICE_TYPES = {"plugin", "instrument_rack", "drum_device"}
PLAYABLE_CLASS_NAMES = {
    "drumgroupdevice",
    "instrumentgroupdevice",
    "plugindevice",
    "mxdeviceinstrument",
    "originalsimpler",
    "multi-sampler",
    "simpler",
    "sampler",
    "operator",
    "wavetable",
    "analog",
    "collision",
    "electric",
    "tension",
    "externalinstrument",
}
PLAYABLE_NAME_PARTS = {
    "instrument rack",
    "simpler",
    "sampler",
    "operator",
    "wavetable",
    "analog",
    "collision",
    "electric",
    "tension",
    "external instrument",
}


@mcp.tool()
def browser_navigation(ctx: Context, action: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Navigate the Ableton browser.
    
    Parameters:
    - action: The action to perform
    - params: Optional parameters for the action
    
    Actions:
    - get_tree: Get hierarchical tree of browser categories (params: {"category_type": str})
    - get_items_at_path: Get browser items at a specific path (params: {"path": str})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get_tree":
                category_type = params.get("category_type", "all")
                result = ableton.send_command(
                    "get_browser_tree",
                    {"category_type": category_type},
                    max_total_seconds=BROWSER_COMMAND_TIMEOUT_SECONDS,
                )
                
                # Check if we got any categories
                if "available_categories" in result and len(result.get("categories", [])) == 0:
                    available_cats = result.get("available_categories", [])
                    return (f"No categories found for '{category_type}'. "
                           f"Available browser categories: {', '.join(available_cats)}")
                
                # Format the tree in a more readable way
                total_folders = result.get("total_folders", 0)
                formatted_output = f"Browser tree for '{category_type}' (showing {total_folders} folders):\n\n"
                
                # Format each category
                for category in result.get("categories", []):
                    formatted_output += format_tree(category)
                    formatted_output += "\n"
                
                return formatted_output
                
            elif action == "get_items_at_path":
                path = params.get("path")
                if path is None:
                    return "Error: path parameter is required for get_items_at_path action"
                
                result = ableton.send_command(
                    "get_browser_items_at_path",
                    {"path": path},
                    max_total_seconds=BROWSER_COMMAND_TIMEOUT_SECONDS,
                )
                
                # Check if there was an error with available categories
                if "error" in result and "available_categories" in result:
                    error = result.get("error", "")
                    available_cats = result.get("available_categories", [])
                    return (f"Error: {error}\n"
                           f"Available browser categories: {', '.join(available_cats)}")
                
                return json.dumps(result, indent=2)

            else:
                return f"Error: Unknown action '{action}'. Available actions: get_tree, get_items_at_path"
            
    except Exception as e:
        error_msg = str(e)
        if "Browser is not available" in error_msg:
            logger.error(f"Browser is not available in Ableton: {error_msg}")
            return f"Error: The Ableton browser is not available. Make sure Ableton Live is fully loaded and try again."
        elif "Could not access Live application" in error_msg:
            logger.error(f"Could not access Live application: {error_msg}")
            return f"Error: Could not access the Ableton Live application. Make sure Ableton Live is running and the Remote Script is loaded."
        else:
            logger.error(f"Error in browser_navigation: {error_msg}")
            return f"Error in browser_navigation: {error_msg}"

@mcp.tool()
def browser_loading(ctx: Context, action: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Load concrete browser items and check MIDI track playability.
    
    Parameters:
    - action: The action to perform
    - params: Optional parameters for the action
    
    Actions:
    - load_instrument_or_effect: Load an instrument or effect (params: {"track_index": int, "uri": str})
    - ensure_playable_instrument: Check whether a MIDI track has a playable device without loading anything
      (params: {"track_index": int, "role": "drums"|"melodic", "note_pitches": List[int]})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "load_instrument_or_effect":
                track_index = params.get("track_index")
                uri = params.get("uri")
                
                if track_index is None or uri is None:
                    return "Error: track_index and uri parameters are required for load_instrument_or_effect action"
                    
                result = ableton.send_command(
                    "load_browser_item",
                    {"track_index": track_index, "item_uri": uri},
                    max_total_seconds=BROWSER_COMMAND_TIMEOUT_SECONDS,
                )
                
                # Check if the instrument was loaded successfully
                if result.get("loaded", False):
                    new_devices = result.get("new_devices", [])
                    if new_devices:
                        return f"Loaded instrument with URI '{uri}' on track {track_index}. New devices: {', '.join(new_devices)}"
                    else:
                        devices = result.get("devices_after", [])
                        return f"Loaded instrument with URI '{uri}' on track {track_index}. Devices on track: {', '.join(devices)}"
                else:
                    return f"Error: Failed to load instrument with URI '{uri}'"
                    
            elif action == "ensure_playable_instrument":
                track_index = params.get("track_index")
                role = params.get("role", "melodic")
                note_pitches = params.get("note_pitches", [])

                if track_index is None:
                    return "Error: track_index parameter is required for ensure_playable_instrument action"
                if role not in ["drums", "melodic"]:
                    return "Error: role must be either 'drums' or 'melodic'"
                if not isinstance(note_pitches, list):
                    return "Error: note_pitches must be a list of MIDI pitch numbers"

                result = ensure_playable_instrument_on_track(ableton, track_index, role, note_pitches)
                return json.dumps(result, indent=2)
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: load_instrument_or_effect, ensure_playable_instrument"
            
    except Exception as e:
        error_msg = str(e)
        if "Browser is not available" in error_msg:
            logger.error(f"Browser is not available in Ableton: {error_msg}")
            return f"Error: The Ableton browser is not available. Make sure Ableton Live is fully loaded and try again."
        elif "Could not access Live application" in error_msg:
            logger.error(f"Could not access Live application: {error_msg}")
            return f"Error: Could not access the Ableton Live application. Make sure Ableton Live is running and the Remote Script is loaded."
        else:
            logger.error(f"Error in browser_loading: {error_msg}")
            return f"Error: Error in browser_loading: {error_msg}"


def ensure_playable_instrument_on_track(ableton, track_index: int, role: str, note_pitches: list) -> Dict[str, Any]:
    """Check whether a MIDI track has a device that can play incoming MIDI notes."""
    track_info = ableton.send_command("get_track_info", {"track_index": track_index})
    if track_info.get("is_midi_track") is False:
        raise ValueError(f"Track {track_index} is not a MIDI track")

    devices = track_info.get("devices", [])
    playable = track_has_playable_device(track_info, role, note_pitches)

    return {
        "status": "ok" if playable else "warning",
        "track_index": track_index,
        "role": role,
        "note_pitches": note_pitches,
        "playable": playable,
        "loaded": False,
        "action": "already_playable" if playable else "not_playable",
        "message": None
        if playable
        else unplayable_track_message(track_index, role, note_pitches, devices),
        "loaded_item_name": None,
        "loaded_item_uri": None,
        "devices_after": devices,
    }


def track_has_playable_device(
    track_info: Dict[str, Any],
    role: str = "melodic",
    note_pitches: Optional[list] = None,
) -> bool:
    devices = track_info.get("devices", [])
    if role == "drums":
        return track_has_playable_drum_device(devices, note_pitches or [])
    return any(is_playable_device(device) for device in devices)


def track_has_playable_drum_device(devices: list, note_pitches: list) -> bool:
    drum_pitches = distinct_midi_pitches(note_pitches)
    if len(drum_pitches) > 1:
        return any(is_populated_drum_rack_device(device) for device in devices)
    return any(
        is_populated_drum_rack_device(device) or is_non_rack_playable_device(device)
        for device in devices
    )


def is_playable_device(device: Dict[str, Any]) -> bool:
    if is_drum_rack_device_info(device):
        return is_populated_drum_rack_device(device)
    return is_non_rack_playable_device(device)


def is_non_rack_playable_device(device: Dict[str, Any]) -> bool:
    if is_drum_rack_device_info(device):
        return False
    device_type = str(device.get("type", "")).lower()
    class_name = str(device.get("class_name", "")).lower()
    name = str(device.get("name", "")).lower()

    if device_type in PLAYABLE_DEVICE_TYPES:
        return True
    if class_name in PLAYABLE_CLASS_NAMES:
        return True
    return any(part in name for part in PLAYABLE_NAME_PARTS)


def is_drum_rack_device_info(device: Dict[str, Any]) -> bool:
    device_type = str(device.get("type", "")).lower()
    class_name = str(device.get("class_name", "")).lower()
    return device_type == "drum_rack" or class_name == "drumgroupdevice"


def is_populated_drum_rack_device(device: Dict[str, Any]) -> bool:
    if not is_drum_rack_device_info(device):
        return False
    try:
        return int(device.get("populated_pad_count", 0) or 0) > 0
    except (TypeError, ValueError):
        return False


def distinct_midi_pitches(note_pitches: list) -> list:
    pitches = set()
    for pitch in note_pitches:
        try:
            value = int(pitch)
        except (TypeError, ValueError):
            continue
        if 0 <= value <= 127:
            pitches.add(value)
    return sorted(pitches)


def unplayable_track_message(track_index: int, role: str, note_pitches: list, devices: list) -> str:
    device_count = len(devices)
    if role == "drums":
        drum_pitches = distinct_midi_pitches(note_pitches)
        if len(drum_pitches) > 1:
            notes = ", ".join(str(pitch) for pitch in drum_pitches)
            return (
                f"Track {track_index} does not report a populated Drum Rack for requested drum notes "
                f"{notes}; no device was loaded automatically."
            )
        return (
            f"Track {track_index} does not report a playable drum device; "
            f"no device was loaded automatically."
        )
    return (
        f"Track {track_index} does not report a playable melodic instrument "
        f"({device_count} device(s) on track); no device was loaded automatically."
    )
