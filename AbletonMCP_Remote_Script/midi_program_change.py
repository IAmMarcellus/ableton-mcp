# MIDI Program Change bridge functionality for AbletonMCP Remote Script

import json
import socket
import time
from typing import Iterator, List, Optional, Tuple, Union

from .host import LIVE_API_ERRORS, BrowserClient, LiveObject, Payload
from .utils import get_track_by_index

PROGRAM_CHANGE_HELPER_DEVICE_NAME = "AbletonMCP Program Change"
PROGRAM_CHANGE_HELPER_FILE_STEM = "AbletonMCP_ProgramChange"
PROGRAM_CHANGE_HELPER_BROWSER_URI = "query:UserLibrary#Presets:MIDI%20Effects:Max%20MIDI%20Effect:AbletonMCP:AbletonMCP_ProgramChange.amxd"
DEFAULT_PROGRAM_CHANGE_HELPER_PORT = 9879


class MidiProgramChangeMixin(BrowserClient):
    """Mixin for controlling a Max for Live MIDI Program Change helper."""

    def _is_program_change_helper_name(self, name: str) -> bool:
        normalized = (name or "").lower().replace("_", " ").replace("-", " ")
        return (
            PROGRAM_CHANGE_HELPER_DEVICE_NAME.lower() in normalized
            or PROGRAM_CHANGE_HELPER_FILE_STEM.lower() in (name or "").lower()
        )

    def _iter_program_change_devices(self) -> Iterator[Tuple[str, LiveObject, int, LiveObject]]:
        tracks = [("track", track) for track in self._song.tracks]
        for track_type, track in tracks:
            for device_index, device in enumerate(track.devices):
                device_name = getattr(device, "name", "")
                if self._is_program_change_helper_name(device_name):
                    yield track_type, track, device_index, device

    def _find_program_change_devices(self) -> List[Payload]:
        devices = []
        for track_type, track, device_index, device in self._iter_program_change_devices():
            devices.append(
                {
                    "track_type": track_type,
                    "track_name": track.name,
                    "device_index": device_index,
                    "device_name": getattr(device, "name", ""),
                    "class_name": getattr(device, "class_name", ""),
                }
            )
        return devices

    def _find_program_change_device_on_track(
        self, track: LiveObject
    ) -> Tuple[Optional[int], LiveObject]:
        for device_index, device in enumerate(track.devices):
            if self._is_program_change_helper_name(getattr(device, "name", "")):
                return device_index, device
        return None, None

    def _delete_program_change_helper(
        self, track: LiveObject, device_index: int, device: LiveObject
    ) -> None:
        errors = []
        for device_ref in [device, device_index]:
            try:
                track.delete_device(device_ref)
                return
            except LIVE_API_ERRORS as e:
                errors.append(str(e))
        raise RuntimeError("Could not delete existing Program Change helper: " + "; ".join(errors))

    def _remove_program_change_helpers_on_track(self, track: LiveObject) -> List[str]:
        removed = []
        helpers = []
        for device_index, device in enumerate(track.devices):
            if self._is_program_change_helper_name(getattr(device, "name", "")):
                helpers.append((device_index, device))
        for device_index, device in reversed(helpers):
            device_name = getattr(device, "name", PROGRAM_CHANGE_HELPER_DEVICE_NAME)
            self._delete_program_change_helper(track, device_index, device)
            removed.append(device_name)
        if removed:
            time.sleep(0.5)
        return removed

    def _find_program_change_device_before(
        self, track: LiveObject, target_device_index: int
    ) -> Tuple[Optional[int], LiveObject]:
        for device_index, device in enumerate(track.devices):
            if device_index >= target_device_index:
                break
            if self._is_program_change_helper_name(getattr(device, "name", "")):
                return device_index, device
        return None, None

    def _find_device_index(self, track: LiveObject, target_device: LiveObject) -> Optional[int]:
        for device_index, device in enumerate(track.devices):
            if device is target_device:
                return device_index
        return None

    def _find_matching_device_index(
        self,
        track: LiveObject,
        target_name: str,
        target_class_name: str,
        exclude_helpers: bool = True,
    ) -> Optional[int]:
        for device_index, device in enumerate(track.devices):
            device_name = getattr(device, "name", "")
            if exclude_helpers and self._is_program_change_helper_name(device_name):
                continue
            if (
                device_name == target_name
                and getattr(device, "class_name", "") == target_class_name
            ):
                return device_index
        return None

    def _program_change_device_info(
        self, device_index: Optional[int], device: LiveObject
    ) -> Optional[Payload]:
        if device is None:
            return None
        return {
            "device_index": device_index,
            "device_name": getattr(device, "name", ""),
            "class_name": getattr(device, "class_name", ""),
        }

    def _find_program_change_browser_item(
        self, browser_or_item: LiveObject, max_depth: int = 12, current_depth: int = 0
    ) -> LiveObject:
        try:
            if current_depth > max_depth:
                return None

            item_name = getattr(browser_or_item, "name", "")
            if (
                item_name
                and self._is_program_change_helper_name(item_name)
                and getattr(browser_or_item, "is_loadable", False)
            ):
                return browser_or_item

            if hasattr(browser_or_item, "children") and browser_or_item.children:
                for child in browser_or_item.children:
                    result = self._find_program_change_browser_item(
                        child, max_depth, current_depth + 1
                    )
                    if result:
                        return result

            for attr in ["midi_effects", "places", "user_library", "packs"]:
                if hasattr(browser_or_item, attr):
                    result = self._find_program_change_browser_item(
                        getattr(browser_or_item, attr),
                        max_depth,
                        current_depth + 1,
                    )
                    if result:
                        return result
        except LIVE_API_ERRORS as e:
            self.log_message("Error searching Program Change helper by name: " + str(e))
        return None

    def _send_program_change_helper_command(
        self,
        payload: Payload,
        helper_port: Union[str, int] = DEFAULT_PROGRAM_CHANGE_HELPER_PORT,
        timeout: float = 1.0,
    ) -> Payload:
        request_sock = None
        reply_sock = None
        try:
            reply_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            reply_sock.bind(("127.0.0.1", 0))
            reply_sock.settimeout(timeout)
            reply_host, reply_port = reply_sock.getsockname()

            payload = dict(payload)
            payload["reply_host"] = reply_host
            payload["reply_port"] = reply_port

            request_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            request_sock.sendto(
                json.dumps(payload).encode("utf-8"),
                ("127.0.0.1", int(helper_port)),
            )

            data, _addr = reply_sock.recvfrom(8192)
            response = json.loads(data.decode("utf-8"))
            if not isinstance(response, dict):
                raise ValueError("Expected a JSON object from the helper")
            if response.get("status") == "error":
                raise RuntimeError(
                    response.get("message", "Program Change helper returned an error")
                )
            return response
        except Exception as e:
            raise RuntimeError(
                "Program Change helper did not respond on port {0}: {1}".format(helper_port, str(e))
            ) from e
        finally:
            try:
                if request_sock:
                    request_sock.close()
            except OSError:
                pass
            try:
                if reply_sock:
                    reply_sock.close()
            except OSError:
                pass

    def _send_program_change_helper_status(
        self,
        helper_port: Union[str, int] = DEFAULT_PROGRAM_CHANGE_HELPER_PORT,
        timeout: float = 1.0,
        attempts: Union[str, int] = 1,
        retry_delay: float = 0.25,
    ) -> Payload:
        attempts = max(1, int(attempts))
        last_error = None
        for attempt_index in range(attempts):
            try:
                return self._send_program_change_helper_command(
                    {"action": "status"},
                    helper_port=helper_port,
                    timeout=timeout,
                )
            except RuntimeError as e:
                last_error = str(e)
                if attempt_index < attempts - 1:
                    time.sleep(retry_delay)
        raise RuntimeError(last_error or "Program Change helper did not respond")

    def _validate_program_change_value(
        self,
        value: Optional[Union[str, int]],
        name: str,
        required: bool = False,
        minimum: int = 1,
        maximum: int = 128,
    ) -> Optional[int]:
        if value is None:
            if required:
                raise ValueError("{0} is required".format(name))
            return None
        if isinstance(value, bool):
            raise ValueError(
                "{0} must be an integer from {1} to {2}, or null to disable it".format(
                    name, minimum, maximum
                )
            )
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            raise ValueError(
                "{0} must be an integer from {1} to {2}, or null to disable it".format(
                    name, minimum, maximum
                )
            ) from None
        if parsed < minimum or parsed > maximum:
            raise ValueError(
                "{0} must be an integer from {1} to {2}, or null to disable it".format(
                    name, minimum, maximum
                )
            )
        return parsed

    def _load_program_change_helper(
        self, track: LiveObject, target_device: LiveObject
    ) -> Optional[str]:
        app = self.application()
        item = self._find_program_change_browser_item(app.browser)
        if not item:
            return "Could not find AbletonMCP Program Change in Live's browser"

        self._song.view.selected_track = track
        try:
            self._song.view.selected_device = target_device
        except LIVE_API_ERRORS:
            pass
        app.browser.load_item(item)
        time.sleep(0.2)
        _, loaded = self._find_program_change_device_on_track(track)
        if loaded is not None:
            return None

        try:
            track_index = list(self._song.tracks).index(track)
            self._load_browser_item(track_index, PROGRAM_CHANGE_HELPER_BROWSER_URI)
            time.sleep(0.2)
            _, loaded = self._find_program_change_device_on_track(track)
            if loaded is not None:
                return None
        except LIVE_API_ERRORS as uri_error:
            return "Could not load AbletonMCP Program Change helper from URI: " + str(uri_error)

        return "Attempted to load AbletonMCP Program Change helper, but it was not found on the target track afterward"

    def _midi_program_change_setup_required(
        self,
        track_index: int,
        target_device_index: int,
        message: str,
        warnings: Optional[List[str]] = None,
    ) -> Payload:
        return {
            "status": "setup_required",
            "track_index": track_index,
            "target_device_index": target_device_index,
            "helper_device_name": PROGRAM_CHANGE_HELPER_DEVICE_NAME,
            "helper_port": DEFAULT_PROGRAM_CHANGE_HELPER_PORT,
            "message": message,
            "warnings": warnings or [],
            "helper_devices": self._find_program_change_devices(),
        }

    def _midi_program_change_status(self, params: Optional[Payload] = None) -> Payload:
        params = params or {}
        helper_port = params.get("helper_port", DEFAULT_PROGRAM_CHANGE_HELPER_PORT)
        helper_response = None
        helper_error = None
        try:
            helper_response = self._send_program_change_helper_status(
                helper_port=helper_port,
                timeout=float(params.get("helper_timeout", 0.5)),
                attempts=int(params.get("helper_status_attempts", 1)),
                retry_delay=float(params.get("helper_retry_delay", 0.25)),
            )
        except (RuntimeError, TypeError, ValueError, OverflowError) as e:
            helper_error = str(e)

        devices = self._find_program_change_devices()
        return {
            "status": "ok" if devices and helper_response else "setup_required",
            "helper_device_name": PROGRAM_CHANGE_HELPER_DEVICE_NAME,
            "helper_port": helper_port,
            "helper_devices": devices,
            "helper_response": helper_response,
            "helper_error": helper_error,
        }

    def _reload_bridge_target(
        self,
        track: LiveObject,
        target_device: LiveObject,
        target_device_index: int,
        warnings: List[str],
    ) -> int:
        # Deleting a helper can invalidate the target proxy too. Preserve the
        # identity fields before touching the device list.
        target_name = getattr(target_device, "name", "")
        target_class_name = getattr(target_device, "class_name", "")
        removed = self._remove_program_change_helpers_on_track(track)
        if not removed:
            return target_device_index
        warnings.append(
            "Reloaded Program Change helper; removed existing helper(s): " + ", ".join(removed)
        )
        current_index = self._find_device_index(track, target_device)
        if current_index is None:
            current_index = self._find_matching_device_index(track, target_name, target_class_name)
        if current_index is None:
            raise RuntimeError(
                "Target device was not found after reloading the Program Change helper"
            )
        return current_index

    def _ensure_midi_program_change_bridge(self, params: Payload) -> Payload:
        warnings = []
        track_index = int(params.get("track_index", 0))
        target_device_index = int(params.get("target_device_index", params.get("device_index", -1)))
        helper_port = params.get("helper_port", DEFAULT_PROGRAM_CHANGE_HELPER_PORT)
        load_if_missing = bool(params.get("load_if_missing", True))
        force_reload = bool(params.get("force_reload", params.get("reload_helper", False)))
        loaded_helper = False

        track = get_track_by_index(self._song, track_index)
        if target_device_index < 0 or target_device_index >= len(track.devices):
            raise IndexError("target_device_index is out of range")

        target_device = track.devices[target_device_index]
        target_name = getattr(target_device, "name", "")
        target_class_name = getattr(target_device, "class_name", "")

        if force_reload:
            target_device_index = self._reload_bridge_target(
                track, target_device, target_device_index, warnings
            )
            target_device = track.devices[target_device_index]

        bridge_index, bridge_device = self._find_program_change_device_before(
            track, target_device_index
        )

        if bridge_device is None and load_if_missing:
            load_error = self._load_program_change_helper(track, target_device)
            loaded_helper = not load_error
            if load_error:
                warnings.append(load_error)
            target_device_index = self._updated_target_index(
                track, target_device, target_name, target_class_name, target_device_index
            )
            target_device = track.devices[target_device_index]
            bridge_index, bridge_device = self._find_program_change_device_before(
                track, target_device_index
            )

        if bridge_device is None:
            _, any_bridge = self._find_program_change_device_on_track(track)
            message = (
                "AbletonMCP Program Change helper is loaded, but not before the target device."
                if any_bridge is not None
                else "AbletonMCP Program Change helper must be loaded before the target Serum device. "
                "Install it with `ableton-mcp install`, then load it as a MIDI Effect before Serum."
            )
            return self._midi_program_change_setup_required(
                track_index,
                target_device_index,
                message,
                warnings,
            )

        if loaded_helper:
            result = self._midi_program_change_setup_required(
                track_index,
                target_device_index,
                "AbletonMCP Program Change helper is loaded before the target device and is initializing. Retry the command.",
                warnings,
            )
            result.update(
                {
                    "track_name": track.name,
                    "target_device": self._program_change_device_info(
                        target_device_index, target_device
                    ),
                    "bridge_device_index": bridge_index,
                    "bridge_device": self._program_change_device_info(bridge_index, bridge_device),
                    "helper_ready": False,
                }
            )
            return result

        try:
            helper_response = self._send_program_change_helper_status(
                helper_port=helper_port,
                timeout=float(params.get("helper_timeout", 1.0)),
                attempts=int(params.get("helper_status_attempts", 1)),
                retry_delay=float(params.get("helper_retry_delay", 0.25)),
            )
        except (RuntimeError, TypeError, ValueError, OverflowError) as e:
            return self._midi_program_change_setup_required(
                track_index,
                target_device_index,
                "AbletonMCP Program Change helper is loaded before the target device, but it did not respond.",
                warnings + [str(e)],
            )

        return {
            "status": "ok",
            "track_index": track_index,
            "track_name": track.name,
            "target_device_index": target_device_index,
            "target_device": self._program_change_device_info(target_device_index, target_device),
            "bridge_device_index": bridge_index,
            "bridge_device": self._program_change_device_info(bridge_index, bridge_device),
            "helper_port": helper_port,
            "helper_response": helper_response,
            "warnings": warnings,
        }

    def _send_midi_program_change(self, params: Payload) -> Payload:
        program = self._validate_program_change_value(
            params.get("program"), "program", required=True
        )
        bank = self._validate_program_change_value(params.get("bank"), "bank")
        sub_bank = self._validate_program_change_value(params.get("sub_bank"), "sub_bank")
        channel = self._validate_program_change_value(
            params.get("channel", 1),
            "channel",
            required=True,
            minimum=1,
            maximum=16,
        )
        helper_port = params.get("helper_port", DEFAULT_PROGRAM_CHANGE_HELPER_PORT)

        bridge = self._ensure_midi_program_change_bridge(params)
        if bridge.get("status") != "ok":
            bridge["requested_program_change"] = {
                "bank": bank,
                "sub_bank": sub_bank,
                "program": program,
                "channel": channel,
            }
            return bridge

        helper_response = self._send_program_change_helper_command(
            {
                "action": "send",
                "bank": bank,
                "sub_bank": sub_bank,
                "program": program,
                "channel": channel,
            },
            helper_port=helper_port,
            timeout=float(params.get("helper_timeout", 1.0)),
        )
        bridge.update(
            {
                "status": "sent",
                "requested_program_change": {
                    "bank": bank,
                    "sub_bank": sub_bank,
                    "program": program,
                    "channel": channel,
                },
                "helper_response": helper_response,
            }
        )
        return bridge

    def _updated_target_index(
        self,
        track: LiveObject,
        target_device: LiveObject,
        target_name: str,
        target_class_name: str,
        fallback: int,
    ) -> int:
        index = self._find_device_index(track, target_device)
        if index is None:
            index = self._find_matching_device_index(track, target_name, target_class_name)
        return fallback if index is None else index
