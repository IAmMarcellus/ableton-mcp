"""Live commands required by each existing selector, verified by the v1 operation cases."""

from ableton_mcp.operations.production import NOTE_COMMANDS, wire_name

LEGACY: dict[str, dict[str, tuple[str, ...]]] = {
    "session_control": {
        "get_info": ("get_session_info",),
        "set_tempo": ("set_tempo",),
        "start_playback": ("start_playback",),
        "stop_playback": ("stop_playback",),
        "continue_playing": ("continue_playing",),
        "set_playhead": ("get_session_info", "set_song_time"),
        "jump_by": ("get_session_info", "jump_by"),
        "get_cue_points": ("get_cue_points", "get_session_info"),
        "jump_to_cue_point": ("jump_to_cue_point",),
        "set_loop_range": ("get_session_info", "set_loop_range"),
        "set_loop_enabled": ("set_loop_enabled",),
    },
    "track_management": {
        "get_info": ("get_track_info",),
        "arm": ("arm_track",),
        "disarm": ("disarm_track",),
        "mute": ("mute_track",),
        "unmute": ("unmute_track",),
        "solo": ("solo_track",),
        "unsolo": ("unsolo_track",),
        "ungroup": ("ungroup_tracks",),
        "get_group_info": ("get_group_info",),
        "set_name": ("set_track_name",),
        "set_volume": ("set_track_volume",),
        "set_pan": ("set_track_pan",),
        "group": ("group_tracks",),
    },
    "track_creation": {
        "midi": ("create_midi_track",),
        "audio": ("create_audio_track",),
        "return": ("create_return_track",),
    },
    "browser_navigation": {
        "get_tree": ("get_browser_tree",),
        "get_items_at_path": ("get_browser_items_at_path",),
    },
    "browser_loading": {
        "load_instrument_or_effect": ("load_browser_item",),
        "ensure_playable_instrument": ("get_track_info",),
    },
    "drum_rack_management": {
        "create": ("drum_rack_management",),
        "update_pads": ("drum_rack_management",),
        "inspect": ("drum_rack_management",),
    },
    "clip_management": {
        "get_info": ("get_track_info",),
        "create": ("get_session_info", "create_clip"),
        "fire": ("fire_clip",),
        "stop": ("stop_clip",),
        "set_name": ("set_clip_name",),
        "set_length": ("get_session_info", "set_clip_length"),
        "set_loop": ("set_clip_loop",),
        "get_program_change": ("get_clip_program_change",),
        "set_program_change": ("set_clip_program_change",),
        "send_program_change": ("get_session_info", "send_clip_program_change"),
    },
    "native_program_change": {
        "status": ("native_program_change_status",),
        "send": ("get_session_info", "send_native_program_change"),
    },
    "notes_management": {
        "get_notes": ("get_session_info", "get_notes"),
        "add_notes": ("get_session_info", "add_notes_to_clip"),
        "remove_notes": ("get_session_info", "remove_notes_extended"),
        "clear_notes": ("get_session_info", "remove_notes_extended"),
        "replace_notes": ("get_session_info", "remove_notes_extended", "add_notes_to_clip"),
    },
    "arrangement_clip_management": {
        "list_clips": ("get_session_info", "get_arrangement_clips"),
        "create_midi_clip": ("get_session_info", "create_arrangement_midi_clip"),
        "duplicate_to_arrangement": ("get_session_info", "duplicate_clip_to_arrangement"),
        "get_notes": ("get_session_info", "get_arrangement_clip_notes"),
        "add_notes": ("get_session_info", "add_notes_to_arrangement_clip"),
        "remove_notes": ("get_session_info", "remove_arrangement_clip_notes"),
        "clear_notes": ("get_session_info", "remove_arrangement_clip_notes"),
        "replace_notes": (
            "get_session_info",
            "remove_arrangement_clip_notes",
            "add_notes_to_arrangement_clip",
        ),
        "delete_clip": ("get_session_info", "delete_arrangement_clip"),
        "set_name": ("get_session_info", "set_arrangement_clip_name"),
    },
    "routing_management": {
        "get_sends": ("get_track_routing_info",),
        "set_send": ("set_send_level",),
        "get_routing_info": ("get_track_routing_info",),
        "get_input_routing": ("get_track_input_routing",),
        "set_input_routing": ("set_track_input_routing",),
        "set_sidechain": ("set_sidechain_routing",),
        "get_sidechain": ("get_sidechain_routing",),
    },
    "recording_control": {"start": ("start_recording",), "stop": ("stop_recording",)},
    "device_parameters": {
        "get": ("get_device_parameters",),
        "set": ("set_device_parameter",),
        "get_plugin_presets": ("get_plugin_presets",),
        "select_plugin_preset": ("select_plugin_preset",),
        "get_common": ("get_device_parameters",),
        "set_by_type": ("get_device_parameters", "set_device_parameter"),
        "search": ("get_device_parameters",),
        "get_suggestions": ("get_device_parameters",),
        "set_macro": ("set_device_parameter",),
        "set_musical": ("get_device_parameters", "set_device_parameter"),
        "get_schema": ("get_device_parameters",),
        "get_musical_values": ("get_device_parameters",),
        "validate_musical_value": ("get_device_parameters",),
    },
    "midi_program_change": {
        "status": ("midi_program_change_status",),
        "ensure_bridge": ("ensure_midi_program_change_bridge",),
        "send": ("send_midi_program_change",),
    },
    "device_effects": {
        "set_reverb_amount": ("get_device_parameters", "set_device_parameter"),
        "set_delay_time": ("get_device_parameters", "set_device_parameter"),
        "set_filter_cutoff": ("get_device_parameters", "set_device_parameter"),
    },
    "eq_control": {
        "set_band": ("get_device_parameters", "set_device_parameter"),
        "set_global": ("get_device_parameters", "set_device_parameter"),
        "apply_preset": ("get_device_parameters", "set_device_parameter"),
        "apply_device_preset": ("get_device_parameters", "set_device_parameter"),
        "get_available_presets": (),
        "set_band_musical": ("get_device_parameters", "set_device_parameter"),
    },
    "clip_automation": {
        "get_envelope": ("get_clip_envelope",),
        "set_envelope": ("set_clip_envelope",),
        "clear_envelope": ("clear_clip_envelope",),
    },
    "arrangement_automation": {
        "get": ("get_arrangement_automation",),
        "set": ("set_arrangement_automation",),
        "clear": ("clear_arrangement_automation",),
        "draw_curve": ("draw_automation_curve",),
        "add_points": ("add_automation_points",),
    },
    "automation_recording": {
        "start": ("start_automation_recording",),
        "stop": ("stop_automation_recording",),
        "get_status": ("get_automation_recording_status",),
    },
    "audio_capture": {
        "status": ("audio_capture_status",),
        "capture_master": (
            "prepare_audio_capture",
            "audio_capture_status",
            "start_audio_capture",
            "finish_audio_capture",
        ),
        "capture_session_clip": (
            "prepare_audio_capture",
            "audio_capture_status",
            "start_audio_capture",
            "finish_audio_capture",
        ),
    },
}


def required_commands(tool: str, action: str) -> tuple[str, ...]:
    existing = LEGACY.get(tool, {}).get(action)
    if existing is not None:
        return existing
    name = wire_name(tool, action)
    if name in NOTE_COMMANDS or name in {
        "create_locator",
        "get_locators",
        "jump_to_cue",
        "create_audio_clip",
    }:
        return ("get_session_info", name)
    return (name,)
