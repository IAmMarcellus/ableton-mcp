# Machine-readable tool contracts for consolidated AbletonMCP tools.
from collections.abc import Iterable
from copy import deepcopy

from ableton_mcp.contracts.models import ActionSpec, ToolCatalog, ToolSpec, action_help
from ableton_mcp.contracts.production import ADDITIONS, EXTENSIONS

TOOL_CONTRACT_SCHEMA_VERSION = 1


def _action(
    name: str,
    description: str,
    *,
    required_top_level: Iterable[str] = (),
    required_params: Iterable[str] = (),
    optional_params: Iterable[str] = (),
    required_any_params: Iterable[Iterable[str]] = (),
    param_enums: dict[str, list[str]] | None = None,
) -> ActionSpec:
    return {
        "name": name,
        "description": description,
        "required_top_level": list(required_top_level),
        "required_params": list(required_params),
        "optional_params": list(optional_params),
        "required_any_params": [list(group) for group in required_any_params],
        "param_enums": param_enums or {},
    }


def _tool(
    name: str,
    description: str,
    *,
    required_top_level: Iterable[str] = (),
    optional_top_level: Iterable[str] = (),
    top_level_enums: dict[str, list[str]] | None = None,
    actions: Iterable[ActionSpec] = (),
    examples: Iterable[dict[str, object]] = (),
) -> ToolSpec:
    return {
        "name": name,
        "description": description,
        "required_top_level": list(required_top_level),
        "optional_top_level": list(optional_top_level),
        "top_level_enums": top_level_enums or {},
        "params_location": "params",
        "actions": list(actions),
        "examples": list(examples),
    }


TOOL_CONTRACTS: list[ToolSpec] = [
    _tool(
        "session_control",
        "Control session-level operations.",
        required_top_level=["action"],
        optional_top_level=["params"],
        actions=[
            _action("get_info", "Get detailed information about the current Ableton session."),
            _action("set_tempo", "Set the tempo.", required_params=["tempo"]),
            _action("start_playback", "Start playback."),
            _action("stop_playback", "Stop playback."),
            _action("continue_playing", "Continue Arrangement playback."),
            _action("set_playhead", "Set playhead position in bars.", required_params=["time"]),
            _action("jump_by", "Jump playhead by bars.", required_params=["bars"]),
            _action("get_cue_points", "Get Arrangement cue points."),
            _action("jump_to_cue_point", "Jump to cue point by index.", required_params=["index"]),
            _action(
                "set_loop_range",
                "Set Arrangement loop range in bars.",
                required_params=["start", "length"],
            ),
            _action(
                "set_loop_enabled",
                "Enable or disable Arrangement looping.",
                required_params=["enabled"],
            ),
        ],
    ),
    _tool(
        "track_management",
        "Manage existing tracks.",
        required_top_level=["action"],
        optional_top_level=["track_index", "params"],
        actions=[
            *[
                _action(action, f"Run track action {action}.", required_top_level=["track_index"])
                for action in [
                    "get_info",
                    "arm",
                    "disarm",
                    "mute",
                    "unmute",
                    "solo",
                    "unsolo",
                    "ungroup",
                    "get_group_info",
                ]
            ],
            _action(
                "set_name",
                "Set track name.",
                required_top_level=["track_index"],
                required_params=["name"],
            ),
            _action(
                "set_volume",
                "Set track volume.",
                required_top_level=["track_index"],
                required_any_params=[["volume", "value"]],
            ),
            _action(
                "set_pan",
                "Set track pan.",
                required_top_level=["track_index"],
                required_params=["pan"],
            ),
            _action("group", "Group multiple tracks.", required_params=["track_indices"]),
        ],
    ),
    _tool(
        "track_creation",
        "Create new tracks.",
        required_top_level=["track_type"],
        optional_top_level=["name"],
        top_level_enums={"track_type": ["midi", "audio", "return"]},
        examples=[{"track_type": "midi", "name": "Lead"}],
    ),
    _tool(
        "browser_navigation",
        "Navigate the Ableton browser.",
        required_top_level=["action"],
        optional_top_level=["params"],
        actions=[
            _action("get_tree", "Get browser category tree.", optional_params=["category_type"]),
            _action("get_items_at_path", "Get browser items at a path.", required_params=["path"]),
        ],
    ),
    _tool(
        "browser_loading",
        "Load instruments and effects from concrete Ableton browser URIs.",
        required_top_level=["action"],
        optional_top_level=["params"],
        actions=[
            _action(
                "load_instrument_or_effect",
                "Load an instrument or effect.",
                required_params=["track_index", "uri"],
            ),
            _action(
                "ensure_playable_instrument",
                "Check whether a MIDI track has a playable device without loading anything.",
                required_params=["track_index", "role", "note_pitches"],
                param_enums={"role": ["drums", "melodic"]},
            ),
        ],
        examples=[
            {
                "action": "load_instrument_or_effect",
                "params": {"track_index": 0, "uri": "query:Synths#Simpler"},
            }
        ],
    ),
    _tool(
        "drum_rack_management",
        "Create Drum Racks and manage specific pad contents using concrete Ableton browser URIs.",
        required_top_level=["action", "track_index"],
        optional_top_level=["rack_device_index", "params"],
        actions=[
            _action(
                "create",
                "Create a blank Drum Rack and optionally populate pads.",
                required_params=["pads"],
                optional_params=["rack_uri", "name"],
            ),
            _action(
                "update_pads",
                "Set, clear, or copy Drum Rack pads on an existing rack.",
                required_params=["operations"],
            ),
            _action(
                "inspect",
                "Inspect Drum Rack pads, chains, and devices.",
                optional_params=["notes", "include_empty"],
            ),
        ],
        examples=[
            {
                "action": "create",
                "track_index": 0,
                "params": {"pads": [{"note": 36, "uri": "query:Drums#Kick", "mode": "replace"}]},
            }
        ],
    ),
    _tool(
        "clip_management",
        "Manage Session View clips.",
        required_top_level=["action", "track_index", "clip_index"],
        optional_top_level=["params"],
        actions=[
            _action("get_info", "Get clip information."),
            _action("create", "Create a clip.", required_params=["length"]),
            _action("fire", "Fire a clip."),
            _action("stop", "Stop a clip."),
            _action("set_name", "Set clip name.", required_params=["name"]),
            _action("set_length", "Set clip length.", required_params=["length"]),
            _action("set_loop", "Set clip loop state.", required_params=["loop"]),
            _action("get_program_change", "Get MIDI Bank/Sub-bank/Program Change values."),
            _action(
                "set_program_change",
                "Set MIDI Bank/Sub-bank/Program Change values.",
                optional_params=["bank", "sub_bank", "program", "name"],
            ),
            _action(
                "send_program_change",
                "Set Program Change values and fire the clip.",
                required_params=["program"],
                optional_params=["bank", "sub_bank", "length", "name"],
            ),
        ],
    ),
    _tool(
        "native_program_change",
        "Send MIDI Bank/Sub-bank/Program Change using Ableton Live's native MIDI clip fields.",
        required_top_level=["action"],
        optional_top_level=["track_index", "params"],
        actions=[
            _action(
                "status",
                "Inspect reserved native Program Change clip availability.",
                required_top_level=["track_index"],
                optional_params=["reserved_name_prefix"],
            ),
            _action(
                "send",
                "Create/reuse a reserved MIDI clip, set native Program Change values, and fire it.",
                required_top_level=["track_index"],
                required_params=["program"],
                optional_params=[
                    "bank",
                    "sub_bank",
                    "clip_index",
                    "slot_policy",
                    "length",
                    "name",
                    "reserved_name_prefix",
                ],
                param_enums={"slot_policy": ["reserved_empty", "requested"]},
            ),
        ],
    ),
    _tool(
        "notes_management",
        "Manage MIDI notes in Session View clips.",
        required_top_level=["action", "track_index", "clip_index"],
        optional_top_level=["params"],
        actions=[
            _action("get_notes", "Get notes."),
            _action("add_notes", "Add notes.", required_params=["notes"]),
            _action(
                "remove_notes",
                "Remove notes by range.",
                optional_params=["from_time", "time_span", "from_pitch", "pitch_span"],
            ),
            _action("clear_notes", "Clear notes."),
            _action("replace_notes", "Replace notes.", required_params=["notes"]),
        ],
    ),
    _tool(
        "arrangement_clip_management",
        "Manage Arrangement View clips and notes.",
        required_top_level=["action", "track_index"],
        optional_top_level=["params"],
        actions=[
            _action("list_clips", "List Arrangement clips."),
            _action(
                "create_midi_clip",
                "Create Arrangement MIDI clip.",
                optional_params=["start_time", "length"],
            ),
            _action(
                "duplicate_to_arrangement",
                "Duplicate Session clip to Arrangement.",
                required_params=["clip_index"],
                optional_params=["destination_time"],
            ),
            _action("get_notes", "Get Arrangement clip notes.", required_params=["clip_index"]),
            _action(
                "add_notes", "Add Arrangement clip notes.", required_params=["clip_index", "notes"]
            ),
            _action(
                "remove_notes",
                "Remove Arrangement clip notes.",
                required_params=["clip_index"],
                optional_params=["from_time", "time_span", "from_pitch", "pitch_span"],
            ),
            _action("clear_notes", "Clear Arrangement clip notes.", required_params=["clip_index"]),
            _action(
                "replace_notes",
                "Replace Arrangement clip notes.",
                required_params=["clip_index", "notes"],
            ),
            _action("delete_clip", "Delete Arrangement clip.", required_params=["clip_index"]),
            _action(
                "set_name", "Set Arrangement clip name.", required_params=["clip_index", "name"]
            ),
        ],
    ),
    _tool(
        "routing_management",
        "Manage track routing and sends.",
        required_top_level=["action", "track_index"],
        optional_top_level=["params"],
        actions=[
            _action("get_sends", "Get sends."),
            _action("set_send", "Set send level.", required_params=["send_index", "level"]),
            _action("get_routing_info", "Get routing information."),
            _action("get_input_routing", "Get input routing."),
            _action(
                "set_input_routing",
                "Set input routing.",
                required_params=["input_type"],
                optional_params=["input_channel"],
            ),
            _action(
                "set_sidechain",
                "Set sidechain routing.",
                required_params=["device_index", "sidechain_track_index"],
            ),
            _action("get_sidechain", "Get sidechain routing.", required_params=["device_index"]),
        ],
    ),
    _tool(
        "recording_control",
        "Control recording.",
        required_top_level=["action"],
        optional_top_level=["params"],
        actions=[
            _action(name, f"Recording action {name}.")
            for name in ["start", "stop", "get_status", "get_recording_length"]
        ],
    ),
    _tool(
        "device_parameters",
        "Control device parameters.",
        required_top_level=["action", "track_index", "device_index"],
        optional_top_level=["params"],
        actions=[
            _action("get", "Get device parameters."),
            _action(
                "set",
                "Set a parameter.",
                required_params=["value"],
                required_any_params=[["parameter_name", "parameter_index"]],
            ),
            _action("get_plugin_presets", "Get host-exposed plugin preset list."),
            _action(
                "select_plugin_preset",
                "Select a host-exposed plugin preset.",
                required_any_params=[["preset_index", "preset_name"]],
            ),
            _action("get_common", "Get common parameters."),
            _action(
                "set_by_type", "Set parameter by type.", required_params=["parameter_type", "value"]
            ),
            _action("search", "Search parameters.", required_params=["search_term"]),
            _action("get_suggestions", "Get parameter suggestions."),
            _action("set_macro", "Set macro value.", required_params=["macro_number", "value"]),
            _action(
                "set_musical",
                "Set parameter using musical units.",
                required_params=["parameter_name", "value"],
                optional_params=["unit"],
            ),
            _action("get_schema", "Get device parameter schema."),
            _action("get_musical_values", "Get current musical parameter values."),
            _action(
                "validate_musical_value",
                "Validate musical parameter value.",
                required_params=["parameter_name", "value"],
            ),
        ],
    ),
    _tool(
        "midi_program_change",
        "Send MIDI Bank/Sub-bank/Program Change through the AbletonMCP Max for Live bridge.",
        required_top_level=["action"],
        optional_top_level=["track_index", "params"],
        actions=[
            _action(
                "status",
                "Check Program Change bridge helper status.",
                optional_params=["helper_port"],
            ),
            _action(
                "ensure_bridge",
                "Ensure the Program Change bridge is loaded before the target device.",
                required_top_level=["track_index"],
                required_params=["target_device_index"],
                optional_params=["load_if_missing", "helper_port", "helper_timeout"],
            ),
            _action(
                "send",
                "Send Bank/Sub-bank/Program Change to the target device.",
                required_top_level=["track_index"],
                required_params=["target_device_index", "program"],
                optional_params=[
                    "bank",
                    "sub_bank",
                    "channel",
                    "load_if_missing",
                    "helper_port",
                    "helper_timeout",
                ],
            ),
        ],
    ),
    _tool(
        "device_effects",
        "Control common effect parameters.",
        required_top_level=["action", "track_index", "device_index"],
        optional_top_level=["params"],
        actions=[
            _action("set_reverb_amount", "Set reverb amount.", required_params=["amount"]),
            _action("set_delay_time", "Set delay time.", required_params=["time_ms"]),
            _action("set_filter_cutoff", "Set filter cutoff.", required_params=["frequency"]),
        ],
    ),
    _tool(
        "eq_control",
        "Control EQ Eight parameters and presets.",
        required_top_level=["action", "track_index", "device_index"],
        optional_top_level=["params"],
        actions=[
            _action(
                "set_band",
                "Set EQ band.",
                required_params=["band_index"],
                optional_params=["frequency", "gain", "q", "resonance", "filter_type", "type"],
            ),
            _action(
                "set_global",
                "Set global EQ parameters.",
                optional_params=["scale", "mode", "oversampling"],
                param_enums={"mode": ["stereo", "l/r", "m/s"]},
            ),
            _action("apply_preset", "Apply EQ preset.", required_params=["preset_type"]),
            _action("apply_device_preset", "Apply device preset.", required_params=["preset_name"]),
            _action("get_available_presets", "Get EQ and device presets."),
            _action(
                "set_band_musical",
                "Set EQ band using musical units.",
                required_params=["band_index"],
                optional_params=["frequency", "gain", "q", "filter_type"],
            ),
        ],
    ),
    _tool(
        "clip_automation",
        "Control clip automation envelopes.",
        required_top_level=["action", "track_index", "clip_index"],
        optional_top_level=["params"],
        actions=[
            _action(
                "get_envelope",
                "Get clip envelope.",
                required_params=["device_name", "parameter_name"],
            ),
            _action(
                "set_envelope",
                "Set clip envelope.",
                required_params=["device_name", "parameter_name", "envelope_points"],
            ),
            _action(
                "clear_envelope",
                "Clear clip envelope.",
                required_params=["device_name", "parameter_name"],
            ),
        ],
    ),
    _tool(
        "arrangement_automation",
        "Control Arrangement automation.",
        required_top_level=["action", "track_index"],
        optional_top_level=["params"],
        actions=[
            _action("get", "Get automation.", required_params=["device_name", "parameter_name"]),
            _action(
                "set",
                "Set automation.",
                required_params=["device_name", "parameter_name", "envelope_points"],
            ),
            _action(
                "clear", "Clear automation.", required_params=["device_name", "parameter_name"]
            ),
            _action(
                "draw_curve",
                "Draw automation curve.",
                required_params=[
                    "device_name",
                    "parameter_name",
                    "start_time",
                    "end_time",
                    "start_value",
                    "end_value",
                ],
                optional_params=["curve_type", "num_points"],
                param_enums={"curve_type": ["linear", "exponential", "logarithmic", "s_curve"]},
            ),
            _action(
                "add_points",
                "Add automation points.",
                required_params=["device_name", "parameter_name", "points"],
            ),
        ],
    ),
    _tool(
        "automation_recording",
        "Control automation recording.",
        required_top_level=["action"],
        optional_top_level=["params"],
        actions=[
            _action("start", "Start automation recording.", optional_params=["track_index"]),
            _action("stop", "Stop automation recording."),
            _action("get_status", "Get automation recording status."),
        ],
    ),
    _tool(
        "audio_capture",
        "Capture rendered Ableton audio to WAV.",
        required_top_level=["action"],
        optional_top_level=["params"],
        actions=[
            _action("status", "Check capture helper status.", optional_params=["helper_port"]),
            _action(
                "capture_master",
                "Capture master output.",
                optional_params=[
                    "output_dir",
                    "output_path",
                    "duration_beats",
                    "max_duration_seconds",
                    "tail_seconds",
                    "post_roll_seconds",
                    "helper_port",
                    "helper_ready_timeout_seconds",
                    "file_timeout_seconds",
                    "record_scope",
                ],
                param_enums={"record_scope": ["master"]},
            ),
            _action(
                "capture_session_clip",
                "Capture a Session View clip.",
                required_params=["track_index", "clip_index"],
                optional_params=[
                    "record_scope",
                    "output_dir",
                    "output_path",
                    "duration_beats",
                    "max_duration_seconds",
                    "tail_seconds",
                    "post_roll_seconds",
                    "helper_port",
                    "helper_ready_timeout_seconds",
                    "file_timeout_seconds",
                ],
                param_enums={"record_scope": ["master", "track"]},
            ),
        ],
    ),
]


for _entry in TOOL_CONTRACTS:
    _entry["actions"].extend(EXTENSIONS.get(_entry["name"], []))
    if _entry["name"] == "arrangement_clip_management":
        for _selector in _entry["actions"]:
            if _selector["name"] == "delete_clip":
                _selector["optional_params"].extend(["target_id", "clip_id"])
TOOL_CONTRACTS.extend(ADDITIONS)


def tool_contract_catalog() -> ToolCatalog:
    """Give callers their own snapshot without exposing the live registry."""
    return {
        "schema_version": TOOL_CONTRACT_SCHEMA_VERSION,
        "tools": deepcopy(TOOL_CONTRACTS),
    }


BY_NAME = {tool["name"]: tool for tool in TOOL_CONTRACTS}
if len(BY_NAME) != len(TOOL_CONTRACTS):
    raise ValueError("Duplicate tool name in the catalog")

# Model-facing details that are shared across operations, in addition to per-action fields.
_GUIDANCE = {
    "track_management": "Volume is 0–1, pan is -1–1. Return tracks follow regular tracks.",
    "clip_management": "Lengths are in bars. Bank, sub-bank and program are 1–128 or null.",
    "eq_control": "Band indices are 0–7. Supply frequency in Hz and gain in dB.",
    "device_parameters": "set uses native values. set_musical converts musical units.",
    "midi_program_change": "Program and bank values are 1–128. Channels are 1–16.",
    "native_program_change": "Program and bank values are 1–128. Length is in bars.",
    "recording_control": "Start prepares playback and stop acknowledges a request. Status and length queries are unsupported.",
}


def description(name: str) -> str:
    tool = BY_NAME[name]
    lines = [tool["description"], "Indices are zero-based."]
    if name == "track_creation":
        types = ", ".join(tool["top_level_enums"]["track_type"])
        lines.append(f"Choose track_type from {types}.")
    if name in _GUIDANCE:
        lines.append(_GUIDANCE[name])
    if name in ("notes_management", "arrangement_clip_management"):
        lines.append(
            "Notes require pitch and velocity (0–127), start and positive length in bars. mute is optional."
        )
    lines.extend(action_help(action) for action in tool["actions"])
    return "\n".join(lines)
