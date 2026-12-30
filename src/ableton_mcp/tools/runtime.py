"""Intersect the public action catalog, host permissions and optional local features."""

import json

from ableton_mcp import offline
from ableton_mcp.operations.context import Arguments, CommandClient
from ableton_mcp.tools.bindings import BINDINGS, NEW_ACTIONS, OFFLINE
from ableton_mcp.tools.requirements import LEGACY, required_commands
from ableton_mcp.transport.connection import AbletonConnection

ARRANGEMENT_PLACEMENTS = {"create_midi_clip", "duplicate_to_arrangement"}
MIXER_COMMANDS = {
    "disarm": "disarm_track",
    "mute": "mute_track",
    "unmute": "unmute_track",
    "solo": "solo_track",
    "unsolo": "unsolo_track",
    "set_pan": "set_track_pan",
}


def _local_enabled(tool: str, action: str, features: dict[str, bool]) -> bool:
    if tool == "audio_analysis":
        if action == "release_recording":
            return True
        key = "loopback" if action in {"list_inputs", "record_loopback"} else "analysis"
        return features.get(key, False)
    return tool in OFFLINE or tool == "runtime_info"


def _allowed(tool: str, action: str, report: Arguments, features: dict[str, bool]) -> bool:
    if tool in OFFLINE or tool == "runtime_info":
        return _local_enabled(tool, action, features)
    if BINDINGS[tool][action].operation is None:
        return False
    if (
        tool == "arrangement_clip_management"
        and action in ARRANGEMENT_PLACEMENTS
        and (report.get("legacy") or report.get("arrangement_no_overwrite") is not True)
    ):
        return False
    if report.get("legacy"):
        # A script without a handshake can run the old interfaces only. It
        # cannot enforce deletion policy or attest to the newer mixer fixes.
        return (
            action in LEGACY.get(tool, {})
            and not action.startswith("delete_")
            and not (tool == "track_management" and action in MIXER_COMMANDS)
        )
    caps = report.get("capabilities", [])
    permissions = report.get("permissions", {})
    if action.startswith("delete_") and permissions.get("delete") is not True:
        return False
    if tool == "drum_rack_management" and action == "inspect":
        return tool in caps and permissions.get(tool + ".inspect", permissions.get(tool)) is True
    return all(
        cmd in caps and permissions.get(cmd) is True for cmd in required_commands(tool, action)
    )


def status(client: CommandClient | None) -> str:
    report = client.send_command("get_script_info", {}) if client else {}
    features = offline.capabilities()
    available: dict[str, list[str]] = {}
    blocked: dict[str, list[str]] = {}
    for tool, choices in BINDINGS.items():
        available[tool], blocked[tool] = list[str](), list[str]()
        for selector in choices:
            permitted = _allowed(tool, selector, report, features)
            if permitted and (
                not report.get("legacy") or tool in OFFLINE or tool == "runtime_info"
            ):
                available[tool].append(selector)
            elif not permitted:
                blocked[tool].append(selector)
    return json.dumps(
        {**report, "offline": features, "available_actions": available, "blocked_actions": blocked}
    )


def preflight(client: CommandClient, tool: str, selector: str, params: Arguments) -> None:
    """Check a complete write sequence before sending any of its component edits."""
    if not isinstance(client, AbletonConnection):
        # Third-party v1 adapters only implement send_command and own their own transport.
        return
    if selector in LEGACY.get(tool, {}) and selector not in {
        *ARRANGEMENT_PLACEMENTS,
        "delete_clip",
        "replace_notes",
        "capture_session_clip",
        "capture_master",
    }:
        return
    report = client.send_command("get_script_info", {})
    if selector in ARRANGEMENT_PLACEMENTS and report.get("arrangement_no_overwrite") is not True:
        raise ValueError(
            "Arrangement placement requires an updated Remote Script with overwrite protection"
        )
    # Empty replacement is a clear and does not need the add command.
    required = (
        "clear_notes" if selector == "replace_notes" and params.get("notes") == [] else selector
    )
    if not _allowed(tool, required, report, {}):
        raise ValueError(
            f"Remote Script does not support or permit {tool}.{selector}. Check runtime_info and the local safety policy."
        )
    if selector == "create_track" and "clip_length" in params:
        if "get_session_info" not in report.get("capabilities", []) or not report.get(
            "permissions", {}
        ).get("get_session_info"):
            raise ValueError("Creating a clip requires access to the session meter")


def check_params(tool: str, action: str, params: Arguments) -> None:
    spec = next((a for a in NEW_ACTIONS.get(tool, []) if a["name"] == action), None)
    if not spec:
        return
    for name in spec["required_params"]:
        if params.get(name) is None:
            raise ValueError(f"{name} is required for {action}")
    for group in spec["required_any_params"]:
        if not any(params.get(field) is not None for field in group):
            raise ValueError(f"Provide at least one of {', '.join(group)}")
    for field, choices in spec["param_enums"].items():
        if field in params and params[field] not in choices:
            raise ValueError(f"Invalid {field} for {action}")
    extra = params.keys() - set(spec["optional_params"]) - set(spec["required_params"])
    if extra:
        raise ValueError(f"Unknown parameters for {action}: {sorted(extra)}")
