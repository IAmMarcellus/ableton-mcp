"""Apply local policy inside Live, including requests made without MCP."""

import json
import os
from pathlib import Path
from typing import AbstractSet, Dict, List, Optional, Tuple

from .host import Payload

CATEGORIES = frozenset({"playback", "mixing", "routing", "structure", "editing", "delete", "undo"})
_RULES = {
    "playback": """start_playback stop_playback continue_playing fire_clip stop_clip stop_all_clips
        jump_by jump_to_cue jump_to_cue_point set_song_time set_loop_enabled set_loop_range
        start_recording stop_recording start_automation_recording stop_automation_recording
        start_audio_capture finish_audio_capture send_clip_program_change send_native_program_change
        send_midi_program_change""",
    "mixing": """arm_track disarm_track mute_track unmute_track solo_track unsolo_track
        set_track_pan set_track_volume set_send_level set_track_mixer set_rack_chain""",
    "routing": """set_track_input_routing set_track_monitoring set_sidechain_routing set_track_routing""",
    "structure": """create_arrangement_midi_clip create_audio_track create_midi_track create_return_track
        create_clip duplicate_clip_to_arrangement group_tracks ungroup_tracks load_audio_sample
        load_simpler_with_sample load_browser_item load_drum_kit edit_structure create_locator
        create_audio_clip prepare_audio_capture ensure_midi_program_change_bridge drum_rack_management""",
    "delete": "delete_arrangement_clip",
}
CATEGORY = {name: group for group, names in _RULES.items() for name in names.split()}
# Use an explicit read list so new commands default to edits. get_clip_program_change
# also changes the selected track, slot and Detail View in Live.
READS = frozenset(
    """
    get_script_info get_session_info get_track_info get_notes get_device_parameters get_plugin_presets
    get_arrangement_clips get_arrangement_clip_notes get_browser_tree get_browser_item
    get_browser_items_at_path get_track_input_routing get_track_routing_info get_track_monitoring
    get_group_info get_sidechain_routing get_clip_envelope get_arrangement_automation
    get_automation_recording_status get_cue_points audio_capture_status native_program_change_status
    midi_program_change_status get_transport get_tracks_overview check_arrangement_sync
    search_browser get_addressed_notes get_device_chain get_rack get_simpler get_structure
    get_track_routing get_mixer_state get_target_identity get_session_snapshot get_locators
    get_browser_folders drain_passive_events get_browser_categories get_browser_items
""".split()
)


def category(name: str, params: Payload) -> Optional[str]:
    if name in READS:
        return None
    if name == "edit_structure" and str(params.get("action", "")).startswith("delete_"):
        return "delete"
    if name == "drum_rack_management" and params.get("action") == "inspect":
        return None
    return CATEGORY.get(name, "editing")


def nested_commands(name: str, params: Payload) -> Tuple[str, ...]:
    """Commands whose effects a compound operation can perform without redispatch."""
    if name in ("send_clip_program_change", "send_native_program_change"):
        # Creating a clip or scene is conditional on the chosen slot. Authorize
        # those operations separately, before the first structural mutation.
        return ("set_clip_program_change", "get_clip_program_change", "set_clip_name", "fire_clip")
    if name == "set_clip_program_change":
        return (
            ("get_clip_program_change", "set_clip_name")
            if params.get("name")
            else ("get_clip_program_change",)
        )
    if name in ("ensure_midi_program_change_bridge", "send_midi_program_change"):
        nested = (
            ("ensure_midi_program_change_bridge",) if name == "send_midi_program_change" else ()
        )
        if params.get("load_if_missing", True) or params.get(
            "force_reload", params.get("reload_helper", False)
        ):
            return (*nested, "load_browser_item")
        return nested
    if name == "prepare_audio_capture":
        return ("load_browser_item",)
    return ()


class SafetyRefusal(PermissionError):
    code = "safety_refused"


def _object(pairs: List[Tuple[str, object]]) -> Payload:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate safety setting")
    return obj


def _categories(raw: object) -> Dict[str, bool]:
    if not isinstance(raw, dict) or any(
        k not in CATEGORIES or type(v) is not bool for k, v in raw.items()
    ):
        raise ValueError("Expected category booleans")
    return dict(raw)


def _names(raw: object, names: AbstractSet[str]) -> AbstractSet[str]:
    if not isinstance(raw, list) or any(not isinstance(k, str) or k not in names for k in raw):
        raise ValueError("Expected a list of known commands")
    return frozenset(raw)


class Policy:
    def __init__(self, raw: Payload, names: AbstractSet[str]) -> None:
        if not isinstance(raw, dict) or set(raw) - {
            "read_only",
            "allow",
            "saved_set_allow",
            "allow_commands",
            "deny_commands",
        }:
            raise ValueError("Unknown safety setting")
        self.read_only = raw.get("read_only", False)
        if type(self.read_only) is not bool:
            raise ValueError("Expected boolean read_only")
        self.enabled = {"delete": False, **_categories(raw.get("allow", {}))}
        self.saved = {"delete": False, **_categories(raw.get("saved_set_allow", {}))}
        self.deny = _names(raw.get("deny_commands", []), names)
        self.allow = (
            _names(raw.get("allow_commands", []), names) if "allow_commands" in raw else None
        )
        self.invalid = False

    def permits(
        self, name: str, group: Optional[str], saved: bool, *, category_only: bool = False
    ) -> bool:
        if name == "get_script_info":
            return True
        if not category_only and (
            name in self.deny or (self.allow is not None and name not in self.allow)
        ):
            return False
        if group is None:
            return True
        return (
            not self.read_only
            and self.enabled.get(group, True)
            and (not saved or self.saved.get(group, True))
        )

    def require(self, name: str, group: Optional[str], saved: bool) -> None:
        if self.invalid and group is not None:
            raise SafetyRefusal("Invalid safety configuration. Edits are disabled.")
        if not self.permits(name, group, saved):
            raise SafetyRefusal("Safety policy refuses " + name)

    def available(self, name: str, saved: bool) -> bool:
        return all(
            self.permits(command, category(command, {}), saved)
            for command in (name, *nested_commands(name, {}))
        )


def load_policy(names: AbstractSet[str]) -> Policy:
    """Read on each request. Bad config never enables a write or blocks diagnostics."""
    explicit = os.environ.get("ABLETON_MCP_SAFETY_CONFIG")
    try:
        path = (
            Path(explicit).expanduser()
            if explicit is not None
            else Path.home() / ".config/ableton-mcp/safety.json"
        )
        try:
            with path.open("rb") as stream:
                content = stream.read(65537)
        except FileNotFoundError:
            if explicit is None:
                return Policy({}, names)
            raise
        if len(content) > 65536:
            raise ValueError("Safety configuration exceeds 64 KiB")
        return Policy(json.loads(content.decode("utf8"), object_pairs_hook=_object), names)
    except (ValueError, OSError, RuntimeError, OverflowError):
        policy = Policy({"read_only": True}, names)
        policy.invalid = True
        return policy
