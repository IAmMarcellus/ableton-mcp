"""Deterministic, bar-based transformations. No host lookup, even for meter."""

import copy
import json
import math
import random
from collections.abc import Callable

from ableton_mcp.domain.notes import Note
from ableton_mcp.offline.validation import Params, fields, integer, number, text

_SCALES = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "phrygian": (0, 1, 3, 5, 7, 8, 10),
    "lydian": (0, 2, 4, 6, 7, 9, 11),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "locrian": (0, 1, 3, 5, 6, 8, 10),
    "harmonic_minor": (0, 2, 3, 5, 7, 8, 11),
    "melodic_minor": (0, 2, 3, 5, 7, 9, 11),
    "minor_pentatonic": (0, 3, 5, 7, 10),
    "major_pentatonic": (0, 2, 4, 7, 9),
    "blues": (0, 3, 5, 6, 7, 10),
    "chromatic": tuple(range(12)),
}
_ROOTS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_ORDER = (
    "transpose",
    "scale",
    "quantize",
    "swing",
    "offset",
    "role_offsets",
    "velocity",
    "articulation",
    "humanize",
)
_MAX_BARS = 1_000_000
_UNPITCHED = {"drums", "perc", "percussion"}


def _pitch_class(value: object) -> int:
    if isinstance(value, str):
        accidental = {"": 0, "b": -1, "#": 1}
        if value[:1].upper() not in _ROOTS or value[1:] not in accidental:
            raise ValueError("Unknown scale root")
        return (_ROOTS[value[0].upper()] + accidental[value[1:]]) % 12
    return integer(value, "root", 0, 11)


def _intervals(scale: Params) -> tuple[int, ...]:
    if "intervals" in scale:
        raw = scale["intervals"]
        if "name" in scale or not isinstance(raw, list) or not 1 <= len(raw) <= 12:
            raise ValueError("Specify one named scale or 1..12 intervals")
        return tuple(integer(i, "interval", 0, 11) for i in raw)
    name = text(scale.get("name"), "scale name").lower().replace(" ", "_")
    if name not in _SCALES:
        raise ValueError(f"Available scales: {', '.join(_SCALES)}")
    return _SCALES[name]


def _pitches(ops: Params) -> list[int]:
    offset = integer(ops.get("transpose", 0), "transpose", -127, 127)
    scale = fields(ops["scale"], "scale", "root name intervals") if "scale" in ops else None
    allowed = list(range(128))
    if scale is not None:
        tonic = _pitch_class(scale.get("root"))
        classes = _intervals(scale)
        allowed = [n for n in allowed if (n - tonic) % 12 in classes]
    return [min(allowed, key=lambda n, target=p + offset: abs(n - target)) for p in range(128)]


def _timing(ops: Params) -> Callable[[float, str], float]:
    quant = fields(ops.get("quantize", {}), "quantize", "grid strength")
    grid = number(quant.get("grid", 1 / 16), "grid", 1e-8, _MAX_BARS)
    strength = number(quant.get("strength", int("quantize" in ops)), "strength", 0, 1)
    swing = number(ops.get("swing", 0), "swing", 0, 1)
    shift = number(ops.get("offset", 0), "offset", -_MAX_BARS, _MAX_BARS)
    offsets = fields(ops.get("role_offsets", {}), "role_offsets")
    by_role = {
        role: number(value, "role offset", -_MAX_BARS, _MAX_BARS) for role, value in offsets.items()
    }

    def position(start: float, role: str) -> float:
        step = math.floor(start / grid + 0.5)
        snap = (step * grid - start) * strength
        delay = grid * swing / 2 if step % 2 else 0
        return start + snap + delay + shift + by_role.get(role, 0)

    return position


def _dynamics(ops: Params) -> Callable[[int, float], int]:
    value = fields(
        ops.get("velocity", {}), "velocity", "mode value add multiply min max compress accent_map"
    )
    mode = value.get("mode", "scale")
    if mode not in ("scale", "set", "add", "multiply", "compress"):
        raise ValueError("Unknown velocity mode")
    fixed = integer(value.get("value"), "value", 0, 127) if mode == "set" else None
    low = integer(value.get("min", 0), "min", 0, 127)
    high = integer(value.get("max", 127), "max", low, 127)
    delta = number(value.get("add", 0), "add", -127, 127)
    factor = number(value.get("multiply", 1), "multiply", 0, 128)
    amount = number(value.get("compress", 0), "compress", 0, 1)
    raw = value.get("accent_map", [0])
    if not isinstance(raw, list) or not 1 <= len(raw) <= 256:
        raise ValueError("accent_map requires 1..256 offsets per bar")
    accents = [number(v, "accent", -127, 127) for v in raw]

    def velocity(original: int, start: float) -> int:
        base = original if fixed is None else fixed
        accent = accents[math.floor(start * len(accents)) % len(accents)]
        shaped = base * factor + delta + accent
        adjusted = shaped * (1 - amount) + (low + high) / 2 * amount
        return min(high, max(low, round(adjusted)))

    return velocity


def _legato(notes: list[Params], clip: float, amount: float) -> None:
    lanes: dict[tuple[str, int], list[Params]] = {}
    for note in notes:
        role = note.get("role", "pitched")
        # A hat hit should never shorten a kick. Chord tones share one onset lane.
        pitch = note["pitch"] if role in _UNPITCHED else -1
        lanes.setdefault((role, pitch), []).append(note)
    for lane in lanes.values():
        onsets = sorted({float(n["start"]) for n in lane})
        spans = {a: b - a for a, b in zip(onsets, onsets[1:] + [onsets[0] + clip], strict=True)}
        for note in lane:
            note["length"] = spans[note["start"]] * amount


def _lengths(ops: Params, notes: list[Params], clip: float) -> None:
    art = fields(ops.get("articulation", {}), "articulation", "mode amount")
    mode = art.get("mode", "gate")
    if mode not in ("gate", "legato", "staccato", "set"):
        raise ValueError("Unknown articulation mode")
    amount = number(art.get("amount", 0.5 if mode == "staccato" else 1), "amount", 1e-8, _MAX_BARS)
    if mode == "legato":
        _legato(notes, clip, amount)
    else:
        for n in notes:
            n["length"] = amount if mode == "set" else float(n["length"]) * amount


def _humanize(ops: Params, notes: list[Params], clip: float) -> None:
    h = fields(ops["humanize"], "humanize", "seed timing velocity length")
    generator = random.Random(integer(h.get("seed", 0), "seed", 0, 2**63 - 1))
    timing = number(h.get("timing", 0), "timing", 0, clip)
    velocity = integer(h.get("velocity", 0), "velocity", 0, 127)
    length = number(h.get("length", 0), "length", 0, clip)
    for n in notes:
        n["start"] = (n["start"] + generator.uniform(-timing, timing)) % clip
        n["length"] = max(1e-8, n["length"] + generator.uniform(-length, length))
        n["velocity"] = min(127, max(0, n["velocity"] + generator.randint(-velocity, velocity)))


def preview(params: Params) -> Params:
    """Preserve user metadata and identities on copies, including muted notes."""
    ops = fields(params.get("ops", {}), "ops", " ".join(_ORDER))
    clip = number(params.get("clip_length"), "clip_length", 1e-8, _MAX_BARS)
    items = params.get("notes")
    if not isinstance(items, list) or len(items) > 10000:
        raise ValueError("notes must be an array of at most 10000 elements")
    if len(json.dumps(params, allow_nan=False)) > 16 * 1024 * 1024:
        raise ValueError("Preview exceeds the 16 MiB input limit")
    timing, velocity, pitches = _timing(ops), _dynamics(ops), _pitches(ops)
    result: list[Params] = []
    for index, entry in enumerate(items):
        note = Note.parse(entry, index)
        role = text(entry.get("role", "pitched"), "role", 64)
        number(note.start_bars, "start", -_MAX_BARS, _MAX_BARS)
        number(note.length_bars, "length", 1e-8, _MAX_BARS)
        new = copy.deepcopy(entry)
        if role not in _UNPITCHED:
            new["pitch"] = pitches[note.pitch]
        new["start"] = timing(note.start_bars, role) % clip
        new["velocity"] = velocity(note.velocity, note.start_bars)
        new["length"] = float(note.length_bars)
        result.append(new)
    if "articulation" in ops:
        _lengths(ops, result, clip)
    if "humanize" in ops:
        _humanize(ops, result, clip)
    return {
        "preview_only": True,
        "notes": result,
        "operations": [key for key in _ORDER if key in ops],
    }
