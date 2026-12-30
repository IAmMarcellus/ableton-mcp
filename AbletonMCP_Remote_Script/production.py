"""Production command surface. Dispatch registers these as main-thread operations."""

from typing import Any, Callable

from . import production_browser as browser
from . import production_device as device
from . import production_midi as midi
from . import production_mixer as mixer
from . import production_read as read
from . import production_structure as structure
from .host import Payload
from .production_core import Steps, addressed_clip
from .production_midi import check_clip_type as check_clip_type


def guard_arrangement_delete(surface: Any, params: Payload) -> None:
    addressed_clip(surface, {**params, "location": "arrangement"}, write=True)


HANDLERS: dict[str, Callable[[Any, Payload], Payload | Steps]] = {
    "get_target_identity": structure.get_target_identity,
    "get_structure": structure.get_structure,
    "edit_structure": structure.edit_structure,
    "create_audio_clip": structure.create_audio_clip,
    "get_locators": structure.get_locators,
    "create_locator": structure.create_locator,
    "jump_to_cue": structure.jump_to_cue,
    "get_transport": mixer.get_transport,
    "set_song_settings": mixer.set_song_settings,
    "stop_all_clips": mixer.stop_all_clips,
    "switch_to_arrangement_view": mixer.switch_to_arrangement_view,
    "get_mixer_state": mixer.get_mixer_state,
    "set_track_mixer": mixer.set_track_mixer,
    "get_track_routing": mixer.get_track_routing,
    "set_track_routing": mixer.set_track_routing,
    "get_addressed_notes": midi.get_addressed_notes,
    "modify_notes": midi.modify_notes,
    "add_extended_notes": midi.add_extended_notes,
    "get_device_chain": device.get_device_chain,
    "get_rack": device.get_rack,
    "set_device_parameter_value": device.set_device_parameter_value,
    "set_rack_chain": device.set_rack_chain,
    "get_simpler": device.get_simpler,
    "edit_simpler": device.edit_simpler,
    "map_rack_magnitude": device.map_rack_magnitude,
    "get_tracks_overview": read.get_tracks_overview,
    "check_arrangement_sync": read.check_arrangement_sync,
    "get_session_snapshot": read.get_session_snapshot,
    "search_browser": browser.search_browser,
    "get_browser_folders": browser.get_browser_folders,
    "load_drum_kit": browser.load_drum_kit,
}
