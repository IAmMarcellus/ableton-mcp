"""Guarded Session structure, direct audio import and locator edits."""

from pathlib import Path
from typing import Any

from .host import LIVE_API_ERRORS, Payload
from .production_core import (
    EditError,
    Steps,
    bounded,
    guard,
    index,
    label,
    optional,
    same,
    token,
    track_at,
    verified,
)


def record(s: Any, obj: Any, **fields: Any) -> Payload:
    return {"target_id": token(s, obj), "name": str(optional(obj, "name", "")), **fields}


def track_record(s: Any, obj: Any, kind: str, pos: int) -> Payload:
    return record(s, obj, track_type=kind, track_index=pos)


def get_target_identity(s: Any, p: Payload) -> Payload:
    if "scene_index" in p:
        scenes = s._song.scenes
        i = index(p["scene_index"], "scene_index", len(scenes))
        return record(s, scenes[i], scene_index=i, scene_id=token(s, scenes[i]))
    track, kind, pos = track_at(s, p)
    result = track_record(s, track, kind, pos)
    if "clip_index" not in p:
        return result
    if kind != "track":
        raise ValueError("Only regular tracks have clips")
    location = p.get("location", "session")
    if location == "session":
        slot = track.clip_slots[index(p["clip_index"], "clip_index", len(track.clip_slots))]
        result["slot_id"] = token(s, slot)
        clip = slot.clip if slot.has_clip else None
    elif location == "arrangement":
        clips = track.arrangement_clips
        clip = clips[index(p["clip_index"], "clip_index", len(clips))]
    else:
        raise ValueError("Unknown clip location")
    result.update(
        clip_id=token(s, clip) if clip is not None else None,
        clip=record(s, clip, clip_index=p["clip_index"]) if clip is not None else None,
    )
    return result


def page(p: Payload) -> tuple[int, int]:
    limit = index(p.get("limit", 128), "limit", 129)
    if not limit:
        raise ValueError("limit must be positive")
    return index(p.get("offset", 0), "offset", 2**31), limit


def get_structure(s: Any, p: Payload) -> Payload:
    offset, limit = page(p)
    tracks, scenes = s._song.tracks, s._song.scenes
    return {
        "tracks": [
            track_record(s, t, "track", i)
            for i, t in enumerate(tracks[offset : offset + limit], offset)
        ],
        "scenes": [
            record(s, t, scene_index=i, scene_id=token(s, t))
            for i, t in enumerate(scenes[offset : offset + limit], offset)
        ],
        "track_count": len(tracks),
        "scene_count": len(scenes),
        "offset": offset,
        "limit": limit,
        "truncated": max(len(tracks), len(scenes)) > offset + limit,
    }


def _insert(song: Any, kind: str, pos: int) -> None:
    if kind == "scene":
        song.create_scene(pos)
    elif kind == "audio":
        song.create_audio_track(pos)
    else:
        song.create_midi_track(pos)


def _inserted(before: tuple[Any, ...], items: Any, pos: int) -> Any:
    """A count change alone cannot identify which item Live actually inserted."""
    after = tuple(items)
    if (
        len(after) != len(before) + 1
        or any(same(after[pos], old) for old in before)
        or any(not same(after[i if i < pos else i + 1], old) for i, old in enumerate(before))
    ):
        raise EditError("structure_changed", "Cannot identify insertion", rollback_complete=False)
    return after[pos]


def _create(s: Any, p: Payload, *, scene: bool) -> Steps:
    song = s._song
    before = tuple(song.scenes if scene else song.tracks)
    pos = index(p.get("index", len(before)), "index", len(before) + 1)
    name = label(p["name"]) if "name" in p else None
    kind = "scene" if scene else p.get("kind", "midi")
    if not scene and kind not in ("audio", "midi"):
        raise ValueError("Use audio or midi")
    length = None
    if "clip_length" in p:
        if kind != "midi" or not song.scenes:
            raise ValueError("An initial clip needs a MIDI track and a scene")
        length = bounded(p["clip_length"], "clip_length", 0.000001, 65536)
    _insert(song, kind, -1 if pos == len(before) else pos)
    new = _inserted(before, song.scenes if scene else song.tracks, pos)
    try:
        if name is not None:
            new.name = name
        if length is not None:
            new.clip_slots[0].create_clip(length)
        yield None
        _verify_create(song, new, pos, scene=scene, name=name, has_clip=length is not None)
    except (GeneratorExit, *LIVE_API_ERRORS) as exc:
        restored = _remove_created(song, new, pos, scene=scene, before=before)
        if isinstance(exc, GeneratorExit):
            raise
        raise EditError("create_failed", str(exc), rollback_complete=restored) from exc
    if scene:
        return record(s, new, scene_index=pos, scene_id=token(s, new))
    return track_record(s, new, "track", pos)


def _verify_create(
    song: Any, obj: Any, pos: int, *, scene: bool, name: str | None, has_clip: bool
) -> None:
    collection = song.scenes if scene else song.tracks
    if not same(collection[pos], obj):
        raise ValueError("Created target moved")
    if name is not None and obj.name != name:
        raise ValueError("Name verification failed")
    if has_clip and not obj.clip_slots[0].has_clip:
        raise ValueError("Initial clip verification failed")


def _remove_created(song: Any, obj: Any, pos: int, *, scene: bool, before: tuple[Any, ...]) -> bool:
    try:
        collection = song.scenes if scene else song.tracks
        if not same(_inserted(before, collection, pos), obj):
            return False
        if scene:
            song.delete_scene(pos)
        else:
            song.delete_track(pos)
        after = song.scenes if scene else song.tracks
        return len(after) == len(before) and all(
            same(a, b) for a, b in zip(after, before, strict=True)
        )
    except LIVE_API_ERRORS:
        return False


def _edit_item(s: Any, p: Payload, *, scene: bool) -> Steps:
    song = s._song
    key = "scene_index" if scene else "track_index"
    collection = song.scenes if scene else song.tracks
    pos = index(p.get(key), key, len(collection))
    obj = collection[pos]
    guard(s, obj, p, "scene_id" if scene else "target_id")
    action = p["action"]
    if action.startswith("rename_"):
        return (
            yield from verified(
                [(obj, "name", label(p.get("name")))], lambda: record(s, obj, **{key: pos})
            )
        )
    if action.startswith("duplicate_"):
        before = tuple(collection)
        getattr(song, action)(pos)
        new = _inserted(before, song.scenes if scene else song.tracks, pos + 1)
        try:
            yield None
            after = song.scenes if scene else song.tracks
            if not same(_inserted(before, after, pos + 1), new):
                raise EditError("structure_changed", "Duplicate changed", rollback_complete=False)
        except GeneratorExit:
            _remove_created(song, new, pos + 1, scene=scene, before=before)
            raise
        return record(s, new, **{key: pos + 1})
    old_count = len(collection)
    getattr(song, action)(pos)
    yield None
    after = song.scenes if scene else song.tracks
    if len(after) != old_count - 1:
        raise EditError(
            "structure_changed", "Unable to verify new item count", rollback_complete=False
        )
    if pos < len(after) and same(obj, after[pos]):
        raise EditError("structure_changed", "Target still present", rollback_complete=False)
    return {"deleted": True, key: pos}


def _clip_result(s: Any, track: Any, slot: Any, clip: Any, p: Payload, pos: int) -> Payload:
    """Report the owning track and the freshly verified destination address."""
    current, _, i = track_at(s, p, write=True)
    if (
        not same(track, current)
        or not same(slot, current.clip_slots[pos])
        or not slot.has_clip
        or not same(slot.clip, clip)
    ):
        raise EditError("stale_target", "Clip address changed during edit", rollback_complete=False)
    return record(
        s,
        track,
        name=str(optional(clip, "name", "")),
        track_index=i,
        clip_index=pos,
        slot_id=token(s, slot),
        clip_id=token(s, clip),
    )


def _edit_clip(s: Any, p: Payload) -> Steps:
    track, kind, _ = track_at(s, p, write=True)
    if kind != "track" or p.get("location", "session") != "session":
        raise ValueError("Select a Session clip on a regular track")
    slots = track.clip_slots
    pos = index(p.get("clip_index"), "clip_index", len(slots))
    source = slots[pos]
    if not source.has_clip:
        raise ValueError("Session clip not present")
    clip = source.clip
    guard(s, clip, p, "clip_id")
    if p["action"] == "rename_clip":
        return (
            yield from verified(
                [(clip, "name", label(p.get("name")))],
                lambda: _clip_result(s, track, source, clip, p, pos),
            )
        )
    if p["action"] == "delete_clip":
        source.delete_clip()
        yield None
        if source.has_clip:
            raise EditError("delete_failed", "Clip slot still occupied", rollback_complete=False)
        return {"deleted": True, "clip_index": pos}
    dest_pos = index(p.get("destination_index"), "destination_index", len(slots))
    dest = slots[dest_pos]
    guard(s, dest, p, "destination_slot_id")
    if dest.has_clip:
        raise ValueError("Destination must be empty")
    source.duplicate_clip_to(dest)
    yield None
    if not dest.has_clip or same(clip, dest.clip):
        raise EditError("duplicate_failed", "Could not verify duplicate", rollback_complete=False)
    return _clip_result(s, track, dest, dest.clip, p, dest_pos)


def edit_structure(s: Any, p: Payload) -> Steps:
    action = p.get("action")
    if action in ("create_track", "create_scene"):
        return _create(s, p, scene=action == "create_scene")
    if action in ("delete_clip", "rename_clip", "duplicate_clip"):
        return _edit_clip(s, p)
    if action in (
        "delete_track",
        "duplicate_track",
        "rename_track",
        "delete_scene",
        "duplicate_scene",
        "rename_scene",
    ):
        return _edit_item(s, p, scene=action.endswith("_scene"))
    raise ValueError("Unsupported structural action")


def create_audio_clip(s: Any, p: Payload) -> Steps:
    path = p.get("path")
    if not isinstance(path, str) or not Path(path).is_absolute() or not Path(path).is_file():
        raise ValueError("Provide an existing absolute audio file path")
    track, kind, _ = track_at(s, p, write=True)
    if kind != "track" or not track.has_audio_input or track.has_midi_input:
        raise ValueError("Select a regular audio track")
    i = index(p.get("clip_index"), "clip_index", len(track.clip_slots))
    slot = track.clip_slots[i]
    guard(s, slot, p, "slot_id")
    if slot.has_clip:
        raise ValueError("Destination slot already occupied")
    if not callable(getattr(slot, "create_audio_clip", None)):
        raise EditError("unsupported", "This Live version cannot import audio clips")
    slot.create_audio_clip(path)
    yield None
    if not slot.has_clip or not slot.clip.is_audio_clip:
        raise EditError("import_failed", "Could not verify imported audio", rollback_complete=False)
    result = _clip_result(s, track, slot, slot.clip, p, i)
    result.update(length=slot.clip.length, is_audio_clip=True)
    return result


def get_locators(s: Any, p: Payload) -> Payload:
    cues = s._song.cue_points
    return {
        "locators": [
            record(s, c, cue_index=i, cue_id=token(s, c), time=c.time)
            for i, c in enumerate(cues[:1024])
        ],
        "truncated": len(cues) > 1024,
    }


def jump_to_cue(s: Any, p: Payload) -> Steps:
    song = s._song
    if song.is_playing:
        raise ValueError("Stop playback first")
    cue = song.cue_points[index(p.get("cue_index"), "cue_index", len(song.cue_points))]
    guard(s, cue, p, "cue_id")
    return (
        yield from verified(
            [(song, "current_song_time", float(cue.time))], lambda: {"time": song.current_song_time}
        )
    )


def _cue_at(song: Any, time: float) -> Any:
    if len(song.cue_points) > 1024:
        raise ValueError("Too many locators to verify safely")
    found = [cue for cue in song.cue_points if abs(cue.time - time) < 0.001]
    if len(found) > 1:
        raise ValueError("Ambiguous locator position")
    return found[0] if found else None


def _undo_new_locator(song: Any, cue: Any, time: float) -> bool:
    # set_or_delete_cue toggles whatever is under the playhead. Never use it
    # again after a user seek, replacement, ambiguous readback or transport start.
    try:
        if cue is None or song.is_playing or abs(song.current_song_time - time) > 0.001:
            return False
        if not same(cue, _cue_at(song, time)):
            return False
        song.set_or_delete_cue()
        return _cue_at(song, time) is None
    except LIVE_API_ERRORS:
        return False


def _new_locator(s: Any, time: float, name: str) -> Steps:
    song = s._song
    cue = None
    try:
        song.set_or_delete_cue()
        # Establish ownership before the first cancellation point.
        cue = _cue_at(song, time)
        yield None
        if cue is None or not same(cue, _cue_at(song, time)):
            raise ValueError("Unable to verify new locator")
        cue.name = name
        yield None
        if not same(cue, _cue_at(song, time)) or cue.name != name:
            raise ValueError("Cannot verify new locator name")
        return record(s, cue, time=time, created=True)
    except GeneratorExit:
        _undo_new_locator(song, cue, time)
        raise
    except LIVE_API_ERRORS as exc:
        restored = _undo_new_locator(song, cue, time)
        raise EditError("create_failed", str(exc), rollback_complete=restored) from exc


def create_locator(s: Any, p: Payload) -> Steps:
    song = s._song
    time = bounded(p.get("time"), "time", 0, 1e9)
    name = label(p.get("name"))
    if song.is_playing:
        raise ValueError("Stop playback first")
    existing = _cue_at(song, time)
    if existing is not None:
        guard(s, existing, p, "cue_id", required=False)
        return (
            yield from verified(
                [(existing, "name", name)], lambda: record(s, existing, time=time, created=False)
            )
        )
    if "cue_id" in p:
        raise EditError("stale_target", "Locator no longer present")
    original = song.current_song_time
    try:
        song.current_song_time = time
        yield None
        if (
            song.is_playing
            or abs(song.current_song_time - time) > 0.001
            or _cue_at(song, time) is not None
        ):
            raise EditError("state_changed", "Cannot safely create locator")
        return (yield from _new_locator(s, time, name))
    finally:
        if not song.is_playing and abs(song.current_song_time - time) <= 0.001:
            song.current_song_time = original
