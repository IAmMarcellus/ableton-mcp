"""Adapt guarded selectors to host commands without importing the public catalog."""

import json

from ableton_mcp.domain.musical_time import bars_to_beats, beats_per_bar
from ableton_mcp.domain.notes import Note
from ableton_mcp.operations.context import Arguments, CommandClient, session_meter

NOTE_COMMANDS = {"get_addressed_notes", "add_extended_notes", "modify_notes"}


def _note_payload(note: Arguments, meter: float, adding: bool, position: int) -> Arguments:
    if not isinstance(note, dict):
        raise ValueError("Expected note object")
    if adding:
        Note.parse(note, position)
    elif "note_id" not in note:
        raise ValueError("note_id required for every edit")
    payload = dict(note)
    if {"time", "duration", "start_time"} & payload.keys():
        raise ValueError("Supply start and length in bars")
    if "start" in note:
        payload["time"] = bars_to_beats(payload.pop("start"), meter)
    if "length" in note:
        payload["duration"] = bars_to_beats(payload.pop("length"), meter, duration=True)
    return payload


def _note_result(note: Arguments, meter: float) -> Arguments:
    public = dict(note)
    if "time" in public:
        public["start"] = public.pop("time") / meter
    if "duration" in public:
        public["length"] = public.pop("duration") / meter
    return public


def _notes(client: CommandClient, command: str, args: Arguments, params: Arguments) -> Arguments:
    meter = session_meter(client)
    params["track_index"] = args["track_index"]
    params["location"] = "arrangement"
    if "clip_index" in args:
        params.update(location="session", clip_index=args["clip_index"])
    if command != "get_addressed_notes":
        notes = params.get("notes")
        if not isinstance(notes, list) or not 1 <= len(notes) <= 10000:
            raise ValueError("Expected 1 to 10000 notes")
        params["notes"] = [
            _note_payload(note, meter, command == "add_extended_notes", i)
            for i, note in enumerate(notes)
        ]
    result = client.send_command(command, params)
    if isinstance(result.get("notes"), list):
        result["notes"] = [_note_result(note, meter) for note in result["notes"]]
    return result


def wire_name(tool: str, action: str) -> str:
    if tool == "structure_management" and action != "create_audio_clip":
        return "edit_structure"
    if tool == "runtime_info":
        return "get_script_info"
    return action


def _times(clip: Arguments, meter: float) -> None:
    for field in ("start_time", "end_time", "length", "loop_start", "loop_end"):
        if isinstance(clip.get(field), (float, int)):
            clip[field + "_bars"] = clip[field] / meter
    if isinstance(clip.get("notes"), list):
        clip["notes"] = [_note_result(note, meter) for note in clip["notes"]]


def _transport_times(transport: Arguments) -> None:
    meter = beats_per_bar(transport)
    for key in ("current_song_time", "song_length", "loop_start", "loop_length"):
        if isinstance(transport.get(key), (int, float)):
            transport[key + "_bars"] = transport[key] / meter


def _snapshot(result: Arguments) -> None:
    _transport_times(result.get("session", {}))
    meter = beats_per_bar(result.get("session", {}))
    for track in result.get("tracks", []):
        for slot in track.get("clip_slots", []):
            if slot.get("clip"):
                _times(slot["clip"], meter)
        for clip in track.get("arrangement_clips") or []:
            _times(clip, meter)
    for cue in result.get("cue_points", []):
        if "time" in cue:
            cue["time_bars"] = cue["time"] / meter


def _send(client: CommandClient, command: str, params: Arguments) -> Arguments:
    timeout = {"create_audio_clip": 70.0, "get_session_snapshot": 60.0, "load_drum_kit": 60.0}.get(
        command, 30.0
    )
    result = client.send_command(command, params, max_total_seconds=timeout)
    if command == "get_session_snapshot":
        _snapshot(result)
    if command == "get_locators":
        meter = session_meter(client)
        for cue in result.get("locators", []):
            cue["time_bars"] = cue["time"] / meter
    if command == "check_arrangement_sync":
        for issue in result.get("problems", []):
            issue["start_bars"] = issue["start"] / result["bar_beats"]
    return result


def run(tool: str, action: str, client: CommandClient, args: Arguments) -> str:
    params = args["params"].copy()
    command = wire_name(tool, action)
    if command in NOTE_COMMANDS:
        result = _notes(client, command, args, params)
    else:
        if command == "edit_structure":
            params["action"] = action
            if "clip_length" in params:
                params["clip_length"] = bars_to_beats(
                    params["clip_length"], session_meter(client), duration=True
                )
        # Fetch the meter before mutation so a subsequent failed read cannot make a
        # completed edit appear to have failed.
        meter = (
            session_meter(client)
            if command in {"create_locator", "jump_to_cue", "create_audio_clip"}
            else None
        )
        if command == "create_locator" and meter is not None:
            params["time"] = bars_to_beats(params["time"], meter)
        result = _send(client, command, params)
        if meter is not None:
            for field in ("time", "length"):
                if isinstance(result.get(field), (float, int)):
                    result[field + "_bars"] = result[field] / meter
        if command == "get_transport":
            _transport_times(result)
    return json.dumps(result, allow_nan=False)
