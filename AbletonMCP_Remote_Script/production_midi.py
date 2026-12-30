"""ID-based MIDI notes. The wire uses quarter-note beats for time and duration."""

from importlib import import_module
from typing import Any

from .host import LIVE_API_ERRORS, Payload
from .production_core import (
    EditError,
    Steps,
    addressed_clip,
    boolean,
    bounded,
    index,
    matches,
    optional,
    token,
)


def check_clip_type(clip: Any) -> None:
    if not clip.is_midi_clip:
        raise ValueError("Not a MIDI clip")
    kind = getattr(clip, "midi_clip_type", 0)
    if not isinstance(kind, int) or kind != 0:
        raise EditError("unsupported", "Use a piano-roll MIDI clip for note edits")


FIELDS = {
    "time": "start_time",
    "duration": "duration",
    "pitch": "pitch",
    "velocity": "velocity",
    "mute": "mute",
    "probability": "probability",
    "velocity_deviation": "velocity_deviation",
    "release_velocity": "release_velocity",
}
LIMITS = {
    "time": (-1e8, 1e8),
    "duration": (1e-8, 1e8),
    "probability": (0, 1),
    "release_velocity": (0, 127),
    "velocity_deviation": (-127, 127),
}
EXPRESSION = ("pressure", "slide", "timbre", "pitch_bend_range")


def native_notes(clip: Any) -> Any:
    read = getattr(clip, "get_all_notes_extended", None)
    if callable(read):
        notes = read()
    elif callable(getattr(clip, "get_notes_extended", None)):
        start = min(float(optional(clip, "start_marker", 0)), 0.0)
        notes = clip.get_notes_extended(0, 128, start, float(clip.end_marker) - start)
    else:
        raise EditError("unsupported", "Live does not provide note IDs")
    if len(notes) > 10000:
        raise ValueError("Too many notes to edit at once")
    return notes


def describe_note(note: Any) -> Payload:
    data: Payload = {"note_id": int(note.note_id)}
    for field, attr in FIELDS.items():
        value = optional(note, attr)
        if value is not None:
            data[field] = value
    for key in EXPRESSION:
        value = optional(note, key)
        if isinstance(value, (float, int)):
            data[key] = value
    return data


def get_addressed_notes(s: Any, p: Payload) -> Payload:
    track, clip = addressed_clip(s, p)
    check_clip_type(clip)
    return {
        "target_id": token(s, track),
        "clip_id": token(s, clip),
        "location": p.get("location", "session"),
        "notes": [describe_note(n) for n in native_notes(clip)],
    }


def _fields(data: Payload, *, new: bool) -> Payload:
    if new and not {"time", "pitch", "duration", "velocity"} <= data.keys():
        raise ValueError("Missing required note fields")
    if not data or not data.keys() <= FIELDS.keys():
        raise ValueError("Expected editable MIDI fields")
    changes: Payload = {}
    for key, value in data.items():
        if key in ("pitch", "velocity"):
            changes[key] = index(value, key, 128)
        elif key == "mute":
            changes[key] = boolean(value, key)
        else:
            changes[FIELDS[key]] = bounded(value, key, *LIMITS[key])
    return changes


def _notes(p: Payload) -> list[Payload]:
    notes = p.get("notes")
    if (
        not isinstance(notes, list)
        or not 1 <= len(notes) <= 10000
        or not all(isinstance(n, dict) for n in notes)
    ):
        raise ValueError("Expected 1–10000 note objects")
    return notes


def _by_id(notes: Any) -> dict[int, Any]:
    result = {int(n.note_id): n for n in notes}
    if len(result) != len(notes):
        raise ValueError("Live supplied duplicate note IDs")
    return result


def _prepare(vector: Any, edits: list[Payload]) -> tuple[dict[int, Payload], dict[int, Payload]]:
    by_id = _by_id(vector)
    old: dict[int, Payload] = {}
    changes: dict[int, Payload] = {}
    for edit in edits:
        data = edit.copy()
        nid = index(data.pop("note_id", None), "note_id")
        if nid in changes or nid not in by_id:
            raise EditError("stale_target", "Unknown or repeated note_id")
        changes[nid] = _fields(data, new=False)
        old[nid] = {field: getattr(by_id[nid], field) for field in changes[nid]}
    return old, changes


def _stage(vector: Any, edits: dict[int, Payload]) -> None:
    by_id = _by_id(vector)
    if not edits.keys() <= by_id.keys():
        raise EditError("stale_target", "Note disappeared")
    for nid, changes in edits.items():
        for field, value in changes.items():
            setattr(by_id[nid], field, value)


def _check(clip: Any, edits: dict[int, Payload]) -> bool:
    by_id = _by_id(native_notes(clip))
    return all(
        nid in by_id and all(matches(getattr(by_id[nid], k), v) for k, v in fields.items())
        for nid, fields in edits.items()
    )


def _restore(clip: Any, old: dict[int, Payload]) -> bool:
    try:
        vector = native_notes(clip)
        _stage(vector, old)
        clip.apply_note_modifications(vector)
        return True
    except LIVE_API_ERRORS:
        return False


def modify_notes(s: Any, p: Payload) -> Steps:
    _, clip = addressed_clip(s, p, write=True)
    check_clip_type(clip)
    if not callable(getattr(clip, "apply_note_modifications", None)):
        raise EditError("unsupported", "This Live version does not support editing notes by ID")
    vector = native_notes(clip)
    old, changes = _prepare(vector, _notes(p))
    try:
        _stage(vector, changes)
        clip.apply_note_modifications(vector)
        yield None
        addressed_clip(s, p, write=True)
        if not _check(clip, changes):
            raise ValueError("Note readback mismatch")
    except GeneratorExit:
        _restore(clip, old)
        raise
    except LIVE_API_ERRORS as exc:
        restored = _restore(clip, old)
        yield None
        try:
            restored = restored and _check(clip, old)
        except LIVE_API_ERRORS:
            restored = False
        raise EditError("edit_failed", str(exc), rollback_complete=restored) from exc
    return {"modified_ids": list(changes), "clip_id": p["clip_id"]}


def add_extended_notes(s: Any, p: Payload) -> Steps:
    _, clip = addressed_clip(s, p, write=True)
    check_clip_type(clip)
    if not callable(getattr(clip, "add_new_notes", None)):
        raise EditError("unsupported", "Extended note creation unavailable")
    notes = [_fields(n, new=True) for n in _notes(p)]
    before = _by_id(native_notes(clip))
    if len(before) + len(notes) > 10000:
        raise ValueError("Resulting clip would exceed 10000 notes")
    try:
        spec = import_module("Live").Clip.MidiNoteSpecification
        batch = tuple(spec(**fields) for fields in notes)
    except (ImportError, AttributeError, TypeError) as exc:
        raise EditError("unsupported", "Host cannot construct requested extended notes") from exc
    clip.add_new_notes(batch)
    yield None
    current = _by_id(native_notes(clip))
    added = current.keys() - before.keys()
    if len(added) != len(notes) or not before.keys() <= current.keys():
        raise EditError(
            "add_failed",
            "Cannot verify new note IDs. Inspect clip before retrying.",
            rollback_complete=False,
        )
    return {"note_count": len(notes), "added_ids": sorted(added), "clip_id": p["clip_id"]}
