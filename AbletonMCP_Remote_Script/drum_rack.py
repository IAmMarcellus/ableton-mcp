# Drum Rack pad management for AbletonMCP Remote Script
import traceback
from typing import Dict, List, NoReturn, Optional, Sequence, Tuple, Union

from .host import LIVE_API_ERRORS, BrowserClient, DeviceClient, LiveObject, Payload
from .utils import get_track_by_index

DEFAULT_DRUM_RACK_URI = "query:Drums#Drum%20Rack"


class DrumRackLoadError(RuntimeError):
    """Preserve diagnostic details for partial operations."""

    drum_rack_operation_details: Payload


class DrumRackMixin(DeviceClient, BrowserClient):
    """Mixin containing Drum Rack pad management methods."""

    def _drum_rack_management(self, params: Payload) -> Payload:
        """Create, inspect, and mutate Drum Rack pads."""
        try:
            action = params.get("action", "")
            track_index = params.get("track_index", 0)
            rack_device_index = params.get("rack_device_index", None)

            if action == "create":
                rack_uri = params.get("rack_uri", DEFAULT_DRUM_RACK_URI)
                pads = params.get("pads", [])
                name = params.get("name", None)
                return self._create_drum_rack_with_pads(track_index, rack_uri, pads, name)

            if action == "update_pads":
                operations = params.get("operations", [])
                return self._update_drum_rack_pads(track_index, rack_device_index, operations)

            if action == "inspect":
                notes = params.get("notes", None)
                include_empty = params.get("include_empty", False)
                return self._inspect_drum_rack(track_index, rack_device_index, notes, include_empty)

            raise ValueError("Unknown drum_rack_management action: {0}".format(action))
        except Exception as e:
            self.log_message("Error in drum_rack_management: {0}".format(str(e)))
            self.log_message(traceback.format_exc())
            raise

    def _create_drum_rack_with_pads(
        self, track_index: int, rack_uri: str, pads: List[Payload], name: Optional[str] = None
    ) -> Payload:
        if not isinstance(pads, list):
            raise ValueError("pads must be a list")

        operations = []
        for pad in pads:
            if not isinstance(pad, dict):
                raise ValueError("each pad entry must be an object")
            operations.append(
                {
                    "type": "set",
                    "note": pad.get("note"),
                    "uri": pad.get("uri"),
                    "mode": pad.get("mode", "replace"),
                }
            )

        self._validate_drum_rack_operations(operations)
        browser_items = self._validate_browser_uris(
            [rack_uri] + [operation.get("uri") for operation in operations]
        )

        track = get_track_by_index(self._song, track_index)
        devices_before_count = len(track.devices)
        load_result = self._load_browser_item(track_index, rack_uri)
        track = get_track_by_index(self._song, track_index)
        rack_index, rack = self._find_loaded_drum_rack(track, devices_before_count)

        if name:
            try:
                rack.name = name
            except LIVE_API_ERRORS as e:
                self.log_message("Could not rename Drum Rack: {0}".format(str(e)))

        operation_result = self._apply_drum_rack_operations(
            track, rack, rack_index, operations, browser_items
        )
        inspect_result = self._safe_inspect_drum_rack(track_index, rack_index)
        status = operation_result.get("status", "ok")
        if inspect_result.get("status") == "error":
            status = "error"

        return self._finalize_drum_rack_response(
            {
                "status": status,
                "action": "create",
                "track_index": track_index,
                "rack_device_index": rack_index,
                "rack_name": rack.name,
                "rack_uri": rack_uri,
                "rack_load_result": load_result,
                "operations": operation_result.get("operations", []),
                "rack": inspect_result.get("rack", {}),
                "inspect_error": inspect_result.get("error"),
            }
        )

    def _update_drum_rack_pads(
        self, track_index: int, rack_device_index: Optional[int], operations: List[Payload]
    ) -> Payload:
        if not isinstance(operations, list):
            raise ValueError("operations must be a list")

        self._validate_drum_rack_operations(operations)
        browser_items = self._validate_browser_uris(
            [
                operation.get("uri")
                for operation in operations
                if isinstance(operation, dict) and operation.get("type", "set") == "set"
            ]
        )

        track = get_track_by_index(self._song, track_index)
        rack_index, rack = self._get_drum_rack(track, rack_device_index)
        operation_result = self._apply_drum_rack_operations(
            track, rack, rack_index, operations, browser_items
        )
        inspect_result = self._safe_inspect_drum_rack(track_index, rack_index)
        status = operation_result.get("status", "ok")
        if inspect_result.get("status") == "error":
            status = "error"

        return self._finalize_drum_rack_response(
            {
                "status": status,
                "action": "update_pads",
                "track_index": track_index,
                "rack_device_index": rack_index,
                "rack_name": rack.name,
                "operations": operation_result.get("operations", []),
                "rack": inspect_result.get("rack", {}),
                "inspect_error": inspect_result.get("error"),
            }
        )

    def _inspect_drum_rack(
        self,
        track_index: int,
        rack_device_index: Optional[int] = None,
        notes: Optional[List[int]] = None,
        include_empty: bool = False,
    ) -> Payload:
        track = get_track_by_index(self._song, track_index)
        rack_index, rack = self._get_drum_rack(track, rack_device_index)
        note_filter = None
        if notes is not None:
            if not isinstance(notes, list):
                raise ValueError("notes must be a list of MIDI note numbers")
            note_filter = {self._normalize_midi_note(note, "note") for note in notes}

        all_pads = list(rack.drum_pads)
        populated_pad_count = 0
        device_count = 0
        pads = []
        for pad_index, pad in enumerate(all_pads):
            note = self._pad_note(pad, pad_index)
            pad_info = self._serialize_drum_pad(pad, pad_index)
            pad_device_count = self._pad_device_count_from_info(pad_info)
            if pad_device_count > 0:
                populated_pad_count += 1
                device_count += pad_device_count
            if note_filter is not None and note not in note_filter:
                continue
            if not include_empty and not pad_info["chains"]:
                continue
            pads.append(pad_info)

        return self._finalize_drum_rack_response(
            {
                "status": "ok",
                "action": "inspect",
                "track_index": track_index,
                "rack_device_index": rack_index,
                "rack": {
                    "index": rack_index,
                    "name": rack.name,
                    "class_name": rack.class_name,
                    "type": self._get_device_type(rack),
                    "pad_count": len(all_pads),
                    "populated_pad_count": populated_pad_count,
                    "device_count": device_count,
                    "pads": pads,
                },
            }
        )

    def _safe_inspect_drum_rack(self, track_index: int, rack_device_index: int) -> Payload:
        try:
            return self._inspect_drum_rack(track_index, rack_device_index, None, False)
        except Exception as e:  # noqa: BLE001 - report inspection failures alongside any partial edits
            return {
                "status": "error",
                "error": str(e),
                "rack": {},
            }

    def _finalize_drum_rack_response(self, response: Payload) -> Payload:
        rack = response.get("rack", {}) if isinstance(response, dict) else {}
        populated_pad_count = int(rack.get("populated_pad_count", 0) or 0)
        device_count = int(rack.get("device_count", 0) or 0)
        if populated_pad_count <= 0 or device_count <= 0:
            response["status"] = "error"
            response.setdefault("error", "Drum Rack has no populated pads/devices.")
        return response

    def _apply_drum_rack_operations(
        self,
        track: LiveObject,
        rack: LiveObject,
        rack_index: int,
        operations: List[Payload],
        browser_items: Optional[Dict[str, LiveObject]] = None,
    ) -> Payload:
        results = []
        browser_items = browser_items or {}

        for operation_index, operation in enumerate(operations):
            try:
                if not isinstance(operation, dict):
                    raise ValueError("operation must be an object")
                operation_type = operation.get("type", "set")

                if operation_type == "set":
                    result = self._set_drum_rack_pad(
                        track, rack, rack_index, operation, browser_items
                    )
                elif operation_type == "clear":
                    result = self._clear_drum_rack_pad(rack, operation)
                elif operation_type == "copy":
                    result = self._copy_drum_rack_pad(rack, operation)
                else:
                    raise ValueError("Unknown operation type: {0}".format(operation_type))

                result["operation_index"] = operation_index
                result["type"] = operation_type
                result["status"] = "ok"
                results.append(result)
            except Exception as e:  # noqa: BLE001 - preserve the results of earlier operations on every failure
                error_result = {
                    "operation_index": operation_index,
                    "type": operation.get("type", "set")
                    if isinstance(operation, dict)
                    else "unknown",
                    "status": "error",
                    "error": str(e),
                }
                details = getattr(e, "drum_rack_operation_details", None)
                if isinstance(details, dict):
                    error_result.update(details)
                results.append(error_result)
                return {
                    "status": "partial" if operation_index > 0 else "error",
                    "operations": results,
                }

        return {
            "status": "ok",
            "operations": results,
        }

    def _set_drum_rack_pad(
        self,
        track: LiveObject,
        rack: LiveObject,
        rack_index: int,
        operation: Payload,
        browser_items: Optional[Dict[str, LiveObject]] = None,
    ) -> Payload:
        note = self._normalize_midi_note(operation.get("note"), "note")
        uri = operation.get("uri")
        if not uri:
            raise ValueError("set operation requires uri")
        mode = operation.get("mode", "replace")
        if mode not in ["replace", "append"]:
            raise ValueError("mode must be 'replace' or 'append'")

        self._assert_expected_drum_rack(track, rack, rack_index)
        devices_before = list(track.devices)
        pad_index, pad = self._get_drum_pad_by_note(rack, note)
        chains_before = self._serialize_pad_chains(pad)
        if mode == "replace":
            self._delete_all_pad_chains(pad)

        item = (browser_items or {}).get(uri)
        if item is None:
            item = self._get_loadable_browser_item(uri)
        try:
            load_method = self._load_item_into_pad_chain(
                track, rack, rack_index, pad, item, note, devices_before
            )
        except Exception as e:  # noqa: BLE001 - clean up attempted loads even on unexpected host errors
            if hasattr(self, "_evict_browser_uri_cache_entry"):
                self._evict_browser_uri_cache_entry(uri)
            self._raise_drum_rack_load_error(
                str(e), track, rack, rack_index, note, uri, devices_before
            )
        self._assert_expected_drum_rack(track, rack, rack_index, note, uri, devices_before)
        chains_after = self._serialize_pad_chains(pad)
        if not self._pad_has_any_devices(pad):
            self._raise_drum_rack_load_error(
                "Browser item loaded, but pad {0} has no devices after loading".format(note),
                track,
                rack,
                rack_index,
                note,
                uri,
                devices_before,
            )

        return {
            "note": note,
            "pad_index": pad_index,
            "uri": uri,
            "item_name": item.name if hasattr(item, "name") else "Unknown",
            "mode": mode,
            "load_method": load_method,
            "chains_before": chains_before,
            "chains_after": chains_after,
        }

    def _clear_drum_rack_pad(self, rack: LiveObject, operation: Payload) -> Payload:
        note = self._normalize_midi_note(operation.get("note"), "note")
        pad_index, pad = self._get_drum_pad_by_note(rack, note)
        chains_before = self._serialize_pad_chains(pad)
        self._delete_all_pad_chains(pad)
        chains_after = self._serialize_pad_chains(pad)
        return {
            "note": note,
            "pad_index": pad_index,
            "chains_before": chains_before,
            "chains_after": chains_after,
        }

    def _copy_drum_rack_pad(self, rack: LiveObject, operation: Payload) -> Payload:
        source_note = self._normalize_midi_note(operation.get("source_note"), "source_note")
        destination_note = self._normalize_midi_note(
            operation.get("destination_note"), "destination_note"
        )
        replace_destination = operation.get("replace_destination", True)
        source_index, source_pad = self._get_drum_pad_by_note(rack, source_note)
        destination_index, destination_pad = self._get_drum_pad_by_note(rack, destination_note)
        destination_before = self._serialize_pad_chains(destination_pad)

        if not hasattr(rack, "copy_pad"):
            raise RuntimeError("This Ableton Live version does not expose RackDevice.copy_pad")

        if replace_destination:
            self._delete_all_pad_chains(destination_pad)

        rack.copy_pad(source_index, destination_index)
        destination_after = self._serialize_pad_chains(destination_pad)

        return {
            "source_note": source_note,
            "source_pad_index": source_index,
            "destination_note": destination_note,
            "destination_pad_index": destination_index,
            "replace_destination": replace_destination,
            "source_chains": self._serialize_pad_chains(source_pad),
            "destination_before": destination_before,
            "destination_after": destination_after,
        }

    def _load_item_into_pad_chain(
        self,
        track: LiveObject,
        rack: LiveObject,
        rack_index: int,
        pad: LiveObject,
        item: LiveObject,
        note: int,
        devices_before: List[LiveObject],
    ) -> str:
        direct_error = None
        try:
            chain = self._insert_drum_chain(rack, note)
            self._select_drum_rack_context(track, rack, pad, chain)
            chain_devices_before = len(list(chain.devices)) if hasattr(chain, "devices") else 0
            self.application().browser.load_item(item)
            chain_devices_after = len(list(chain.devices)) if hasattr(chain, "devices") else 0
            if chain_devices_after > chain_devices_before:
                return "insert_chain"
            direct_error = "insert_chain path did not add a device to the new chain"
        except LIVE_API_ERRORS as e:
            direct_error = str(e)
        if self._top_level_device_state_changed(track, rack, rack_index, devices_before):
            raise RuntimeError("insert_chain error: {0}".format(direct_error))

        try:
            self._select_drum_rack_context(track, rack, pad, None)
            pad_devices_before = self._count_pad_devices(pad)
            self.application().browser.load_item(item)
            pad_devices_after = self._count_pad_devices(pad)
            if pad_devices_after > pad_devices_before:
                return "selected_pad"
            raise RuntimeError("selected pad path did not add a device to the pad")
        except Exception as e:
            raise RuntimeError(
                "Could not load browser item into Drum Rack pad. insert_chain error: {0}; selected_pad error: {1}".format(
                    direct_error, str(e)
                )
            ) from e

    def _top_level_device_state_changed(
        self, track: LiveObject, rack: LiveObject, rack_index: int, devices_before: List[LiveObject]
    ) -> bool:
        devices_after = list(track.devices)
        if len(devices_after) != len(devices_before):
            return True
        if rack_index < 0 or rack_index >= len(devices_after):
            return True
        return devices_after[rack_index] is not rack

    def _insert_drum_chain(self, rack: LiveObject, note: int) -> LiveObject:
        if not hasattr(rack, "insert_chain"):
            raise RuntimeError("This Ableton Live version does not expose RackDevice.insert_chain")

        chains_before = list(rack.chains) if hasattr(rack, "chains") else []
        inserted = rack.insert_chain(len(chains_before))
        chains_after = list(rack.chains) if hasattr(rack, "chains") else []
        chain = inserted
        if chain is None:
            new_chains = [chain for chain in chains_after if chain not in chains_before]
            if new_chains:
                chain = new_chains[-1]
            elif len(chains_after) > len(chains_before):
                chain = chains_after[-1]

        if chain is None:
            raise RuntimeError("RackDevice.insert_chain did not create a detectable chain")

        if hasattr(chain, "in_note"):
            chain.in_note = note
        if hasattr(chain, "out_note"):
            chain.out_note = note
        return chain

    def _select_drum_rack_context(
        self, track: LiveObject, rack: LiveObject, pad: LiveObject, chain: LiveObject
    ) -> None:
        self._song.view.selected_track = track
        app = self.application()
        try:
            if hasattr(app, "view"):
                app.view.show_view("Detail")
                app.view.show_view("Detail/DeviceChain")
        except LIVE_API_ERRORS:
            pass

        try:
            track.view.selected_device = rack
        except LIVE_API_ERRORS:
            pass

        if hasattr(rack, "view"):
            try:
                rack.view.selected_drum_pad = pad
            except LIVE_API_ERRORS:
                pass
            try:
                rack.view.is_showing_chain_devices = True
            except LIVE_API_ERRORS:
                pass
            if chain is not None:
                try:
                    rack.view.selected_chain = chain
                except LIVE_API_ERRORS:
                    pass

        try:
            track.view.device_insert_mode = 0
        except LIVE_API_ERRORS:
            pass

    def _validate_browser_uris(self, uris: Sequence[Optional[str]]) -> Dict[str, LiveObject]:
        browser_items = {}
        for uri in uris:
            if not uri:
                raise ValueError("browser URI is required")
            if uri not in browser_items:
                browser_items[uri] = self._get_loadable_browser_item(uri)
        return browser_items

    def _validate_drum_rack_operations(self, operations: List[Payload]) -> None:
        for operation in operations:
            if not isinstance(operation, dict):
                raise ValueError("operation must be an object")
            operation_type = operation.get("type", "set")
            if operation_type == "set":
                self._normalize_midi_note(operation.get("note"), "note")
                if not operation.get("uri"):
                    raise ValueError("set operation requires uri")
                if operation.get("mode", "replace") not in ["replace", "append"]:
                    raise ValueError("mode must be 'replace' or 'append'")
            elif operation_type == "clear":
                self._normalize_midi_note(operation.get("note"), "note")
            elif operation_type == "copy":
                self._normalize_midi_note(operation.get("source_note"), "source_note")
                self._normalize_midi_note(operation.get("destination_note"), "destination_note")
            else:
                raise ValueError("Unknown operation type: {0}".format(operation_type))

    def _get_loadable_browser_item(self, uri: str) -> LiveObject:
        return self._resolve_browser_item_by_uri(uri, require_loadable=True)

    def _find_loaded_drum_rack(
        self, track: LiveObject, devices_before_count: int
    ) -> Tuple[int, LiveObject]:
        for index in range(len(track.devices) - 1, -1, -1):
            device = track.devices[index]
            if self._is_drum_rack_device(device):
                if index >= devices_before_count or devices_before_count == 0:
                    return index, device
        return self._get_drum_rack(track, None)

    def _get_drum_rack(
        self, track: LiveObject, rack_device_index: Optional[Union[str, int]] = None
    ) -> Tuple[int, LiveObject]:
        if rack_device_index is not None:
            rack_device_index = int(rack_device_index)
            if rack_device_index < 0 or rack_device_index >= len(track.devices):
                raise IndexError("rack_device_index out of range")
            rack = track.devices[rack_device_index]
            if not self._is_drum_rack_device(rack):
                raise ValueError("Device at index {0} is not a Drum Rack".format(rack_device_index))
            return rack_device_index, rack

        for index, device in enumerate(track.devices):
            if self._is_drum_rack_device(device):
                return index, device
        raise ValueError("No Drum Rack found on track '{0}'".format(track.name))

    def _assert_expected_drum_rack(
        self,
        track: LiveObject,
        rack: LiveObject,
        rack_index: int,
        note: Optional[int] = None,
        uri: Optional[str] = None,
        devices_before: Optional[List[LiveObject]] = None,
    ) -> None:
        if rack_index < 0 or rack_index >= len(track.devices):
            self._raise_drum_rack_load_error(
                "Expected Drum Rack at index {0}, but the track has {1} devices".format(
                    rack_index, len(track.devices)
                ),
                track,
                rack,
                rack_index,
                note,
                uri,
                devices_before or list(track.devices),
            )
        current = track.devices[rack_index]
        if current is not rack or not self._is_drum_rack_device(current):
            self._raise_drum_rack_load_error(
                "Expected Drum Rack at index {0}, but found '{1}'".format(
                    rack_index,
                    current.name if hasattr(current, "name") else "Unknown",
                ),
                track,
                rack,
                rack_index,
                note,
                uri,
                devices_before or list(track.devices),
            )

    def _raise_drum_rack_load_error(
        self,
        message: str,
        track: LiveObject,
        rack: LiveObject,
        rack_index: int,
        note: Optional[int],
        uri: Optional[str],
        devices_before: List[LiveObject],
    ) -> NoReturn:
        details = self._top_level_side_effect_details(track, rack, rack_index, devices_before)
        if details.get("top_level_side_effect"):
            message = (
                message
                + "; browser item appears to have loaded as a top-level device instead of into Drum Rack pad"
            )
        error = DrumRackLoadError(message)
        details.update(
            {
                "note": note,
                "uri": uri,
                "rack_device_index": rack_index,
            }
        )
        error.drum_rack_operation_details = details
        raise error

    def _top_level_side_effect_details(
        self, track: LiveObject, rack: LiveObject, rack_index: int, devices_before: List[LiveObject]
    ) -> Payload:
        devices_after = list(track.devices)
        rack_still_expected = (
            rack_index >= 0
            and rack_index < len(devices_after)
            and devices_after[rack_index] is rack
            and self._is_drum_rack_device(devices_after[rack_index])
        )
        appended_devices: List[LiveObject] = []
        if (
            len(devices_after) > len(devices_before)
            and devices_after[: len(devices_before)] == devices_before
        ):
            appended_devices = devices_after[len(devices_before) :]

        deleted: List[str] = []
        details: Payload = {
            "top_level_side_effect": (not rack_still_expected) or bool(appended_devices),
            "rack_still_expected": rack_still_expected,
            "devices_before": self._device_names(devices_before),
            "devices_after": self._device_names(devices_after),
            "new_top_level_devices": self._device_names(appended_devices),
            "cleanup_attempted": False,
            "cleanup_deleted": deleted,
        }

        if appended_devices:
            cleanup = self._cleanup_appended_top_level_devices(track, appended_devices)
            details.update(cleanup)
            details["devices_after_cleanup"] = self._device_names(list(track.devices))
        return details

    def _cleanup_appended_top_level_devices(
        self, track: LiveObject, devices: List[LiveObject]
    ) -> Payload:
        deleted: List[str] = []
        cleanup: Payload = {
            "cleanup_attempted": True,
            "cleanup_deleted": deleted,
        }
        if not hasattr(track, "delete_device"):
            cleanup["cleanup_error"] = "Track does not expose delete_device"
            return cleanup
        errors = []
        for device in devices:
            try:
                track.delete_device(device)
                cleanup["cleanup_deleted"].append(
                    device.name if hasattr(device, "name") else "Unknown"
                )
            except LIVE_API_ERRORS as e:
                errors.append(str(e))
        if errors:
            cleanup["cleanup_error"] = "; ".join(errors)
        return cleanup

    def _device_names(self, devices: List[LiveObject]) -> List[str]:
        return [device.name if hasattr(device, "name") else "Unknown" for device in devices]

    def _is_drum_rack_device(self, device: LiveObject) -> bool:
        return getattr(device, "class_name", "") == "DrumGroupDevice" or (
            hasattr(device, "can_have_drum_pads") and device.can_have_drum_pads
        )

    def _get_drum_pad_by_note(self, rack: LiveObject, note: int) -> Tuple[int, LiveObject]:
        for pad_index, pad in enumerate(list(rack.drum_pads)):
            if self._pad_note(pad, pad_index) == note:
                return pad_index, pad
        raise ValueError("No Drum Rack pad found for MIDI note {0}".format(note))

    def _pad_note(self, pad: LiveObject, pad_index: int) -> int:
        if hasattr(pad, "note"):
            return int(pad.note)
        return pad_index

    def _normalize_midi_note(self, value: Optional[Union[str, float]], field_name: str) -> int:
        if value is None:
            raise ValueError("{0} is required".format(field_name))
        note = int(value)
        if note < 0 or note > 127:
            raise ValueError("{0} must be between 0 and 127".format(field_name))
        return note

    def _delete_all_pad_chains(self, pad: LiveObject) -> None:
        if not hasattr(pad, "delete_all_chains"):
            raise RuntimeError(
                "This Ableton Live version does not expose DrumPad.delete_all_chains"
            )
        pad.delete_all_chains()

    def _pad_has_any_devices(self, pad: LiveObject) -> bool:
        return self._count_pad_devices(pad) > 0

    def _count_pad_devices(self, pad: LiveObject) -> int:
        count = 0
        if not hasattr(pad, "chains"):
            return count
        for chain in list(pad.chains):
            if hasattr(chain, "devices"):
                count += len(list(chain.devices))
        return count

    def _pad_device_count_from_info(self, pad_info: Payload) -> int:
        count = 0
        for chain in pad_info.get("chains", []):
            count += len(chain.get("devices", []))
        return count

    def _serialize_drum_pad(self, pad: LiveObject, pad_index: int) -> Payload:
        return {
            "pad_index": pad_index,
            "note": self._pad_note(pad, pad_index),
            "name": pad.name if hasattr(pad, "name") else "",
            "mute": bool(pad.mute) if hasattr(pad, "mute") else False,
            "solo": bool(pad.solo) if hasattr(pad, "solo") else False,
            "chains": self._serialize_pad_chains(pad),
        }

    def _serialize_pad_chains(self, pad: LiveObject) -> List[Payload]:
        chains = []
        if not hasattr(pad, "chains"):
            return chains
        for chain_index, chain in enumerate(list(pad.chains)):
            chains.append(self._serialize_chain(chain, chain_index))
        return chains

    def _serialize_chain(self, chain: LiveObject, chain_index: int) -> Payload:
        devices = []
        if hasattr(chain, "devices"):
            for device_index, device in enumerate(list(chain.devices)):
                devices.append(
                    {
                        "index": device_index,
                        "name": device.name,
                        "class_name": device.class_name,
                        "type": self._get_device_type(device),
                    }
                )

        result = {
            "index": chain_index,
            "name": chain.name if hasattr(chain, "name") else "",
            "devices": devices,
        }
        for attr in ["in_note", "out_note", "choke_group"]:
            if hasattr(chain, attr):
                try:
                    result[attr] = getattr(chain, attr)
                except LIVE_API_ERRORS:
                    pass
        return result
