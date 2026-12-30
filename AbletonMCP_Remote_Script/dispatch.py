"""Wire command names, parameter mapping and main-thread scheduling policy.

Keep the registry independent of Live imports. Only the Live entry point needs
a running control surface. Each handler receives a surface and one JSON object.
"""

import socket
from collections.abc import Generator as GeneratorType
from typing import TYPE_CHECKING, Callable, Dict, Optional

from .host import LIVE_API_ERRORS, Payload
from .production import HANDLERS, guard_arrangement_delete
from .safety import Policy, category, load_policy, nested_commands
from .scheduling import MainThreadQueue, Stepper, run_on_main_thread
from .transport import MAX_REQUEST_BYTES
from .version import PROTOCOL_VERSION, SCRIPT_VERSION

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
    "audio_capture_status": Command(lambda s, p: s._audio_capture_status(p), main_thread=True),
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
        lambda s, p: (
            s._create_audio_track(p.get("index", -1), p["name"])
            if p.get("name")
            else s._create_audio_track(p.get("index", -1))
        ),
        main_thread=True,
    ),
    "create_clip": Command(
        lambda s, p: s._create_clip(
            p.get("track_index", 0), p.get("clip_index", 0), p.get("length", 4.0)
        ),
        main_thread=True,
    ),
    "create_midi_track": Command(
        lambda s, p: (
            s._create_midi_track(p.get("index", -1), p["name"])
            if p.get("name")
            else s._create_midi_track(p.get("index", -1))
        ),
        main_thread=True,
    ),
    "create_return_track": Command(
        lambda s, p: (
            s._create_return_track(p["name"]) if p.get("name") else s._create_return_track()
        ),
        main_thread=True,
    ),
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
        main_thread=True,
    ),
    "get_arrangement_clip_notes": Command(
        lambda s, p: s._get_arrangement_clip_notes(p.get("track_index", 0), p.get("clip_index", 0)),
        main_thread=True,
    ),
    "get_arrangement_clips": Command(
        lambda s, p: s._get_arrangement_clips(p.get("track_index", 0)), main_thread=True
    ),
    "get_automation_recording_status": Command(
        lambda s, p: s._get_automation_recording_status(), main_thread=True
    ),
    "get_browser_categories": Command(_unsupported_browser_command, main_thread=False),
    "get_browser_item": Command(
        lambda s, p: s._get_browser_item(p.get("uri", None), p.get("path", None)), main_thread=True
    ),
    "get_browser_items": Command(_unsupported_browser_command, main_thread=False),
    "get_browser_items_at_path": Command(
        lambda s, p: s.get_browser_items_at_path(p.get("path", "")), main_thread=True
    ),
    "get_browser_tree": Command(
        lambda s, p: s.get_browser_tree(p.get("category_type", "all")), main_thread=True
    ),
    "get_clip_envelope": Command(
        lambda s, p: s._get_clip_envelope(
            p.get("track_index", 0),
            p.get("clip_index", 0),
            p.get("device_name", ""),
            p.get("parameter_name", ""),
        ),
        main_thread=True,
    ),
    "get_clip_program_change": Command(
        lambda s, p: s._get_clip_program_change(p.get("track_index", 0), p.get("clip_index", 0)),
        # Reading these fields selects a track, slot and clip in Live's Detail View.
        main_thread=True,
    ),
    "get_cue_points": Command(lambda s, p: s._get_cue_points(), main_thread=True),
    "get_device_parameters": Command(
        lambda s, p: s._get_device_parameters(p.get("track_index", 0), p.get("device_index", 0)),
        main_thread=True,
    ),
    "get_group_info": Command(
        lambda s, p: s._get_group_info(p.get("track_index", 0)), main_thread=True
    ),
    "get_notes": Command(
        lambda s, p: s._get_notes_from_clip(p.get("track_index", 0), p.get("clip_index", 0)),
        main_thread=True,
    ),
    "get_plugin_presets": Command(
        lambda s, p: s._get_plugin_presets(p.get("track_index", 0), p.get("device_index", 0)),
        main_thread=True,
    ),
    "get_session_info": Command(lambda s, p: s._get_session_info(), main_thread=True),
    "get_sidechain_routing": Command(
        lambda s, p: s._get_sidechain_routing(p.get("track_index", 0), p.get("device_index", 0)),
        main_thread=True,
    ),
    "get_track_info": Command(
        lambda s, p: s._get_track_info(p.get("track_index", 0)), main_thread=True
    ),
    "get_track_input_routing": Command(
        lambda s, p: s._get_track_input_routing(p.get("track_index", 0)), main_thread=True
    ),
    "get_track_monitoring": Command(
        lambda s, p: s._get_track_monitoring(p.get("track_index", 0)), main_thread=True
    ),
    "get_track_routing_info": Command(
        lambda s, p: s._get_track_routing_info(p.get("track_index", 0)), main_thread=True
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
        lambda s, p: s._midi_program_change_status(p), main_thread=True
    ),
    "mute_track": Command(lambda s, p: s._set_track_mute(p["track_index"], True), main_thread=True),
    "native_program_change_status": Command(
        lambda s, p: s._native_program_change_status(p), main_thread=True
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
            p.get("envelope_points"),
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
            p.get("envelope_points"),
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


def _script_info(
    surface: "AbletonMCP", params: Payload, policy: Optional[Policy] = None
) -> Payload:
    if policy is None:
        policy = load_policy(COMMANDS.keys())
    saved = _saved_set(surface)
    names = sorted(
        name for name, spec in COMMANDS.items() if spec.handler != _unsupported_browser_command
    )
    permissions = {name: policy.available(name, saved) for name in names}
    permissions["delete"] = policy.permits("", "delete", saved, category_only=True)
    permissions["drum_rack_management.inspect"] = policy.permits(
        "drum_rack_management", None, saved
    )
    return {
        "script_version": SCRIPT_VERSION,
        "protocol_version": PROTOCOL_VERSION,
        "instance_id": surface._production_instance,
        "max_request_bytes": MAX_REQUEST_BYTES,
        "arrangement_no_overwrite": True,
        "capabilities": names,
        "permissions": permissions,
        "legacy": False,
        "policy_valid": not policy.invalid,
    }


def _drain_events(surface: "AbletonMCP", params: Payload) -> Payload:
    from .observer import drain

    return drain(surface, params)


COMMANDS["drain_passive_events"] = Command(_drain_events, main_thread=True)
COMMANDS["get_script_info"] = Command(_script_info, main_thread=True)
_PRODUCTION_TIMEOUTS = {
    "create_audio_clip": 60.0,
    "load_drum_kit": 30.0,
    "get_session_snapshot": 25.0,
    "check_arrangement_sync": 25.0,
}
for _name, _handler in HANDLERS.items():
    if _name in COMMANDS:
        raise RuntimeError("Duplicate Remote Script handler " + _name)
    COMMANDS[_name] = Command(
        _handler, main_thread=True, timeout=_PRODUCTION_TIMEOUTS.get(_name, 10.0)
    )


def _saved_set(surface: "AbletonMCP") -> bool:
    # A missing/invalid file_path is never proof the set is disposable.
    try:
        path = getattr(surface._song, "file_path", None)
    except LIVE_API_ERRORS:
        return True
    return not isinstance(path, str) or path != ""


def _execute(
    surface: "AbletonMCP", name: str, params: Payload, group: Optional[str], policy: Policy
) -> Stepper:
    """Policy, identities, mutation, verification and cleanup run on the Live thread."""
    if name == "get_script_info":
        # Reuse the policy loaded on the worker. Avoid file reads in the display timer.
        return _script_info(surface, params, policy)
    saved = _saved_set(surface)
    policy.require(name, group, saved)
    for nested in nested_commands(name, params):
        policy.require(nested, category(nested, {}), saved)
    if name in ("send_clip_program_change", "send_native_program_change"):
        # Overwrite any identically named wire fields with trusted host decisions.
        params = {
            **params,
            "_allow_create_clip": policy.available("create_clip", saved),
            "_allow_create_scene": policy.available("edit_structure", saved),
        }
    if group == "delete" and name == "edit_structure":
        policy.require(name, "structure", saved)
    if name == "delete_arrangement_clip" and ("target_id" in params or "clip_id" in params):
        guard_arrangement_delete(surface, params)
    song = vars(surface).get("_song")
    begin = getattr(song, "begin_undo_step", None)
    end = getattr(song, "end_undo_step", None)
    opened = group is not None and group != "undo" and callable(begin) and callable(end)
    if opened and callable(begin):
        begin()
    try:
        result = COMMANDS[name].handler(surface, params)
        if isinstance(result, GeneratorType):
            result = yield from result
        return result
    finally:
        if opened and callable(end):
            end()


def _finish_sync(steps: Stepper) -> object:
    """For host adapters implementing schedule_message without a display queue."""
    try:
        for _ in range(1024):
            next(steps)
        raise TimeoutError("Too many deferred steps")
    except StopIteration as done:
        return done.value
    finally:
        steps.close()


def _error(name: str, error: Exception) -> Payload:
    code = "invalid_request" if isinstance(error, (ValueError, IndexError)) else "execution_failed"
    details = getattr(error, "details", {})
    return {
        "status": "error",
        "message": str(error),
        "error": {
            "code": getattr(error, "code", code),
            "command": name,
            "details": details,
        },
    }


def process_command(
    surface: "AbletonMCP", command: Payload, client: Optional[socket.socket] = None
) -> Payload:
    """Resolve one wire command, always returning a status envelope."""
    name = command.get("type")
    params = command.get("params", {})
    if not isinstance(name, str) or name not in COMMANDS:
        return {"status": "error", "message": "Unknown command: " + str(name)}
    if not isinstance(params, dict):
        return {"status": "error", "message": "Command params must be an object"}
    spec = COMMANDS[name]
    try:
        if not spec.main_thread:
            # Only two unsupported legacy aliases reach this path. Neither accesses Live.
            return {
                "status": "error",
                "message": "Unsupported browser command. Use get_browser_tree or get_browser_items_at_path.",
            }
        if name == "drain_passive_events":
            from .observer import consent_generation

            params = {**params, "_consent": consent_generation()}
        group = category(name, params)
        policy = load_policy(COMMANDS.keys())
        steps = _execute(surface, name, params, group, policy)
        queue = getattr(surface, "_command_queue", None)
        if isinstance(queue, MainThreadQueue):
            result = queue.submit(steps, spec.timeout, exclusive=group is not None, client=client)
        else:
            result = run_on_main_thread(
                surface.schedule_message, lambda: _finish_sync(steps), spec.timeout
            )
        if not isinstance(result, dict):
            raise TypeError("Command did not return a result object")
        return {"status": "success", "result": result}
    except Exception as error:  # noqa: BLE001 - every host failure needs a wire response
        return _error(name, error)
