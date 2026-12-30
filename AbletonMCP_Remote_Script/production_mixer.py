"""Song settings, channel mixer controls and named audio/MIDI routing."""

import re
from typing import Any

from .host import LIVE_API_ERRORS, Payload
from .production_core import (
    Change,
    EditError,
    Steps,
    boolean,
    bounded,
    index,
    optional,
    same,
    track_at,
    verified,
)
from .production_structure import track_record

SWITCHES = ("metronome", "overdub", "arrangement_overdub", "scale_mode")
LIMITS = {"tempo": (20, 999), "groove_amount": (0, 1.31), "swing_amount": (0, 1)}
INTEGER_SETTINGS = {
    "signature_numerator": (1, 99),
    "signature_denominator": (1, 16),
    "root_note": (0, 11),
}
ROUTES = {
    "input_type": "input_routing_type",
    "input_channel": "input_routing_channel",
    "output_type": "output_routing_type",
    "output_channel": "output_routing_channel",
}


def get_transport(s: Any, p: Payload) -> Payload:
    song = s._song
    settings = (*SWITCHES, *LIMITS, *INTEGER_SETTINGS)
    fields = (
        *settings,
        "scale_name",
        "current_song_time",
        "song_length",
        "loop",
        "loop_start",
        "loop_length",
        "is_playing",
        "name",
    )
    result: Payload = {key: optional(song, key) for key in fields}
    result["supported_settings"] = [k for k in settings if result[k] is not None]
    result["unavailable"] = [k for k in fields if result[k] is None]
    return result


def _song_value(key: str, value: Any) -> bool | float | int:
    if key in SWITCHES:
        return boolean(value, key)
    if key in LIMITS:
        return bounded(value, key, *LIMITS[key])
    if key not in INTEGER_SETTINGS:
        raise ValueError("Invalid song setting")
    low, high = INTEGER_SETTINGS[key]
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{key} outside supported range")
    if key == "signature_denominator" and value not in (1, 2, 4, 8, 16):
        raise ValueError("Invalid denominator")
    return value


def set_song_settings(s: Any, p: Payload) -> Steps:
    changes = [(s._song, k, _song_value(k, v)) for k, v in p.items()]
    return verified(changes, lambda: get_transport(s, {}))


def stop_all_clips(s: Any, p: Payload) -> Payload:
    s._song.stop_all_clips()
    return {"stop_requested": True}


def switch_to_arrangement_view(s: Any, p: Payload) -> Payload:
    s.application().view.show_view("Arranger")
    return {"view": "Arranger"}


def meters(track: Any) -> Payload:
    out: Payload = {}
    for key in ("output_meter_left", "output_meter_right", "output_meter_level"):
        v = optional(track, key)
        out[key] = float(v) if isinstance(v, (float, int)) and 0 <= v <= 1 else None
    return out


def arm_state(track: Any) -> bool:
    return bool(optional(track, "can_be_armed", False) and optional(track, "arm", False))


def _display_value(text: str) -> tuple[float, str]:
    match = re.fullmatch(r"\s*([+-]?(?:\d+\.?\d*|\.\d+))\s*(khz|hz|ms|s|db|%)?\s*", text.casefold())
    if not match:
        raise ValueError("Unrecognized parameter display")
    number = bounded(float(match[1]), "display", -1e12, 1e12)
    unit = match[2] or ""
    if unit == "khz":
        return number * 1000, "hz"
    if unit == "ms":
        return number / 1000, "s"
    return number, unit


def native_value(param: Any, text: Any) -> float:
    """Invert the host formatter without writing trial values to a live device."""
    if not isinstance(text, str) or len(text) > 128:
        raise ValueError("Expected a short display value")
    if optional(param, "is_quantized", False):
        items = param.value_items
        if len(items) > 4096:
            raise ValueError("Too many parameter labels")
        choices = [i for i, label in enumerate(items) if str(label).casefold() == text.casefold()]
        if len(choices) != 1:
            raise ValueError("Unrecognized or ambiguous parameter label")
        return bounded(param.min + choices[0], "value", param.min, param.max)
    return _solve_display(param, text)


def _solve_display(param: Any, text: str) -> float:
    wanted, unit = _display_value(text)

    def value(x: float) -> float:
        shown = str(param.str_for_value(x))
        if unit == "db" and shown.strip().lower().replace(" ", "") in ("-infdb", "-∞db"):
            return float("-inf")
        n, u = _display_value(shown)
        if u != unit:
            raise ValueError("Unit mismatch")
        return n

    lower, upper = float(param.min), float(param.max)
    samples = [value(lower + (upper - lower) * k / 16) for k in range(17)]
    ascending = samples[0] < samples[-1]
    if samples[0] == samples[-1] or sorted(samples, reverse=not ascending) != samples:
        raise ValueError("Ambiguous host display scale")
    if wanted < min(samples) or wanted > max(samples):
        raise ValueError("Display value out of range")
    for _ in range(36):
        mid = (lower + upper) / 2
        shown = value(mid)
        if abs(shown - wanted) <= max(1e-6, abs(wanted) * 0.0001):
            return mid
        if (shown < wanted) == ascending:
            lower = mid
        else:
            upper = mid
    raise ValueError("Display value cannot be represented")


def level(param: Any) -> Payload:
    raw = optional(param, "value")
    silent = raw is not None and raw == optional(param, "min", 0)
    db = None
    if raw is not None and not silent:
        try:
            number, unit = _display_value(str(param.str_for_value(raw)))
            if unit == "db":
                db = number
        except LIVE_API_ERRORS:
            pass
    return {"volume": raw, "volume_db": db, "silence": silent}


def mixer_summary(track: Any) -> Payload:
    mixer = optional(track, "mixer_device")
    sends = optional(mixer, "sends", ())
    return {
        **meters(track),
        **level(optional(mixer, "volume")),
        "panning": optional(optional(mixer, "panning"), "value"),
        "arm": arm_state(track),
        "mute": optional(track, "mute"),
        "solo": optional(track, "solo"),
        "sends": [
            {"send_index": i, "value": optional(v, "value")} for i, v in enumerate(sends[:64])
        ],
    }


def get_mixer_state(s: Any, p: Payload) -> Payload:
    obj, kind, i = track_at(s, p)
    return {**track_record(s, obj, kind, i), **mixer_summary(obj)}


def parameter_edit(param: Any, value: Any) -> Change:
    if not optional(param, "is_enabled", True):
        raise ValueError("Parameter is disabled")
    raw = bounded(value, "value", param.min, param.max)
    if optional(param, "is_quantized", False) and not raw.is_integer():
        raise ValueError("Quantized parameter requires an integer")
    return param, "value", raw


def channel_edits(owner: Any, p: Payload, *, master: bool = False) -> list[Change]:
    edits: list[Change] = []
    if "volume" in p and "volume_db" in p:
        raise ValueError("Choose volume or volume_db")
    if "volume" in p:
        edits.append(parameter_edit(owner.mixer_device.volume, p["volume"]))
    if "volume_db" in p:
        v = p["volume_db"]
        volume = owner.mixer_device.volume
        raw = (
            volume.min
            if v == "silence"
            else native_value(volume, f"{bounded(v, 'volume_db', -1000, 100)} dB")
        )
        edits.append(parameter_edit(volume, raw))
    if "panning" in p:
        edits.append(parameter_edit(owner.mixer_device.panning, p["panning"]))
    for field in ("mute", "solo"):
        if field in p:
            if master:
                raise ValueError("Master has no mute or solo switch")
            edits.append((owner, field, boolean(p[field], field)))
    return edits


def _send_changes(track: Any, sends: Any) -> list[Change]:
    if not isinstance(sends, dict) or len(sends) > 64:
        raise ValueError("Expected a bounded send map")
    changes: list[Change] = []
    for k, v in sends.items():
        if not isinstance(k, str) or re.fullmatch(r"0|[1-9][0-9]?", k) is None:
            raise ValueError("Expected a decimal send index")
        channels = track.mixer_device.sends
        changes.append(parameter_edit(channels[index(int(k), "send_index", len(channels))], v))
    return changes


def _exclusive(s: Any, target: Any, p: Payload) -> list[Change]:
    if not boolean(p.get("exclusive_solo", False), "exclusive_solo"):
        return []
    if p.get("solo") is not True:
        raise ValueError("Exclusive solo requires solo=true")
    tracks, returns = s._song.tracks, s._song.return_tracks
    if len(tracks) + len(returns) > 512:
        raise ValueError("Too many tracks to solo exclusively")
    return [
        (track, "solo", False)
        for group in (tracks, returns)
        for track in group
        if not same(track, target) and track.solo
    ]


def set_track_mixer(s: Any, p: Payload) -> Steps:
    target, kind, _ = track_at(s, p, write=True)
    changes = channel_edits(target, p, master=kind == "master")
    if "arm" in p:
        if kind != "track" or not optional(target, "can_be_armed", False):
            raise ValueError("Cannot arm this track")
        changes.append((target, "arm", boolean(p["arm"], "arm")))
    if "sends" in p:
        if kind == "master":
            raise ValueError("Master has no sends")
        changes.extend(_send_changes(target, p["sends"]))
    changes.extend(_exclusive(s, target, p))
    return verified(changes, lambda: get_mixer_state(s, p))


def route_name(route: Any) -> str:
    return str(optional(route, "display_name", route))


def get_track_routing(s: Any, p: Payload) -> Payload:
    track, kind, pos = track_at(s, p)
    result = track_record(s, track, kind, pos)
    for name, field in ROUTES.items():
        current = optional(track, field)
        choices = optional(track, f"available_{field}s")
        result[name] = route_name(current) if current is not None else None
        result[f"available_{name}s"] = (
            [route_name(v) for v in choices[:256]] if choices is not None else None
        )
        if choices is not None and len(choices) > 256:
            result["truncated"] = True
    return result


def _restore_route(track: Any, saved: dict[str, Any]) -> bool:
    # Restore the type first. A channel only makes sense for its original type.
    try:
        for field, old in saved.items():
            if getattr(track, field) != old:
                setattr(track, field, old)
            if getattr(track, field) != old:
                return False
        return True
    except LIVE_API_ERRORS:
        return False


def _change_route_type(s: Any, p: Payload, change: Change) -> Steps:
    track, field, route = change
    channel = field.removesuffix("type") + "channel"
    saved = {field: getattr(track, field)}
    # Some hosts expose a type without an associated channel selector.
    if hasattr(track, channel):
        saved[channel] = getattr(track, channel)
    try:
        setattr(track, field, route)
        yield None
        if getattr(track, field) != route:
            raise ValueError(f"Readback failed for {field}")
        return get_track_routing(s, p)
    except GeneratorExit:
        _restore_route(track, saved)
        raise
    except LIVE_API_ERRORS as exc:
        restored = _restore_route(track, saved)
        yield None
        try:
            restored = restored and all(getattr(track, k) == v for k, v in saved.items())
        except LIVE_API_ERRORS:
            restored = False
        raise EditError("edit_failed", str(exc), rollback_complete=restored) from exc


def set_track_routing(s: Any, p: Payload) -> Steps:
    track, _, _ = track_at(s, p, write=True)
    fields = ROUTES.keys() & p.keys()
    if len(fields) != 1:
        raise ValueError("Set one route then reread the available channels")
    key = fields.pop()
    field = ROUTES[key]
    choices = getattr(track, f"available_{field}s")
    if len(choices) > 256:
        raise EditError("unsupported", "Too many routes to resolve safely")
    matches = [route for route in choices if route_name(route) == p[key]]
    if len(matches) != 1:
        raise ValueError("Unavailable or ambiguous route")
    change = track, field, matches[0]
    if key.endswith("_type"):
        return _change_route_type(s, p, change)
    return verified([change], lambda: get_track_routing(s, p))
