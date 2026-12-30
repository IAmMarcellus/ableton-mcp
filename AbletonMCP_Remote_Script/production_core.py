"""Instance-local Live object identities and verified, reversible property writes."""

from collections import OrderedDict
from math import isclose, isfinite
from typing import Any, Callable, Generator

from .host import LIVE_API_ERRORS, Payload

Steps = Generator[None, None, Payload]
Change = tuple[Any, str, Any]


class EditError(RuntimeError):
    def __init__(self, code: str, message: str, **details: Any) -> None:
        super().__init__(message)
        self.code = code
        self.details = details


def bounded(value: Any, name: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    if not low <= value <= high or not isfinite(value):
        raise ValueError(f"{name} outside supported range")
    return float(value)


def index(value: Any, field: str, count: int = 2**63) -> int:
    if type(value) is not int or not 0 <= value < count:
        raise ValueError(f"{field} must be a valid zero-based index")
    return value


def boolean(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field} must be boolean")
    return value


def label(value: Any, field: str = "name") -> str:
    if not isinstance(value, str) or len(value) > 256:
        raise ValueError(f"{field} must be a string of at most 256 characters")
    return value


def optional(obj: Any, field: str, default: Any = None) -> Any:
    try:
        value = getattr(obj, field)
    except LIVE_API_ERRORS:
        return default
    if isinstance(value, float) and not isfinite(value):
        return default
    return value


def same(a: Any, b: Any) -> bool:
    if a is b:
        return True
    # Live can expose multiple Python proxies representing one host object.
    if type(a) is type(b) and type(a).__module__.split(".")[0] in ("Live", "_Live"):
        try:
            return bool(a == b)
        except LIVE_API_ERRORS:
            return False
    return False


ProxyBucket = tuple[type[Any], int | None]


def _proxy_bucket(obj: Any) -> ProxyBucket | None:
    """Narrow candidates only. A host pointer or hash never establishes identity."""
    kind = type(obj)
    if kind.__eq__ is object.__eq__ or kind.__module__.split(".")[0] not in ("Live", "_Live"):
        return None
    if kind.__hash__ is not None and kind.__hash__ is not object.__hash__:
        try:
            return kind, hash(obj)
        except (*LIVE_API_ERRORS, OverflowError):
            pass
    # A wrapper's Python identity is not a stable hash for its underlying Live object.
    pointer = optional(obj, "_live_ptr")
    return kind, pointer if type(pointer) is int else None


class Identities:
    """Retain proxies to prevent Python id reuse. Evicted targets require a fresh read."""

    def __init__(self, instance: str, song: Any) -> None:
        self.instance = instance
        self.song = song
        self.objects: OrderedDict[str, Any] = OrderedDict()
        self.keys: dict[int, tuple[str, ProxyBucket | None]] = {}
        self.buckets: dict[ProxyBucket, set[str]] = {}
        self.counter = 0

    def _evict(self) -> None:
        key, old = self.objects.popitem(last=False)
        # Retain the original bucket key so eviction never queries an invalidated proxy.
        _, bucket = self.keys.pop(id(old))
        if bucket is not None:
            self.buckets[bucket].remove(key)
            if not self.buckets[bucket]:
                del self.buckets[bucket]

    def token(self, obj: Any) -> str:
        if obj is None:
            raise ValueError("Unavailable target")
        existing = self.keys.get(id(obj))
        if existing is not None:
            self.objects.move_to_end(existing[0])
            return existing[0]
        bucket = _proxy_bucket(obj)
        if bucket is not None:
            for key in self.buckets.get(bucket, ()):
                if same(obj, self.objects[key]):
                    self.objects.move_to_end(key)
                    return key
        if len(self.objects) >= 4096:
            self._evict()
        self.counter += 1
        token = f"{self.instance}-{self.counter:x}"
        self.objects[token] = obj
        self.keys[id(obj)] = token, bucket
        if bucket is not None:
            self.buckets.setdefault(bucket, set()).add(token)
        return token


def registry(surface: Any) -> Identities:
    book = getattr(surface, "_production_identities", None)
    instance = str(surface._production_instance)
    if (
        not isinstance(book, Identities)
        or book.instance != instance
        or not same(surface._song, book.song)
    ):
        # Do not let a set change recycle existing IDs even if Live reused this surface.
        fresh = Identities(instance, surface._song)
        if isinstance(book, Identities):
            fresh.counter = book.counter
        surface._production_identities = fresh
        return fresh
    return book


def token(surface: Any, target: Any) -> str:
    return registry(surface).token(target)


def guard(surface: Any, target: Any, params: Payload, field: str, *, required: bool = True) -> None:
    if not required and field not in params:
        return
    value = params.get(field)
    if (
        not isinstance(value, str)
        or target is None
        or not same(target, registry(surface).objects.get(value))
    ):
        raise EditError("stale_target", f"Missing or stale {field}. Read the target again.")


def track_at(surface: Any, params: Payload, *, write: bool = False) -> tuple[Any, str, int]:
    song = surface._song
    kind = params.get("track_type", "track")
    pos = index(params.get("track_index", 0), "track_index")
    if "track_type" not in params and pos >= len(song.tracks):
        kind, pos = "return", pos - len(song.tracks)
    if kind == "master":
        if pos != 0:
            raise ValueError("Use index zero for the master track")
        obj = song.master_track
    elif kind in ("track", "return"):
        tracks = song.tracks if kind == "track" else song.return_tracks
        obj = tracks[index(pos, "track_index", len(tracks))]
    else:
        raise ValueError("Unknown track_type")
    guard(surface, obj, params, "target_id", required=write)
    if "expected_track_name" in params and params["expected_track_name"] != obj.name:
        raise EditError("stale_target", "Track name changed")
    return obj, kind, pos


def addressed_clip(surface: Any, params: Payload, *, write: bool = False) -> tuple[Any, Any]:
    track, kind, _ = track_at(surface, params, write=write)
    if kind != "track":
        raise ValueError("Clip operations require a regular track")
    location = params.get("location", "session")
    if location == "session":
        slots = track.clip_slots
        slot = slots[index(params.get("clip_index"), "clip_index", len(slots))]
        if not slot.has_clip:
            raise ValueError("Clip slot is empty")
        clip = slot.clip
    elif location == "arrangement":
        clips = track.arrangement_clips
        clip = clips[index(params.get("clip_index"), "clip_index", len(clips))]
    else:
        raise ValueError("Unknown clip location")
    guard(surface, clip, params, "clip_id", required=write)
    return track, clip


def matches(actual: Any, wanted: Any) -> bool:
    if isinstance(wanted, float):
        return isclose(float(actual), wanted, rel_tol=1e-5, abs_tol=1e-6)
    return bool(actual == wanted)


def _verify(values: list[Change]) -> None:
    for obj, field, desired in values:
        if not matches(getattr(obj, field), desired):
            raise ValueError(f"Readback failed for {field}")


def _restore(before: list[Change]) -> bool:
    restored = True
    for obj, field, old in reversed(before):
        try:
            setattr(obj, field, old)
        except LIVE_API_ERRORS:
            restored = False
    return restored


def verified(edits: list[Change], readback: Callable[[], Payload]) -> Steps:
    """Preflight the entire batch, then wait a host tick before checking the result."""
    if not edits:
        raise ValueError("At least one change required")
    before = [(obj, field, getattr(obj, field)) for obj, field, _ in edits]
    attempted = 0
    try:
        for obj, field, value in edits:
            attempted += 1
            setattr(obj, field, value)
        yield None
        _verify(edits)
        return readback()
    except GeneratorExit:
        _restore(before[:attempted])
        raise
    except LIVE_API_ERRORS as exc:
        restored = _restore(before[:attempted])
        yield None
        try:
            _verify(before)
        except LIVE_API_ERRORS:
            restored = False
        raise EditError(
            "edit_failed", f"{exc} (rollback_complete={restored})", rollback_complete=restored
        ) from exc
