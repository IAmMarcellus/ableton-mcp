"""Live clip program change operations."""

from typing import List, Optional, Sequence, Tuple, Union

from ..host import LIVE_API_ERRORS, LiveHost, LiveObject, Payload
from ..safety import SafetyRefusal
from ..utils import get_track_by_index
from .session_clips import require_clip, slot_at


def _require_creation(params: Payload, *, scene: bool = False) -> None:
    if not params.get("_allow_create_clip", True):
        raise SafetyRefusal("Safety policy refuses create_clip")
    if scene and not params.get("_allow_create_scene", True):
        raise SafetyRefusal("Safety policy refuses edit_structure")


class ClipProgramChangeMixin(LiveHost):
    NATIVE_PROGRAM_CHANGE_DEFAULT_PREFIX = "[AbletonMCP PC]"

    def _get_clip_slot(self, track_index: int, clip_index: int) -> Tuple[LiveObject, LiveObject]:
        track = get_track_by_index(self._song, track_index)
        return track, slot_at(track, clip_index)

    def _find_clip_field(self, clip: LiveObject, candidates: Sequence[str]) -> Optional[str]:
        for field in candidates:
            if hasattr(clip, field):
                return field
        return None

    def _select_detail_clip_for_program_change(
        self, track: LiveObject, clip_slot: LiveObject, clip: LiveObject
    ) -> LiveObject:
        """Select the clip in Detail View before touching Program Change fields."""
        try:
            song_view = getattr(self._song, "view", None)
            if song_view is not None:
                try:
                    song_view.selected_track = track
                except LIVE_API_ERRORS:
                    pass
                try:
                    song_view.highlighted_clip_slot = clip_slot
                except LIVE_API_ERRORS:
                    pass

            application = getattr(self, "application", None)
            if application is not None:
                try:
                    view = application().view
                    view.show_view("Detail")
                    view.show_view("Detail/Clip")
                except LIVE_API_ERRORS:
                    pass

            if song_view is not None and hasattr(song_view, "detail_clip"):
                song_view.detail_clip = clip
                detail_clip = getattr(song_view, "detail_clip", None)
                if detail_clip is not None:
                    return detail_clip
        except LIVE_API_ERRORS as e:
            self.log_message("Could not select Program Change detail clip: " + str(e))
        return clip

    def _clip_program_change_fields(self, clip: LiveObject) -> Payload:
        return {
            "bank": self._find_clip_field(clip, ("bank_select_coarse", "bank")),
            "sub_bank": self._find_clip_field(clip, ("bank_select_fine", "sub_bank")),
            "program": self._find_clip_field(clip, ("program_change",)),
        }

    def _program_change_to_public(self, value: Optional[Union[str, int]]) -> Optional[int]:
        if value is None:
            return None
        try:
            value = int(value)
        except (TypeError, ValueError):
            return None
        if value < 0:
            return None
        return value + 1

    def _program_change_to_live(self, value: Optional[Union[str, int]], name: str) -> int:
        if value is None:
            return -1
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            raise ValueError(
                f"{name} must be an integer from 1 to 128, or null to disable it"
            ) from None
        if parsed < 1 or parsed > 128:
            raise ValueError(f"{name} must be an integer from 1 to 128, or null to disable it")
        return parsed - 1

    def _clip_program_change_unsupported(
        self,
        track_index: int,
        clip_index: int,
        clip: Optional[LiveObject] = None,
        message: Optional[str] = None,
    ) -> Payload:
        return {
            "status": "unsupported",
            "track_index": track_index,
            "clip_index": clip_index,
            "clip_name": getattr(clip, "name", None) if clip is not None else None,
            "is_midi_clip": bool(getattr(clip, "is_midi_clip", False))
            if clip is not None
            else False,
            "supports_program_change": False,
            "bank": None,
            "sub_bank": None,
            "program": None,
            "message": message
            or "This clip does not expose MIDI Program Change fields through the Live API",
        }

    def _inspect_clip_program_change_debug(self, track_index: int, clip_index: int) -> Payload:
        """Return diagnostic details for Live clip Program Change support."""
        try:
            track, clip_slot = self._get_clip_slot(track_index, clip_index)
            original_clip = require_clip(clip_slot)
            detail_clip = self._select_detail_clip_for_program_change(
                track, clip_slot, original_clip
            )
            candidates = (
                "bank_select_coarse",
                "bank_select_fine",
                "program_change",
                "bank",
                "sub_bank",
                "program",
            )

            def inspect_object(obj: LiveObject) -> Payload:
                names: List[str] = []
                try:
                    names = [
                        name
                        for name in dir(obj)
                        if "bank" in name.lower()
                        or "program" in name.lower()
                        or "preset" in name.lower()
                    ]
                except LIVE_API_ERRORS as e:
                    names = ["dir_error: {0}".format(e)]

                values = {}
                for name in candidates:
                    try:
                        value = getattr(obj, name)
                        values[name] = {
                            "hasattr": hasattr(obj, name),
                            "value_repr": repr(value),
                        }
                    except LIVE_API_ERRORS as e:
                        values[name] = {
                            "hasattr": False,
                            "error": "{0}: {1}".format(type(e).__name__, e),
                        }

                return {
                    "repr": repr(obj),
                    "type": str(type(obj)),
                    "class": str(getattr(obj, "__class__", "")),
                    "is_midi_clip": bool(getattr(obj, "is_midi_clip", False)),
                    "matching_dir_names": names[:80],
                    "candidate_values": values,
                }

            song_view = getattr(self._song, "view", None)
            return {
                "status": "ok",
                "track_index": track_index,
                "clip_index": clip_index,
                "track_name": track.name,
                "original_clip": inspect_object(original_clip),
                "detail_clip": inspect_object(detail_clip),
                "same_object_repr": repr(original_clip) == repr(detail_clip),
                "song_view_detail_clip": inspect_object(getattr(song_view, "detail_clip", None))
                if song_view is not None
                else None,
                "highlighted_clip_slot_matches": getattr(song_view, "highlighted_clip_slot", None)
                == clip_slot
                if song_view is not None
                else None,
            }
        except Exception as e:
            self.log_message("Error inspecting clip program change debug: " + str(e))
            raise

    def _get_clip_program_change(self, track_index: int, clip_index: int) -> Payload:
        """Get MIDI Bank/Sub-bank/Program Change values from a Session View MIDI clip."""
        try:
            track, clip_slot = self._get_clip_slot(track_index, clip_index)
            clip = require_clip(clip_slot)
            if not getattr(clip, "is_midi_clip", False):
                return self._clip_program_change_unsupported(
                    track_index,
                    clip_index,
                    clip,
                    "Program Change is only available on MIDI clips",
                )

            clip = self._select_detail_clip_for_program_change(track, clip_slot, clip)
            fields = self._clip_program_change_fields(clip)
            if not fields["program"]:
                return self._clip_program_change_unsupported(track_index, clip_index, clip)

            values = {}
            for key, field in fields.items():
                values[key] = (
                    self._program_change_to_public(getattr(clip, field)) if field else None
                )

            return {
                "status": "ok",
                "track_index": track_index,
                "track_name": track.name,
                "clip_index": clip_index,
                "clip_name": clip.name,
                "is_midi_clip": True,
                "supports_program_change": True,
                "supported_fields": {key: field is not None for key, field in fields.items()},
                "bank": values["bank"],
                "sub_bank": values["sub_bank"],
                "program": values["program"],
            }
        except Exception as e:
            self.log_message("Error getting clip program change: " + str(e))
            raise

    def _set_clip_program_change(
        self, track_index: int, clip_index: int, program_change: Payload
    ) -> Payload:
        """Set MIDI Bank/Sub-bank/Program Change values on a Session View MIDI clip.

        Public values are 1-128. A null value disables the corresponding selector.
        """
        try:
            track, clip_slot = self._get_clip_slot(track_index, clip_index)
            clip = require_clip(clip_slot)
            if not getattr(clip, "is_midi_clip", False):
                return self._clip_program_change_unsupported(
                    track_index,
                    clip_index,
                    clip,
                    "Program Change is only available on MIDI clips",
                )

            clip = self._select_detail_clip_for_program_change(track, clip_slot, clip)
            fields = self._clip_program_change_fields(clip)
            if not fields["program"]:
                return self._clip_program_change_unsupported(track_index, clip_index, clip)

            provided = [key for key in ("bank", "sub_bank", "program") if key in program_change]
            if not provided:
                raise ValueError("At least one of bank, sub_bank, or program is required")

            for key in provided:
                field = fields.get(key)
                if not field:
                    return self._clip_program_change_unsupported(
                        track_index,
                        clip_index,
                        clip,
                        f"Live does not expose the {key} Program Change field for this clip",
                    )
                live_value = self._program_change_to_live(program_change.get(key), key)
                try:
                    setattr(clip, field, live_value)
                except LIVE_API_ERRORS as set_error:
                    return self._clip_program_change_unsupported(
                        track_index,
                        clip_index,
                        clip,
                        f"Live did not allow writing the {key} Program Change field: {set_error}",
                    )

            if "name" in program_change and program_change.get("name"):
                clip.name = str(program_change.get("name"))

            result = self._get_clip_program_change(track_index, clip_index)
            result["changed_fields"] = provided
            return result
        except Exception as e:
            self.log_message("Error setting clip program change: " + str(e))
            raise

    def _send_clip_program_change(
        self, track_index: int, clip_index: int, program_change: Payload
    ) -> Payload:
        """Create/reuse a MIDI clip, set Program Change values, and fire it."""
        try:
            if "program" not in program_change or program_change.get("program") is None:
                raise ValueError("program is required to send a Program Change")

            _, clip_slot = self._get_clip_slot(track_index, clip_index)
            created_clip = False
            if not clip_slot.has_clip:
                _require_creation(program_change)
                length = float(program_change.get("length", 4.0))
                clip_slot.create_clip(length)
                created_clip = True

            if "name" not in program_change:
                program_change = dict(program_change)
                program_change["name"] = f"Program Change {program_change.get('program')}"

            result = self._set_clip_program_change(track_index, clip_index, program_change)
            if result.get("status") != "ok":
                result["created_clip"] = created_clip
                result["fired"] = False
                return result

            clip_slot.fire()
            result["created_clip"] = created_clip
            result["fired"] = True
            return result
        except Exception as e:
            self.log_message("Error sending clip program change: " + str(e))
            raise

    def _native_program_change_prefix(self, params: Payload) -> str:
        prefix = str(
            params.get("reserved_name_prefix") or self.NATIVE_PROGRAM_CHANGE_DEFAULT_PREFIX
        ).strip()
        return prefix or self.NATIVE_PROGRAM_CHANGE_DEFAULT_PREFIX

    def _is_native_program_change_clip(self, clip: LiveObject, prefix: str) -> bool:
        return str(getattr(clip, "name", "") or "").startswith(prefix)

    def _native_program_change_clip_name(self, params: Payload, prefix: str) -> str:
        name = str(params.get("name") or "Program Change {0}".format(params.get("program"))).strip()
        if not name:
            name = "Program Change {0}".format(params.get("program"))
        if name.startswith(prefix):
            return name
        return "{0} {1}".format(prefix, name)

    def _parse_optional_clip_index(self, params: Payload) -> Optional[int]:
        if params.get("clip_index") is None:
            return None
        try:
            clip_index = int(params.get("clip_index"))
        except (TypeError, ValueError):
            raise ValueError("clip_index must be a non-negative integer") from None
        if clip_index < 0:
            raise ValueError("clip_index must be a non-negative integer")
        return clip_index

    def _append_scene_for_native_program_change(
        self, track_index: int, current_slot_count: int
    ) -> Tuple[LiveObject, int, LiveObject]:
        if not hasattr(self._song, "create_scene"):
            raise RuntimeError(
                "No empty clip slots are available, and this Live API does not expose create_scene"
            )

        scene_index = current_slot_count
        try:
            scene_index = len(getattr(self._song, "scenes", ()))
        except LIVE_API_ERRORS:
            pass

        self._song.create_scene(scene_index)
        track = get_track_by_index(self._song, track_index)
        if len(track.clip_slots) <= current_slot_count:
            raise RuntimeError("Live did not create a new clip slot for the Program Change clip")
        return track, current_slot_count, track.clip_slots[current_slot_count]

    def _resolve_native_program_change_slot(
        self, track_index: int, track: LiveObject, params: Payload, prefix: str
    ) -> Payload:
        slot_policy = str(params.get("slot_policy") or "reserved_empty")
        if slot_policy not in ("reserved_empty", "requested"):
            raise ValueError("slot_policy must be 'reserved_empty' or 'requested'")

        requested_clip_index = self._parse_optional_clip_index(params)
        if requested_clip_index is not None:
            clip_slot = slot_at(track, requested_clip_index)
            if clip_slot.has_clip and not self._is_native_program_change_clip(
                clip_slot.clip, prefix
            ):
                raise RuntimeError(
                    "Clip slot {0} already contains a non-reserved clip; refusing to overwrite it".format(
                        requested_clip_index
                    )
                )
            return {
                "track": track,
                "clip_index": requested_clip_index,
                "clip_slot": clip_slot,
                "created_scene": False,
                "reused_reserved_clip": clip_slot.has_clip,
                "slot_policy": slot_policy,
            }

        if slot_policy == "requested":
            raise ValueError("clip_index is required when slot_policy is 'requested'")

        for clip_index, clip_slot in enumerate(track.clip_slots):
            if clip_slot.has_clip and self._is_native_program_change_clip(clip_slot.clip, prefix):
                return {
                    "track": track,
                    "clip_index": clip_index,
                    "clip_slot": clip_slot,
                    "created_scene": False,
                    "reused_reserved_clip": True,
                    "slot_policy": slot_policy,
                }

        for clip_index, clip_slot in enumerate(track.clip_slots):
            if not clip_slot.has_clip:
                return {
                    "track": track,
                    "clip_index": clip_index,
                    "clip_slot": clip_slot,
                    "created_scene": False,
                    "reused_reserved_clip": False,
                    "slot_policy": slot_policy,
                }

        _require_creation(params, scene=True)
        track, clip_index, clip_slot = self._append_scene_for_native_program_change(
            track_index, len(track.clip_slots)
        )
        return {
            "track": track,
            "clip_index": clip_index,
            "clip_slot": clip_slot,
            "created_scene": True,
            "reused_reserved_clip": False,
            "slot_policy": slot_policy,
        }

    def _native_program_change_status(self, params: Optional[Payload] = None) -> Payload:
        """Inspect native clip Program Change slot availability for a track."""
        params = params or {}
        track_index = int(params.get("track_index", 0))
        prefix = self._native_program_change_prefix(params)
        track = get_track_by_index(self._song, track_index)

        reserved_clip_indices = []
        empty_clip_indices = []
        for clip_index, clip_slot in enumerate(track.clip_slots):
            if clip_slot.has_clip:
                if self._is_native_program_change_clip(clip_slot.clip, prefix):
                    reserved_clip_indices.append(clip_index)
            else:
                empty_clip_indices.append(clip_index)

        return {
            "status": "ok",
            "track_index": track_index,
            "track_name": track.name,
            "reserved_name_prefix": prefix,
            "reserved_clip_indices": reserved_clip_indices,
            "first_reserved_clip_index": reserved_clip_indices[0]
            if reserved_clip_indices
            else None,
            "first_empty_clip_index": empty_clip_indices[0] if empty_clip_indices else None,
            "can_create_scene": hasattr(self._song, "create_scene"),
            "slot_policy": "reserved_empty",
        }

    def _send_native_program_change(self, params: Payload) -> Payload:
        """Create/reuse a reserved MIDI clip, set native Program Change values, and fire it."""
        try:
            params = params or {}
            if params.get("track_index") is None:
                raise ValueError("track_index is required")
            if params.get("program") is None:
                raise ValueError("program is required to send a native Program Change")

            track_index = int(params.get("track_index"))
            prefix = self._native_program_change_prefix(params)
            track = get_track_by_index(self._song, track_index)
            slot_result = self._resolve_native_program_change_slot(
                track_index, track, params, prefix
            )
            track = slot_result["track"]
            clip_index = slot_result["clip_index"]
            clip_slot = slot_result["clip_slot"]

            playing_clip_indices = []
            for index, slot in enumerate(track.clip_slots):
                if (
                    index != clip_index
                    and slot.has_clip
                    and getattr(slot.clip, "is_playing", False)
                ):
                    playing_clip_indices.append(index)

            created_clip = False
            if not clip_slot.has_clip:
                _require_creation(params)
                length = float(params.get("length", 4.0))
                if length <= 0:
                    raise ValueError("length must be greater than 0")
                clip_slot.create_clip(length)
                created_clip = True

            program_change = {
                key: params[key] for key in ("bank", "sub_bank", "program") if key in params
            }
            program_change["name"] = self._native_program_change_clip_name(params, prefix)

            result = self._set_clip_program_change(track_index, clip_index, program_change)
            result["native_program_change"] = True
            result["slot_policy"] = slot_result["slot_policy"]
            result["reserved_name_prefix"] = prefix
            result["created_scene"] = slot_result["created_scene"]
            result["created_clip"] = created_clip
            result["reused_reserved_clip"] = slot_result["reused_reserved_clip"]
            result["fired"] = False
            result["warning"] = (
                "Firing a Program Change clip may stop any currently playing Session clip on the same track."
            )
            result["playing_clip_indices_before_fire"] = playing_clip_indices

            if result.get("status") != "ok":
                return result

            clip_slot.fire()
            result["fired"] = True
            return result
        except Exception as e:
            self.log_message("Error sending native program change: " + str(e))
            raise
