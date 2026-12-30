"""Additional v1 actions. Required clip coordinates follow the original adapter signatures."""

from ableton_mcp.contracts.models import ActionSpec, ToolSpec


def _action(
    name: str,
    description: str,
    required: str = "",
    optional: str = "",
    *,
    any_of: str = "",
    enums: dict[str, list[str]] | None = None,
) -> ActionSpec:
    return {
        "name": name,
        "description": description,
        "required_top_level": [],
        "required_params": required.split(),
        "optional_params": optional.split(),
        "required_any_params": [any_of.split()] if any_of else [],
        "param_enums": enums or {},
    }


def _tool(name: str, description: str, *actions: ActionSpec) -> ToolSpec:
    return {
        "name": name,
        "description": description,
        "required_top_level": ["action"],
        "optional_top_level": ["params"],
        "top_level_enums": {},
        "params_location": "params",
        "actions": list(actions),
        "examples": [],
    }


def _notes(arrangement: bool) -> list[ActionSpec]:
    index = "clip_index " if arrangement else ""
    ids = index + "target_id clip_id notes"
    return [
        _action(
            "get_addressed_notes",
            "Read note IDs, target_id, clip_id and extended fields. Times in bars.",
            index,
        ),
        _action(
            "modify_notes",
            "Edit by note_id and changed fields only. Use start and length in bars.",
            ids,
        ),
        _action(
            "add_extended_notes",
            "Add notes including probability, velocity_deviation and release_velocity.",
            ids,
        ),
    ]


_SETTINGS = "tempo signature_numerator signature_denominator metronome overdub arrangement_overdub groove_amount swing_amount root_note scale_mode"
_MIX = "volume volume_db panning sends mute solo arm exclusive_solo"
_ROUTE = "input_type input_channel output_type output_channel"
_TGT = "track_index target_id"
_CLIP = _TGT + " clip_index clip_id"
_DEVICE = _TGT + " device_path device_id"
_FILE = "start_s end_s bpm"

EXTENSIONS = {
    "session_control": [
        _action("get_transport", "Read supported song settings and transport."),
        _action(
            "set_song_settings",
            "Preflight and change supported song settings.",
            optional=_SETTINGS,
            any_of=_SETTINGS,
        ),
        _action("stop_all_clips", "Request a quantized stop across Session clips."),
        _action("switch_to_arrangement_view", "Show the Arrangement."),
        _action("get_locators", "Read named locators and IDs."),
        _action(
            "create_locator",
            "Create or rename a locator at a bar position while stopped.",
            "time name",
        ),
        _action("jump_to_cue", "Seek to a verified locator while stopped.", "cue_index cue_id"),
    ],
    "browser_navigation": [
        _action(
            "search_browser",
            "Find items by name, returning concrete URIs and search limits.",
            "query",
            "category max_depth max_nodes max_results max_ms",
        ),
        _action(
            "get_browser_folders",
            "Inspect a bounded browser subtree.",
            optional="path max_depth max_nodes max_ms",
        ),
    ],
    "browser_loading": [
        _action(
            "load_drum_kit",
            "Load a rack and the first loadable kit at this path.",
            "track_index rack_uri kit_path",
        )
    ],
    "notes_management": _notes(False),
    "arrangement_clip_management": _notes(True),
}

ADDITIONS = [
    _tool(
        "runtime_info",
        "Inspect runtime capabilities and policy.",
        _action(
            "status",
            "Inspect the installed Remote Script, optional integrations and effective permissions.",
        ),
        _action("offline", "Inspect local dependencies without contacting Live."),
    ),
    _tool(
        "project_state",
        "Read bounded project state. Use returned IDs for guarded edits.",
        _action("get_tracks_overview", "Read compact track summaries.", optional="offset limit"),
        _action("get_structure", "Inspect tracks and scenes.", optional="offset limit"),
        _action(
            "get_target_identity",
            "Resolve current track, scene or clip and slot IDs.",
            optional="track_index track_type scene_index clip_index location",
            enums={"location": ["session", "arrangement"]},
        ),
        _action(
            "get_session_snapshot",
            "Inspect both views, mixer and devices. Request notes and parameters only as needed.",
            optional="include_notes include_params offset limit",
        ),
        _action(
            "check_arrangement_sync",
            "Check clip starts, overlaps and gaps against the meter.",
            optional="bar_beats",
        ),
    ),
    _tool(
        "structure_management",
        "Guarded structural edits. Read identities before writing.",
        _action(
            "create_track",
            "Insert a track. Optional first MIDI clip length in bars.",
            "kind",
            "index name clip_length",
            enums={"kind": ["midi", "audio"]},
        ),
        _action("create_scene", "Create a scene.", optional="name index"),
        _action("rename_scene", "Rename a scene.", "scene_index scene_id name"),
        _action("duplicate_scene", "Duplicate a scene.", "scene_index scene_id"),
        _action("delete_scene", "Delete a scene when enabled.", "scene_index scene_id"),
        _action("duplicate_track", "Duplicate a track.", _TGT),
        _action("delete_track", "Delete a track when enabled.", _TGT),
        _action("rename_track", "Rename a verified track.", _TGT + " name"),
        _action(
            "duplicate_clip",
            "Copy a Session clip into an empty slot.",
            _CLIP + " destination_index destination_slot_id",
        ),
        _action("delete_clip", "Delete a verified Session clip when enabled.", _CLIP),
        _action("rename_clip", "Rename a verified Session clip.", _CLIP + " name"),
        _action(
            "create_audio_clip",
            "Import a local audio file into an empty audio slot.",
            _TGT + " clip_index slot_id path",
        ),
    ),
    _tool(
        "mixer_control",
        "Address track, return or master by track_type. With explicit return use its local index.",
        _action(
            "get_mixer_state",
            "Read levels, sends, meters and identity.",
            optional="track_index track_type",
        ),
        _action(
            "set_track_mixer",
            "Set volume or volume_db (number or silence), panning, sends or switches.",
            _TGT,
            "track_type " + _MIX,
            any_of=_MIX,
        ),
        _action("get_track_routing", "Read exact route names.", optional="track_index track_type"),
        _action(
            "set_track_routing",
            "Change one routing type or channel and reread before dependent changes.",
            _TGT,
            "track_type " + _ROUTE,
            any_of=_ROUTE,
        ),
    ),
    _tool(
        "rack_control",
        "Use device_path arrays alternating device and chain indices. Read IDs first.",
        _action(
            "get_device_chain",
            "Inspect nested devices, parameters and IDs.",
            "track_index",
            "track_type",
        ),
        _action("get_rack", "Inspect rack chains.", "track_index device_path", "track_type"),
        _action(
            "get_simpler",
            "Read Simpler sample and controls.",
            "track_index device_path",
            "track_type",
        ),
        _action(
            "set_device_parameter_value",
            "Supply exactly one native or displayed value.",
            _DEVICE + " parameter_index parameter_id",
            "track_type value display_value",
            any_of="value display_value",
        ),
        _action(
            "set_rack_chain",
            "Set chain controls.",
            _DEVICE + " chain_index chain_id",
            "track_type mute solo volume panning",
            any_of="mute solo volume panning",
        ),
        _action(
            "edit_simpler",
            "Change supported Simpler settings.",
            _DEVICE,
            "track_type voices retrigger playback_mode",
            any_of="voices retrigger playback_mode",
        ),
        _action(
            "map_rack_magnitude",
            "Map nested blend controls to Macro 1 if supported.",
            _DEVICE,
            "track_type macro_name",
        ),
    ),
    _tool(
        "midi_transform",
        "Preview edits offline without modifying Live.",
        _action(
            "preview",
            "Times in bars. ops supports transpose, scale, quantize, swing, offset, role_offsets, velocity, articulation and seeded humanize.",
            "notes ops clip_length",
        ),
    ),
    _tool(
        "audio_analysis",
        "Local file analysis. Estimates are heuristic. Loopback requires explicit input selection.",
        _action("analyze_file", "Analyze a local audio file.", "path", _FILE),
        _action("analyze_capture", "Measure a local audio capture.", "path", _FILE),
        _action(
            "compare", "Compare a mix against a local reference.", "path reference_path", _FILE
        ),
        _action(
            "release_recording", "Release an owned temporary recording after saving a copy.", "path"
        ),
        _action("list_inputs", "List available macOS loopback inputs."),
        _action(
            "record_loopback",
            "Record up to 30 seconds from an explicitly selected input.",
            "device",
            "seconds",
        ),
    ),
    _tool(
        "session_feedback",
        "User-directed local feedback only. Consent is set outside the model.",
        _action("status", "Read consent and storage status."),
        _action("configure", "Set retention limits only.", optional="retention_days max_events"),
        _action("history", "Read recent local events.", optional="limit"),
        _action("clear", "Clear local history."),
        _action("submit_intent", "Record a goal.", "text", "level"),
        _action("rate_last_action", "Rate an action from 1 to 5.", "rating", "tags note"),
        _action("reject_last_action", "Record a rejection.", "reason"),
        _action(
            "prefer_candidate",
            "Compare two candidates.",
            "candidate_a candidate_b winner",
            "reason",
            enums={"winner": ["a", "b", "tie"]},
        ),
        _action(
            "record_audition",
            "Record whether an audition was kept.",
            "uri kept",
            "search_query dwell_ms",
        ),
    ),
]
