"""Wire command names, parameter mapping and main-thread scheduling policy.

Keep the registry independent of Live imports. Only the Live entry point needs
a running control surface. Each handler receives a surface and one JSON object.
"""

from typing import TYPE_CHECKING, Callable, Dict

from .host import Payload
from .scheduling import run_on_main_thread

if TYPE_CHECKING:
    from .control_surface import AbletonMCP


class Command:
    """A typed adapter between wire params and one Live operation."""

    def __init__(
        self,
        handler: Callable[["AbletonMCP", Payload], object],
        *,
        main_thread: bool,
        timeout: float = 10.0,
    ) -> None:
        self.handler = handler
        self.main_thread = main_thread
        self.timeout = timeout


def _unsupported_browser_command(surface: "AbletonMCP", params: Payload) -> object:
    # These legacy wire names never had implementations on the control surface.
    raise ValueError(
        "Unsupported browser command. Use get_browser_tree or get_browser_items_at_path."
    )


COMMANDS: Dict[str, Command] = {
    "add_automation_points": Command(
        lambda s, p: s._add_automation_points(
            p.get("track_index", 0),
            p.get("device_name", ""),
            p.get("parameter_name", ""),
            p.get("points", []),
            p.get("target", "arrangement"),
        ),
        main_thread=True,
    ),
    "add_notes_to_arrangement_clip": Command(
        lambda s, p: s._add_notes_to_arrangement_clip(
            p.get("track_index", 0), p.get("clip_index", 0), p.get("notes", [])
        ),
        main_thread=True,
    ),
    "add_notes_to_clip": Command(
        lambda s, p: s._add_notes_to_clip(
            p.get("track_index", 0), p.get("clip_index", 0), p.get("notes", [])
        ),
        main_thread=True,
    ),
    "apply_eq_preset": Command(
        lambda s, p: s._apply_eq_preset(
            p.get("track_index", 0), p.get("device_index", 0), p.get("preset_type", "")
        ),
        main_thread=True,
    ),
    "arm_track": Command(
        lambda s, p: s._arm_track(p.get("track_index", 0), p.get("arm_state", True)),
        main_thread=True,
    ),
    "audio_capture_status": Command(lambda s, p: s._audio_capture_status(p), main_thread=False),
    "clear_arrangement_automation": Command(
        lambda s, p: s._clear_arrangement_automation(
            p.get("track_index", 0), p.get("device_name", ""), p.get("parameter_name", "")
        ),
        main_thread=True,
    ),
    "clear_clip_envelope": Command(
        lambda s, p: s._clear_clip_envelope(
            p.get("track_index", 0),
            p.get("clip_index", 0),
            p.get("device_name", ""),
            p.get("parameter_name", ""),
        ),
        main_thread=True,
    ),
    "continue_playing": Command(lambda s, p: s._continue_playing(), main_thread=True),
    "create_arrangement_midi_clip": Command(
        lambda s, p: s._create_arrangement_midi_clip(
            p.get("track_index", 0), p.get("start_time", 0.0), p.get("length", 4.0)
        ),
        main_thread=True,
    ),
    "create_audio_track": Command(
        lambda s, p: s._create_audio_track(p.get("index", -1)), main_thread=True
    ),
    "create_clip": Command(
        lambda s, p: s._create_clip(
            p.get("track_index", 0), p.get("clip_index", 0), p.get("length", 4.0)
        ),
        main_thread=True,
    ),
    "create_midi_track": Command(
        lambda s, p: s._create_midi_track(p.get("index", -1)), main_thread=True
    ),
    "create_return_track": Command(lambda s, p: s._create_return_track(), main_thread=True),
    "delete_arrangement_clip": Command(
        lambda s, p: s._delete_arrangement_clip(p.get("track_index", 0), p.get("clip_index", 0)),
        main_thread=True,
    ),
    "disarm_track": Command(lambda s, p: s._arm_track(p["track_index"], False), main_thread=True),
    "draw_automation_curve": Command(
        lambda s, p: s._draw_automation_curve(
            p.get("track_index", 0),
            p.get("device_name", ""),
            p.get("parameter_name", ""),
            p.get("start_time", 0.0),
            p.get("end_time", 4.0),
            p.get("start_value", 0.0),
            p.get("end_value", 1.0),
            p.get("curve_type", "linear"),
            p.get("num_points", 10),
        ),
        main_thread=True,
    ),
    "drum_rack_management": Command(
        lambda s, p: s._drum_rack_management(p), main_thread=True, timeout=30.0
    ),
    "duplicate_clip_to_arrangement": Command(
        lambda s, p: s._duplicate_clip_to_arrangement(
            p.get("track_index", 0), p.get("clip_index", 0), p.get("destination_time", 0.0)
        ),
        main_thread=True,
    ),
    "ensure_midi_program_change_bridge": Command(
        lambda s, p: s._ensure_midi_program_change_bridge(p), main_thread=True
    ),
    "finish_audio_capture": Command(
        lambda s, p: s._finish_audio_capture(p), main_thread=True, timeout=25.0
    ),
    "fire_clip": Command(
        lambda s, p: s._fire_clip(p.get("track_index", 0), p.get("clip_index", 0)), main_thread=True
    ),
    "get_arrangement_automation": Command(
        lambda s, p: s._get_arrangement_automation(
            p.get("track_index", 0), p.get("device_name", ""), p.get("parameter_name", "")
        ),
        main_thread=False,
    ),
    "get_arrangement_clip_notes": Command(
        lambda s, p: s._get_arrangement_clip_notes(p.get("track_index", 0), p.get("clip_index", 0)),
        main_thread=False,
    ),
    "get_arrangement_clips": Command(
        lambda s, p: s._get_arrangement_clips(p.get("track_index", 0)), main_thread=False
    ),
    "get_automation_recording_status": Command(
        lambda s, p: s._get_automation_recording_status(), main_thread=False
    ),
    "get_browser_categories": Command(_unsupported_browser_command, main_thread=False),
    "get_browser_item": Command(
        lambda s, p: s._get_browser_item(p.get("uri", None), p.get("path", None)), main_thread=False
    ),
    "get_browser_items": Command(_unsupported_browser_command, main_thread=False),
    "get_browser_items_at_path": Command(
        lambda s, p: s.get_browser_items_at_path(p.get("path", "")), main_thread=False
    ),
    "get_browser_tree": Command(
        lambda s, p: s.get_browser_tree(p.get("category_type", "all")), main_thread=False
    ),
    "get_clip_envelope": Command(
        lambda s, p: s._get_clip_envelope(
            p.get("track_index", 0),
            p.get("clip_index", 0),
            p.get("device_name", ""),
            p.get("parameter_name", ""),
        ),
        main_thread=False,
    ),
    "get_clip_program_change": Command(
        lambda s, p: s._get_clip_program_change(p.get("track_index", 0), p.get("clip_index", 0)),
        # Reading these fields selects a track, slot and clip in Live's Detail View.
        main_thread=True,
    ),
    "get_cue_points": Command(lambda s, p: s._get_cue_points(), main_thread=False),
    "get_device_parameters": Command(
        lambda s, p: s._get_device_parameters(p.get("track_index", 0), p.get("device_index", 0)),
        main_thread=False,
    ),
    "get_group_info": Command(
        lambda s, p: s._get_group_info(p.get("track_index", 0)), main_thread=False
    ),
    "get_notes": Command(
        lambda s, p: s._get_notes_from_clip(p.get("track_index", 0), p.get("clip_index", 0)),
        main_thread=False,
    ),
    "get_plugin_presets": Command(
        lambda s, p: s._get_plugin_presets(p.get("track_index", 0), p.get("device_index", 0)),
        main_thread=False,
    ),
    "get_session_info": Command(lambda s, p: s._get_session_info(), main_thread=False),
    "get_sidechain_routing": Command(
        lambda s, p: s._get_sidechain_routing(p.get("track_index", 0), p.get("device_index", 0)),
        main_thread=False,
    ),
    "get_track_info": Command(
        lambda s, p: s._get_track_info(p.get("track_index", 0)), main_thread=False
    ),
    "get_track_input_routing": Command(
        lambda s, p: s._get_track_input_routing(p.get("track_index", 0)), main_thread=False
    ),
    "get_track_monitoring": Command(
        lambda s, p: s._get_track_monitoring(p.get("track_index", 0)), main_thread=False
    ),
    "get_track_routing_info": Command(
        lambda s, p: s._get_track_routing_info(p.get("track_index", 0)), main_thread=False
    ),
    "group_tracks": Command(
        lambda s, p: s._group_tracks(p.get("track_indices", [])), main_thread=True
    ),
    "inspect_clip_program_change_debug": Command(
        lambda s, p: s._inspect_clip_program_change_debug(
            p.get("track_index", 0), p.get("clip_index", 0)
        ),
        main_thread=True,
    ),
    "jump_by": Command(lambda s, p: s._jump_by(p.get("beats", 0.0)), main_thread=True),
    "jump_to_cue_point": Command(
        lambda s, p: s._jump_to_cue_point(p.get("index", 0)), main_thread=True
    ),
    "load_audio_sample": Command(
        lambda s, p: s._load_audio_sample(
            p.get("track_index", 0), p.get("clip_index", 0), p.get("sample_path", "")
        ),
        main_thread=True,
    ),
    "load_browser_item": Command(
        lambda s, p: s._load_browser_item(p.get("track_index", 0), p.get("item_uri", "")),
        main_thread=True,
        timeout=30.0,
    ),
    "load_simpler_with_sample": Command(
        lambda s, p: s._load_simpler_with_sample(
            p.get("track_index", 0), p.get("sample_path", ""), p.get("device_type", "Simpler")
        ),
        main_thread=True,
    ),
    "midi_program_change_status": Command(
        lambda s, p: s._midi_program_change_status(p), main_thread=False
    ),
    "mute_track": Command(lambda s, p: s._set_track_mute(p["track_index"], True), main_thread=True),
    "native_program_change_status": Command(
        lambda s, p: s._native_program_change_status(p), main_thread=False
    ),
    "prepare_audio_capture": Command(lambda s, p: s._prepare_audio_capture(p), main_thread=True),
    "remove_arrangement_clip_notes": Command(
        lambda s, p: s._remove_arrangement_clip_notes(
            p.get("track_index", 0),
            p.get("clip_index", 0),
            p.get("from_time", 0.0),
            p.get("time_span", 1000000000.0),
            p.get("from_pitch", 0),
            p.get("pitch_span", 128),
        ),
        main_thread=True,
    ),
    "remove_notes_extended": Command(
        lambda s, p: s._remove_notes_extended(
            p.get("track_index", 0),
            p.get("clip_index", 0),
            p.get("from_time", 0.0),
            p.get("time_span", 1000000000.0),
            p.get("from_pitch", 0),
            p.get("pitch_span", 128),
        ),
        main_thread=True,
    ),
    "select_plugin_preset": Command(
        lambda s, p: s._select_plugin_preset(
            p.get("track_index", 0),
            p.get("device_index", 0),
            p.get("preset_index", None),
            p.get("preset_name", None),
        ),
        main_thread=True,
    ),
    "send_clip_program_change": Command(
        lambda s, p: s._send_clip_program_change(
            p.get("track_index", 0), p.get("clip_index", 0), p
        ),
        main_thread=True,
    ),
    "send_midi_program_change": Command(
        lambda s, p: s._send_midi_program_change(p), main_thread=True
    ),
    "send_native_program_change": Command(
        lambda s, p: s._send_native_program_change(p), main_thread=True
    ),
    "set_arrangement_automation": Command(
        lambda s, p: s._set_arrangement_automation(
            p.get("track_index", 0),
            p.get("device_name", ""),
            p.get("parameter_name", ""),
            p.get("envelope_points", []),
        ),
        main_thread=True,
    ),
    "set_arrangement_clip_name": Command(
        lambda s, p: s._set_arrangement_clip_name(
            p.get("track_index", 0), p.get("clip_index", 0), p.get("name", "")
        ),
        main_thread=True,
    ),
    "set_clip_envelope": Command(
        lambda s, p: s._set_clip_envelope(
            p.get("track_index", 0),
            p.get("clip_index", 0),
            p.get("device_name", ""),
            p.get("parameter_name", ""),
            p.get("envelope_points", []),
        ),
        main_thread=True,
    ),
    "set_clip_length": Command(
        lambda s, p: s._set_clip_length(
            p.get("track_index", 0), p.get("clip_index", 0), p.get("length", 4.0)
        ),
        main_thread=True,
    ),
    "set_clip_loop": Command(
        lambda s, p: s._set_clip_loop(
            p.get("track_index", 0), p.get("clip_index", 0), p.get("loop", True)
        ),
        main_thread=True,
    ),
    "set_clip_name": Command(
        lambda s, p: s._set_clip_name(
            p.get("track_index", 0), p.get("clip_index", 0), p.get("name", "")
        ),
        main_thread=True,
    ),
    "set_clip_program_change": Command(
        lambda s, p: s._set_clip_program_change(p.get("track_index", 0), p.get("clip_index", 0), p),
        main_thread=True,
    ),
    "set_device_parameter": Command(
        lambda s, p: s._set_device_parameter(
            p.get("track_index", 0),
            p.get("device_index", 0),
            p.get("parameter_name", None),
            p.get("parameter_index", None),
            p.get("value", None),
        ),
        main_thread=True,
    ),
    "set_eq_band": Command(
        lambda s, p: s._set_eq_band(
            p.get("track_index", 0),
            p.get("device_index", 0),
            p.get("band_index", 0),
            p.get("frequency", None),
            p.get("gain", None),
            p.get("q", None),
            p.get("filter_type", None),
        ),
        main_thread=True,
    ),
    "set_eq_global": Command(
        lambda s, p: s._set_eq_global(
            p.get("track_index", 0),
            p.get("device_index", 0),
            p.get("scale", None),
            p.get("mode", None),
            p.get("oversampling", None),
        ),
        main_thread=True,
    ),
    "set_loop_enabled": Command(
        lambda s, p: s._set_loop_enabled(p.get("enabled", True)), main_thread=True
    ),
    "set_loop_range": Command(
        lambda s, p: s._set_loop_range(p.get("start", 0.0), p.get("length", 4.0)), main_thread=True
    ),
    "set_send_level": Command(
        lambda s, p: s._set_send_level(
            p.get("track_index", 0), p.get("send_index", 0), p.get("value", 0.0)
        ),
        main_thread=True,
    ),
    "set_sidechain_routing": Command(
        lambda s, p: s._set_sidechain_routing(
            p.get("track_index", 0), p.get("device_index", 0), p.get("sidechain_track_index", 0)
        ),
        main_thread=True,
    ),
    "set_song_time": Command(lambda s, p: s._set_song_time(p.get("time", 0.0)), main_thread=True),
    "set_tempo": Command(lambda s, p: s._set_tempo(p.get("tempo", 120.0)), main_thread=True),
    "set_track_input_routing": Command(
        lambda s, p: s._set_track_input_routing(
            p.get("track_index", 0), p.get("input_type", ""), p.get("input_channel", None)
        ),
        main_thread=True,
    ),
    "set_track_monitoring": Command(
        lambda s, p: s._set_track_monitoring(
            p.get("track_index", 0), p.get("monitoring_state", "Auto")
        ),
        main_thread=True,
    ),
    "set_track_name": Command(
        lambda s, p: s._set_track_name(p.get("track_index", 0), p.get("name", "")), main_thread=True
    ),
    "set_track_pan": Command(
        lambda s, p: s._set_track_pan(p["track_index"], p["pan"]), main_thread=True
    ),
    "set_track_volume": Command(
        lambda s, p: s._set_track_volume(p.get("track_index", 0), p.get("value", 0.0)),
        main_thread=True,
    ),
    "solo_track": Command(lambda s, p: s._set_track_solo(p["track_index"], True), main_thread=True),
    "start_audio_capture": Command(
        lambda s, p: s._start_audio_capture(p), main_thread=True, timeout=25.0
    ),
    "start_automation_recording": Command(
        lambda s, p: s._start_automation_recording(p.get("track_index", None)), main_thread=True
    ),
    "start_playback": Command(lambda s, p: s._start_playback(), main_thread=True),
    "start_recording": Command(lambda s, p: s._start_recording(), main_thread=True),
    "stop_automation_recording": Command(
        lambda s, p: s._stop_automation_recording(), main_thread=True
    ),
    "stop_clip": Command(
        lambda s, p: s._stop_clip(p.get("track_index", 0), p.get("clip_index", 0)), main_thread=True
    ),
    "stop_playback": Command(lambda s, p: s._stop_playback(), main_thread=True),
    "stop_recording": Command(lambda s, p: s._stop_recording(), main_thread=True),
    "ungroup_tracks": Command(
        lambda s, p: s._ungroup_tracks(p.get("group_track_index", 0)), main_thread=True
    ),
    "unmute_track": Command(
        lambda s, p: s._set_track_mute(p["track_index"], False), main_thread=True
    ),
    "unsolo_track": Command(
        lambda s, p: s._set_track_solo(p["track_index"], False), main_thread=True
    ),
}


def process_command(surface: "AbletonMCP", command: Payload) -> Payload:
    """Resolve a single wire command and always return a status envelope."""
    name = command.get("type")
    params = command.get("params", {})
    if not isinstance(name, str) or name not in COMMANDS:
        return {"status": "error", "message": "Unknown command: " + str(name)}
    if not isinstance(params, dict):
        return {"status": "error", "message": "Command params must be an object"}
    spec = COMMANDS[name]

    def execute() -> object:
        return spec.handler(surface, params)

    try:
        if spec.main_thread:
            result = run_on_main_thread(surface.schedule_message, execute, spec.timeout)
        else:
            result = execute()
        if not isinstance(result, dict):
            raise TypeError("Command did not return a result object")
        return {"status": "success", "result": result}
    except Exception as error:  # noqa: BLE001 - every host failure needs a wire response
        surface.log_message("Error processing command " + name + ": " + type(error).__name__)
        return {"status": "error", "message": str(error)}
