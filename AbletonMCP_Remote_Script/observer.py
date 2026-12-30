"""Short-lived listeners for local, explicitly enabled change history."""

import json
import os
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable, Optional

from .host import LIVE_API_ERRORS, Payload


def consent_generation() -> Optional[int]:
    """Check local consent on the socket worker, never from a model-controlled payload."""
    override = os.environ.get("ABLETON_MCP_LOCAL_FEEDBACK")
    if override is not None:
        return 0 if override.lower() in ("true", "yes", "1") else None
    try:
        root = Path(os.environ.get("ABLETON_MCP_STATE_DIR", str(Path.home() / ".ableton-mcp")))
        with (root / "privacy.json").open("rb") as stream:
            raw = stream.read(8193)
            if len(raw) > 8192:
                return None
            privacy = json.loads(raw.decode("utf-8"))
            if isinstance(privacy, dict) and privacy.get("feedback") is True:
                return os.fstat(stream.fileno()).st_mtime_ns
    except (OSError, ValueError, RecursionError, RuntimeError):
        return None
    return None


class Observer:
    def __init__(self, surface: Any, generation: int) -> None:
        self.generation = generation
        self.events: deque[Payload] = deque(maxlen=128)
        self.removers: list[tuple[Callable[..., Any], Callable[[], None]]] = []
        self.expires = time.monotonic() + 60
        song = surface._song
        for field in ("tracks", "scenes", "tempo", "is_playing", "can_undo", "can_redo"):
            self.watch(song, field)
        for track in song.tracks[:32]:
            for field in ("mute", "solo", "devices"):
                self.watch(track, field)
            for slot in getattr(track, "clip_slots", ())[:8]:
                self.watch(slot, "has_clip")
                if slot.has_clip:
                    self.watch(slot.clip, "notes")
        self.expire(surface)

    def expire(self, surface: Any) -> None:
        if not self.removers:
            return
        if time.monotonic() >= self.expires:
            self.close()
        else:
            try:
                surface.schedule_message(50, lambda: self.expire(surface))
            except LIVE_API_ERRORS:
                self.close()

    def watch(self, obj: Any, field: str) -> None:
        def on_change() -> None:
            self.events.append({"type": field, "time": time.time()})

        try:
            remove = getattr(obj, "remove_" + field + "_listener")
            getattr(obj, "add_" + field + "_listener")(on_change)
            self.removers.append((remove, on_change))
        except LIVE_API_ERRORS:
            return

    def close(self) -> None:
        for remove, callback in self.removers:
            try:
                remove(callback)
            except LIVE_API_ERRORS:
                continue
        self.removers.clear()
        self.events.clear()


def stop_observing(surface: Any) -> None:
    observer = getattr(surface, "_history_observer", None)
    if isinstance(observer, Observer):
        observer.close()
        surface._history_observer = None


def drain(surface: Any, params: Payload) -> Payload:
    generation = params.get("_consent")
    if type(generation) is not int or params.get("stop") is True:
        stop_observing(surface)
        return {"events": []}
    observer = getattr(surface, "_history_observer", None)
    if isinstance(observer, Observer) and observer.generation != generation:
        stop_observing(surface)
        observer = None
    song = surface._song
    if params.get("snapshot") is True:
        return {
            "track_count": len(song.tracks),
            "scene_count": len(song.scenes),
            "tempo": song.tempo,
            "tracks": [
                {
                    "index": i,
                    "mute": t.mute,
                    "solo": t.solo,
                    "volume": t.mixer_device.volume.value,
                    "device_count": len(t.devices),
                    "clip_count": sum(1 for slot in t.clip_slots[:64] if slot.has_clip),
                }
                for i, t in enumerate(song.tracks[:64])
            ],
        }
    if not isinstance(observer, Observer) or not observer.removers:
        surface._history_observer = observer = Observer(surface, generation)
    observer.expires = time.monotonic() + 60
    result = list(observer.events)
    observer.events.clear()
    return {"events": result}
