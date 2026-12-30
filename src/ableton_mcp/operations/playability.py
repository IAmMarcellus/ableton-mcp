"""Browser tree formatting and instrument discovery."""

from typing import Any

from ableton_mcp.operations.context import CommandClient

BROWSER_COMMAND_TIMEOUT_SECONDS = 60.0


def format_tree(item: dict[str, Any], indent: int = 0) -> str:
    """Format a hierarchical tree structure for display"""
    output = ""
    if item:
        prefix = "  " * indent
        name = item.get("name", "Unknown")
        path = item.get("path", "")
        has_more = item.get("has_more", False)

        # Add this item
        output += f"{prefix}• {name}"
        if path:
            output += f" (path: {path})"
        if has_more:
            output += " [...]"
        output += "\n"

        # Add children
        for child in item.get("children", []):
            output += format_tree(child, indent + 1)
    return output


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


def ensure_playable_instrument_on_track(
    ableton: CommandClient, track_index: int, role: str, note_pitches: list[int]
) -> dict[str, Any]:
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
    track_info: dict[str, Any],
    role: str = "melodic",
    note_pitches: list[int] | None = None,
) -> bool:
    devices = track_info.get("devices", [])
    if role == "drums":
        return track_has_playable_drum_device(devices, note_pitches or [])
    return any(is_playable_device(device) for device in devices)


def track_has_playable_drum_device(devices: list[dict[str, Any]], note_pitches: list[int]) -> bool:
    drum_pitches = distinct_midi_pitches(note_pitches)
    if len(drum_pitches) > 1:
        return any(is_populated_drum_rack_device(device) for device in devices)
    return any(
        is_populated_drum_rack_device(device) or is_non_rack_playable_device(device)
        for device in devices
    )


def is_playable_device(device: dict[str, Any]) -> bool:
    if is_drum_rack_device_info(device):
        return is_populated_drum_rack_device(device)
    return is_non_rack_playable_device(device)


def is_non_rack_playable_device(device: dict[str, Any]) -> bool:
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


def is_drum_rack_device_info(device: dict[str, Any]) -> bool:
    device_type = str(device.get("type", "")).lower()
    class_name = str(device.get("class_name", "")).lower()
    return device_type == "drum_rack" or class_name == "drumgroupdevice"


def is_populated_drum_rack_device(device: dict[str, Any]) -> bool:
    if not is_drum_rack_device_info(device):
        return False
    try:
        return int(device.get("populated_pad_count", 0) or 0) > 0
    except (TypeError, ValueError):
        return False


def distinct_midi_pitches(note_pitches: list[Any]) -> list[int]:
    pitches: set[int] = set()
    for pitch in note_pitches:
        try:
            value = int(pitch)
        except (TypeError, ValueError):
            continue
        if 0 <= value <= 127:
            pitches.add(value)
    return sorted(pitches)


def unplayable_track_message(
    track_index: int, role: str, note_pitches: list[int], devices: list[dict[str, Any]]
) -> str:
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
