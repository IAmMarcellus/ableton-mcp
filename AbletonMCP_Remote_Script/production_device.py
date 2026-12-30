"""Bounded rack inspection and explicit device edits for Live."""

from typing import Any

from .host import LIVE_API_ERRORS, Payload
from .production_core import (
    EditError,
    Steps,
    boolean,
    guard,
    index,
    label,
    optional,
    token,
    track_at,
    verified,
)
from .production_mixer import channel_edits, mixer_summary, native_value, parameter_edit
from .production_structure import record, track_record


def _locate(s: Any, p: Payload, *, write: bool = False) -> tuple[Any, Any, list[int]]:
    track, _, _ = track_at(s, p, write=write)
    path = p.get("device_path")
    if not isinstance(path, list) or len(path) > 9 or len(path) % 2 != 1:
        raise ValueError("Expected a path alternating device and chain indices, ending in a device")
    obj = track
    for depth, value in enumerate(path):
        name = "devices" if depth % 2 == 0 else "chains"
        items = getattr(obj, name)
        obj = items[index(value, name, len(items))]
    guard(s, obj, p, "device_id", required=write)
    return track, obj, path


def _parameter(s: Any, param: Any, i: int) -> Payload:
    result = record(s, param, parameter_index=i, parameter_id=token(s, param))
    for key in ("min", "max", "value", "is_quantized", "is_enabled", "automation_state"):
        result[key] = optional(param, key)
    result["display_value"] = str(param)[:256]
    if result["is_quantized"]:
        labels = optional(param, "value_items", ())
        result["value_items"] = [str(v)[:128] for v in labels[:128]]
        result["truncated"] = len(labels) > 128
    return result


def _blend(obj: Any) -> Any:
    params = obj.parameters
    names = {str(x.name).casefold(): x for x in params[:256]}
    return next(
        (names[key] for key in ("dry/wet", "mix", "dry wet", "amount") if key in names), None
    )


class DeviceTree:
    """One budget shared by a whole chain or an entire snapshot page."""

    def __init__(self, s: Any, *, params: bool = True, budget: int = 1024) -> None:
        self.s = s
        self.params = params
        self.left = budget
        self.truncated = False

    def devices(self, parent: Any, path: list[int]) -> list[Payload]:
        items = optional(parent, "devices", ())
        result: list[Payload] = []
        for i, obj in enumerate(items[:64]):
            if self.left <= 0:
                break
            result.append(self.device(obj, path + [i]))
        self.truncated |= len(items) > len(result)
        return result

    def _chains(self, rack: Any, path: list[int]) -> list[Payload]:
        items = rack.chains
        results: list[Payload] = []
        for i, child in enumerate(items[:32]):
            if len(path) >= 9 or self.left <= 0:
                break
            self.left -= 1
            chain = record(self.s, child, chain_index=i, chain_id=token(self.s, child))
            chain.update(mixer_summary(child))
            chain["devices"] = self.devices(child, path + [i])
            results.append(chain)
        self.truncated |= len(items) > len(results)
        return results

    def device(self, obj: Any, path: list[int]) -> Payload:
        self.left -= 1
        result = record(
            self.s,
            obj,
            device_id=token(self.s, obj),
            device_path=path,
            class_name=str(obj.class_name),
        )
        params = optional(obj, "parameters", ())
        if self.params:
            count = min(256, self.left)
            result["parameters"] = [_parameter(self.s, v, i) for i, v in enumerate(params[:count])]
            self.left -= len(result["parameters"])
            self.truncated |= len(params) > count
        result["automated_parameters"] = [
            i for i, v in enumerate(params[:256]) if optional(v, "automation_state", 0)
        ]
        result["blend_param"] = optional(_blend(obj), "name") if params else None
        if optional(obj, "can_have_chains", False):
            result.update(
                chains=self._chains(obj, path),
                has_macro_map=callable(getattr(obj, "macro_map", None)),
                has_rename_macro=callable(getattr(obj, "rename_macro", None)),
                macros_mapped=[bool(v) for v in optional(obj, "macros_mapped", ())[:16]],
            )
        return result


def get_device_chain(s: Any, p: Payload) -> Payload:
    track, kind, pos = track_at(s, p)
    tree = DeviceTree(s)
    return {
        **track_record(s, track, kind, pos),
        "devices": tree.devices(track, []),
        "truncated": tree.truncated,
    }


def _rack(s: Any, p: Payload, *, write: bool) -> tuple[Any, Any, list[int]]:
    track, obj, path = _locate(s, p, write=write)
    if not optional(obj, "can_have_chains", False):
        raise ValueError("Selected device is not a rack")
    return track, obj, path


def get_rack(s: Any, p: Payload) -> Payload:
    track, obj, path = _rack(s, p, write=False)
    tree = DeviceTree(s)
    return {**tree.device(obj, path), "target_id": token(s, track), "truncated": tree.truncated}


def set_device_parameter_value(s: Any, p: Payload) -> Steps:
    _, obj, _ = _locate(s, p, write=True)
    i = index(p.get("parameter_index"), "parameter_index", len(obj.parameters))
    param = obj.parameters[i]
    guard(s, param, p, "parameter_id")
    if ("value" in p) == ("display_value" in p):
        raise ValueError("Supply either value or display_value")
    raw = p["value"] if "value" in p else native_value(param, p["display_value"])
    return verified([parameter_edit(param, raw)], lambda: _parameter(s, param, i))


def set_rack_chain(s: Any, p: Payload) -> Steps:
    _, obj, _ = _rack(s, p, write=True)
    i = index(p.get("chain_index"), "chain_index", len(obj.chains))
    chain = obj.chains[i]
    guard(s, chain, p, "chain_id")
    return verified(
        channel_edits(chain, p), lambda: {**mixer_summary(chain), "chain_id": token(s, chain)}
    )


def _simpler(s: Any, p: Payload, *, write: bool) -> tuple[Any, Any, list[int]]:
    track, obj, path = _locate(s, p, write=write)
    if obj.class_name not in ("OriginalSimpler", "Simpler"):
        raise ValueError("Select a Simpler device")
    return track, obj, path


def get_simpler(s: Any, p: Payload) -> Payload:
    track, obj, path = _simpler(s, p, write=False)
    result = record(s, obj, device_id=token(s, obj), device_path=path)
    result["target_id"] = token(s, track)
    for key in ("playback_mode", "retrigger", "voices"):
        result[key] = optional(obj, key)
    sample = optional(obj, "sample")
    result["sample"] = (
        {
            key: optional(sample, key)
            for key in (
                "name",
                "length",
                "sample_rate",
                "start_marker",
                "end_marker",
                "warping",
                "warp_mode",
            )
        }
        if sample is not None
        else None
    )
    return result


def edit_simpler(s: Any, p: Payload) -> Steps:
    _, obj, _ = _simpler(s, p, write=True)
    changes: Payload = {}
    if "voices" in p:
        voices = index(p["voices"], "voices", 33)
        if not voices:
            raise ValueError("voices must be positive")
        changes["voices"] = voices
    if "retrigger" in p:
        changes["retrigger"] = boolean(p["retrigger"], "retrigger")
    if "playback_mode" in p:
        changes["playback_mode"] = index(p["playback_mode"], "playback_mode", 3)
    return verified([(obj, k, v) for k, v in changes.items()], lambda: get_simpler(s, p))


def _blend_targets(obj: Any) -> list[Any]:
    if len(obj.chains) > 32:
        raise ValueError("Too many chains for macro mapping")
    result: list[Any] = []
    count = 0
    for chain in obj.chains:
        count += len(chain.devices)
        if count > 64:
            raise ValueError("Too many devices for macro mapping")
        for child in chain.devices:
            param = _blend(child)
            if param is not None and optional(param, "is_enabled", True):
                result.append(param)
    if not result:
        raise ValueError("No enabled blend controls found in the rack")
    return result


def map_rack_magnitude(s: Any, p: Payload) -> Steps:
    _, rack, _ = _rack(s, p, write=True)
    name = label(p.get("macro_name", "Magnitude"), "macro_name")
    if not callable(optional(rack, "macro_map")) or not callable(optional(rack, "rename_macro")):
        raise EditError("unsupported", "This rack cannot map and rename macros")
    if optional(rack, "visible_macro_count", 1) < 1:
        raise ValueError("Make Macro 1 visible first")
    targets = _blend_targets(rack)
    mapped = 0
    try:
        for param in targets:
            rack.macro_map(0, param)
            mapped += 1
        rack.rename_macro(0, name)
        yield None
        states = optional(rack, "macros_mapped", ())
        if states and not states[0]:
            raise ValueError("Macro 1 mapping did not take effect")
    except LIVE_API_ERRORS as exc:
        raise EditError(
            "mapping_failed",
            "Inspect Macro 1 before retrying",
            mapped=mapped,
            rollback_complete=False,
        ) from exc
    return {"macro_name": name, "mapped": mapped, "verified": bool(states)}
