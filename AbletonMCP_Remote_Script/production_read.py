"""Bounded read-only overviews, project snapshots and Arrangement checks."""

import time
from typing import Any

from .host import LIVE_API_ERRORS, Payload
from .production_core import Steps, boolean, bounded, optional, token
from .production_device import DeviceTree
from .production_midi import describe_note, native_notes
from .production_mixer import arm_state, get_transport, mixer_summary
from .production_structure import get_locators, get_structure, page, track_record

CLIP_FIELDS = (
    "is_audio_clip",
    "is_midi_clip",
    "length",
    "muted",
    "color",
    "is_playing",
    "is_recording",
    "loop_start",
    "loop_end",
    "looping",
    "gain",
    "pitch_coarse",
    "pitch_fine",
    "warping",
    "warp_mode",
    "launch_mode",
    "midi_clip_type",
)


def _kind(obj: Any) -> str:
    if optional(obj, "is_foldable", False):
        return "group"
    if optional(obj, "has_midi_input", False):
        return "midi"
    return "audio" if optional(obj, "has_audio_input", False) else "other"


def get_tracks_overview(s: Any, p: Payload) -> Steps:
    offset, limit = page(p)
    tracks = s._song.tracks
    result: list[Payload] = []
    deadline = time.monotonic() + 4
    for i, obj in enumerate(tracks[offset : offset + limit], offset):
        if time.monotonic() >= deadline:
            break
        slots = optional(obj, "clip_slots", ())
        result.append(
            {
                **track_record(s, obj, "track", i),
                "type": _kind(obj),
                "arm": arm_state(obj),
                "mute": optional(obj, "mute"),
                "solo": optional(obj, "solo"),
                "clips": sum(bool(slot.has_clip) for slot in slots[:128]),
                "clips_truncated": len(slots) > 128,
                "devices": len(optional(obj, "devices", ())),
            }
        )
        if len(result) % 8 == 0:
            yield None
    return {
        "tracks": result,
        "tempo": optional(s._song, "tempo"),
        "track_count": len(tracks),
        "truncated": len(tracks) > offset + len(result),
        "offset": offset,
        "limit": limit,
    }


def _snapshot_notes(clip: Any, remaining: int) -> tuple[list[Payload], bool]:
    try:
        notes = native_notes(clip)
        return [describe_note(n) for n in notes[:remaining]], len(notes) > remaining
    except LIVE_API_ERRORS:
        # Older Live versions offer tuple reads only. Never fabricate stable IDs.
        read = getattr(clip, "get_notes", None)
        if not callable(read):
            return [], True
        raw = read(0, 0, clip.end_marker, 128)
        return [
            {"pitch": n[0], "time": n[1], "duration": n[2], "velocity": n[3], "mute": n[4]}
            for n in raw[:remaining]
        ], len(raw) > remaining


class Snapshot:
    """Bound the whole page, including deeply nested devices and notes."""

    def __init__(self, s: Any, p: Payload) -> None:
        self.s = s
        self.notes = boolean(p.get("include_notes", False), "include_notes")
        self.params = boolean(p.get("include_params", False), "include_params")
        self.tree = DeviceTree(s, params=self.params, budget=768)
        self.remaining_notes = 10000
        self.remaining_slots = 768
        self.truncated = False
        self.deadline = time.monotonic() + 8.0

    def _clip(self, clip: Any, i: int, *, arrangement: bool) -> Payload:
        info: Payload = {field: optional(clip, field) for field in CLIP_FIELDS}
        info.update(name=str(optional(clip, "name", "")), clip_id=token(self.s, clip), clip_index=i)
        if arrangement:
            info.update(start_time=clip.start_time, end_time=optional(clip, "end_time"))
        if info["is_midi_clip"]:
            info["notes_may_not_match_ui"] = bool(info["midi_clip_type"])
            if self.notes:
                notes, truncated = _snapshot_notes(clip, self.remaining_notes)
                info.update(notes=notes, notes_truncated=truncated)
                self.remaining_notes -= len(notes)
                self.truncated |= truncated
        if info["is_audio_clip"]:
            markers = optional(clip, "warp_markers", ())
            info["warp_markers"] = [
                {"beat_time": optional(m, "beat_time"), "sample_time": optional(m, "sample_time")}
                for m in markers[:64]
            ]
            self.truncated |= len(markers) > 64
        return info

    def _clips(self, items: Any, *, arrangement: bool) -> list[Payload]:
        count = min(self.remaining_slots, 128)
        results: list[Payload] = []
        for i, item in enumerate(items[:count]):
            if time.monotonic() >= self.deadline:
                break
            self.remaining_slots -= 1
            try:
                if arrangement:
                    results.append(self._clip(item, i, arrangement=True))
                else:
                    occupied = boolean(item.has_clip, "has_clip")
                    data = self._clip(item.clip, i, arrangement=False) if occupied else None
                    results.append({"clip_index": i, "slot_id": token(self.s, item), "clip": data})
            except LIVE_API_ERRORS:
                results.append({"clip_index": i, "unavailable": True})
        return results

    def _view(self, obj: Any, result: Payload, *, arrangement: bool) -> None:
        key = "arrangement_clips" if arrangement else "clip_slots"
        items = optional(obj, key)
        total = len(items) if items is not None else None
        entries = self._clips(items, arrangement=arrangement) if items is not None else []
        partial = total != len(entries) or any(entry.get("unavailable") for entry in entries)
        # Retain the v1 collection shapes even when the host cannot enumerate a view.
        result[key] = None if arrangement and items is None else entries
        result["arrangement_clip_count" if arrangement else "clip_slot_count"] = total
        result[key + "_truncated"] = partial
        self.truncated |= partial

    def track(self, obj: Any, kind: str, i: int) -> Payload:
        result = track_record(self.s, obj, kind, i)
        result.update(mixer_summary(obj))
        result["devices"] = self.tree.devices(obj, [])
        if kind == "track":
            result["type"] = _kind(obj)
            self._view(obj, result, arrangement=False)
            self._view(obj, result, arrangement=True)
        return result


def get_session_snapshot(s: Any, p: Payload) -> Steps:
    snap = Snapshot(s, p)
    song = s._song
    info = get_structure(s, p)
    offset, limit = page(p)
    cues = get_locators(s, {})
    info.update(
        session=get_transport(s, {}),
        include_notes=snap.notes,
        include_params=snap.params,
        cue_points=cues["locators"],
    )
    master = optional(song, "master_track")
    info["master_track"] = snap.track(master, "master", 0) if master is not None else None
    for field, kind in (("tracks", "track"), ("return_tracks", "return")):
        items = optional(song, field, ())
        if kind == "return":
            info["return_track_count"] = len(items)
        info[field] = []
        for i, track in enumerate(items[offset : offset + limit], offset):
            if time.monotonic() >= snap.deadline:
                snap.truncated = True
                break
            try:
                data = snap.track(track, kind, i)
            except LIVE_API_ERRORS:
                data = {"track_type": kind, "track_index": i, "unavailable": True}
                snap.truncated = True
            data["global_track_index"] = i if kind == "track" else info["track_count"] + i
            info[field].append(data)
            yield None
        snap.truncated |= len(items) > offset + limit
    info["truncated"] |= snap.truncated or snap.tree.truncated or cues["truncated"]
    return info


def _intervals(clips: Any, limit: int) -> list[tuple[float, float, int]]:
    items: list[tuple[float, float, int]] = []
    for i, clip in enumerate(clips[:limit]):
        start = bounded(clip.start_time, "start_time", -1e9, 1e9)
        end = bounded(clip.end_time, "end_time", start, 1e9)
        items.append((start, end, i))
    return sorted(items)


def _inspect_track(status: Payload, clips: Any, track_index: int) -> None:
    windows = _intervals(clips, min(128, 1024 - status["total_clips"]))
    status["truncated"] |= len(windows) < len(clips)
    status["total_clips"] += len(windows)
    status["tracks_with_clips"] += int(bool(windows))
    boundary = None
    for start, end, i in windows:
        ratio = start / status["bar_beats"]
        problems = []
        if abs(ratio - round(ratio)) > 1e-4:
            problems.append("off_grid")
        if boundary is not None and abs(start - boundary) > 1e-4:
            problems.append("gaps" if start > boundary else "overlaps")
        for problem in problems:
            status[problem] += 1
            if len(status["problems"]) < 64:
                status["problems"].append(
                    {"track_index": track_index, "clip_index": i, "issue": problem, "start": start}
                )
        boundary = max(boundary, end) if boundary is not None else end


def check_arrangement_sync(s: Any, p: Payload) -> Steps:
    song = s._song
    bar = (
        optional(song, "signature_numerator", 4)
        * 4
        / (optional(song, "signature_denominator", 4) or 4)
    )
    bar = bounded(p.get("bar_beats", bar), "bar_beats", 0.001, 128)
    status: Payload = {
        "bar_beats": bar,
        "truncated": len(song.tracks) > 128,
        "off_grid": 0,
        "gaps": 0,
        "overlaps": 0,
        "tracks_with_clips": 0,
        "total_clips": 0,
        "unavailable_tracks": [],
        "problems": [],
    }
    deadline = time.monotonic() + 5.0
    for i, track in enumerate(song.tracks[:128]):
        if time.monotonic() >= deadline or status["total_clips"] >= 1024:
            status["truncated"] = True
            break
        try:
            _inspect_track(status, track.arrangement_clips, i)
        except LIVE_API_ERRORS:
            status["unavailable_tracks"].append(i)
        yield None
    status["in_sync"] = (
        None
        if status["truncated"] or status["unavailable_tracks"]
        else not (status["off_grid"] or status["overlaps"])
    )
    return status
