# Audio capture functionality for AbletonMCP Remote Script

import os
import traceback
from typing import Dict, Generator, Iterator, List, Optional, Tuple, Union

from .browser import BrowserSearchExhausted, find_helper_item, helper_search_budget
from .host import LIVE_API_ERRORS, LiveHost, LiveObject, Payload
from .max_helpers import exchange, port_number
from .production_core import Steps, same
from .utils import get_track_by_index, validate_index

HELPER_DEVICE_NAME = "AbletonMCP Audio Capture"
HELPER_DEVICE_FILE_STEM = "AbletonMCP_AudioCapture"
DEFAULT_HELPER_PORT = 9878


class AudioCaptureMixin(LiveHost):
    """Mixin class containing rendered-audio capture helpers."""

    def _get_audio_capture_states(self) -> Dict[str, Payload]:
        if not hasattr(self, "_audio_capture_states"):
            self._audio_capture_states = {}
        return self._audio_capture_states

    def _is_audio_capture_helper_name(self, name: str) -> bool:
        normalized = (name or "").lower().replace("_", " ").replace("-", " ")
        return (
            HELPER_DEVICE_NAME.lower() in normalized
            or HELPER_DEVICE_FILE_STEM.lower() in (name or "").lower()
        )

    def _iter_audio_capture_devices(self) -> Iterator[Tuple[str, LiveObject, int, LiveObject]]:
        tracks = (
            [("track", track) for track in self._song.tracks]
            + [("return", track) for track in self._song.return_tracks]
            + [("master", self._song.master_track)]
        )
        for track_type, track in tracks:
            for device_index, device in enumerate(track.devices):
                device_name = getattr(device, "name", "")
                if self._is_audio_capture_helper_name(device_name):
                    yield track_type, track, device_index, device

    def _find_audio_capture_devices(self) -> List[Payload]:
        devices = []
        for track_type, track, device_index, device in self._iter_audio_capture_devices():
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

    def _find_audio_capture_device_on_track(self, track: LiveObject) -> LiveObject:
        for device in track.devices:
            device_name = getattr(device, "name", "")
            if self._is_audio_capture_helper_name(device_name):
                return device
        return None

    def _delete_audio_capture_device(
        self, track: LiveObject, device_index: int, device: LiveObject
    ) -> None:
        errors = []
        for device_ref in [device, device_index]:
            try:
                track.delete_device(device_ref)
                return
            except LIVE_API_ERRORS as e:
                errors.append(str(e))
        raise RuntimeError("Could not delete existing audio capture helper: " + "; ".join(errors))

    def _remove_audio_capture_helpers(self) -> List[str]:
        removed = []
        helpers = list(self._iter_audio_capture_devices())
        for _track_type, track, device_index, device in reversed(helpers):
            device_name = getattr(device, "name", HELPER_DEVICE_NAME)
            self._delete_audio_capture_device(track, device_index, device)
            removed.append("{0} on {1}".format(device_name, track.name))
        return removed

    def _verify_capture_destination(self, track: LiveObject, before: list[LiveObject]) -> None:
        if not same(self._song.master_track, track) and not any(
            same(t, track) for t in self._song.tracks
        ):
            raise ValueError("Capture target changed during lookup")
        after = [device for _, _, _, device in self._iter_audio_capture_devices()]
        if len(before) != len(after) or any(
            not same(a, b) for a, b in zip(before, after, strict=True)
        ):
            raise ValueError("Capture helpers changed during lookup")

    def _ensure_audio_capture_helper(
        self,
        track: LiveObject,
        helper_port: Union[str, int] = DEFAULT_HELPER_PORT,
        relocate: bool = True,
        load_if_missing: bool = True,
    ) -> Generator[None, None, Tuple[LiveObject, List[str]]]:
        existing = self._find_audio_capture_device_on_track(track)
        warnings = []
        if existing:
            all_helpers = self._find_audio_capture_devices()
            if len(all_helpers) > 1:
                raise RuntimeError(
                    "Multiple AbletonMCP Audio Capture helpers are loaded. "
                    "Use only one helper device at a time because the v1 helper listens on a single UDP port."
                )
            return existing, warnings

        all_helpers = [device for _, _, _, device in self._iter_audio_capture_devices()]
        if all_helpers and not relocate:
            raise RuntimeError(
                "AbletonMCP Audio Capture helper is loaded on a different track. "
                "Move the helper to the target track/master for this capture, or remove the other helper first."
            )

        if not load_if_missing:
            raise RuntimeError(
                "AbletonMCP Audio Capture helper is not loaded on the target track. "
                "Run prepare_audio_capture and wait for audio_capture_status before starting capture."
            )

        try:
            app = self.application()
            item = yield from find_helper_item(
                app.browser,
                self._is_audio_capture_helper_name,
                category="audio_effects",
                budget=helper_search_budget(),
                log=self.log_message,
            )
            if item:
                self._verify_capture_destination(track, all_helpers)
                # Both devices listen on the same port. Locate a replacement first.
                if all_helpers:
                    removed = self._remove_audio_capture_helpers()
                    warnings.append(
                        "Moved audio capture helper to {0}; removed existing helper from {1}".format(
                            track.name, ", ".join(removed)
                        )
                    )
                self._song.view.selected_track = track
                app.browser.load_item(item)
                yield None
                loaded = self._find_audio_capture_device_on_track(track)
                if loaded:
                    return loaded, warnings
                warnings.append(
                    "Attempted to load helper from browser, but it was not found on the target track afterward"
                )
            else:
                warnings.append("Could not find AbletonMCP Audio Capture in Live's browser")
        except BrowserSearchExhausted:
            raise
        except LIVE_API_ERRORS as e:
            warnings.append("Helper auto-load failed: " + str(e))

        raise RuntimeError(
            "AbletonMCP Audio Capture helper is not loaded on the target track. "
            "Install it with `ableton-mcp install`, then load the helper device on the Master or target track. "
            + "; ".join(warnings)
        )

    def _send_audio_capture_helper_command(
        self,
        payload: Payload,
        helper_port: Union[str, int] = DEFAULT_HELPER_PORT,
        timeout: float = 1.0,
    ) -> Steps:
        return exchange("Audio capture", payload, helper_port, timeout)

    def _get_audio_capture_duration_beats(
        self, scope: str, track: LiveObject, clip_index: int, duration_beats: Optional[float]
    ) -> float:
        if duration_beats is not None:
            return float(duration_beats)

        if scope == "session_clip":
            return float(track.clip_slots[clip_index].clip.length)

        if getattr(self._song, "loop", False) and float(self._song.loop_length) > 0:
            return float(self._song.loop_length)

        song_length = float(getattr(self._song, "song_length", 16.0) or 16.0)
        return min(song_length, 16.0)

    def _get_audio_capture_context(self, params: Payload) -> Payload:
        scope = params.get("scope", "master")
        record_scope = params.get("record_scope", "master")

        if scope not in ["master", "session_clip"]:
            raise ValueError("scope must be master or session_clip")
        if record_scope not in ["master", "track"]:
            raise ValueError("record_scope must be master or track")
        if scope == "master" and record_scope != "master":
            raise ValueError("capture_master only supports record_scope master")

        if scope == "master":
            return {
                "scope": scope,
                "record_scope": record_scope,
                "trigger_track": None,
                "capture_track": self._song.master_track,
                "track_index": None,
                "clip_index": None,
            }

        # Validate the slot before loading or starting a helper, even when an
        # explicit duration means we never need to read the clip length.
        track_index = params.get("track_index", 0)
        clip_index = params.get("clip_index", 0)
        trigger_track = get_track_by_index(self._song, track_index)
        validate_index(clip_index, "Clip index")
        if clip_index >= len(trigger_track.clip_slots):
            raise IndexError("Clip index out of range")
        if not trigger_track.clip_slots[clip_index].has_clip:
            raise RuntimeError("No clip found at the requested track/clip slot")
        capture_track = self._song.master_track if record_scope == "master" else trigger_track
        return {
            "scope": scope,
            "record_scope": record_scope,
            "trigger_track": trigger_track,
            "capture_track": capture_track,
            "track_index": track_index,
            "clip_index": clip_index,
        }

    def _audio_capture_status(self, params: Optional[Payload] = None) -> Steps:
        params = params or {}
        devices = self._find_audio_capture_devices()
        helper_port = port_number(params.get("helper_port", DEFAULT_HELPER_PORT))
        helper_response = None
        helper_error = None

        if len(devices) > 1:
            helper_error = "Multiple helpers are loaded; v1 supports one helper device at a time"
        elif devices:
            try:
                helper_response = yield from self._send_audio_capture_helper_command(
                    {"action": "status"},
                    helper_port=helper_port,
                    timeout=1.0,
                )
            except RuntimeError as e:
                helper_error = str(e)

        return {
            "status": "ok" if devices and helper_response else "setup_required",
            "helper_port": helper_port,
            "helper_device_name": HELPER_DEVICE_NAME,
            "helper_devices": devices,
            "helper_response": helper_response,
            "helper_error": helper_error,
        }

    def _prepare_audio_capture(self, params: Payload) -> Steps:
        helper_port = port_number(params.get("helper_port", DEFAULT_HELPER_PORT))
        context = self._get_audio_capture_context(params)
        helper_device, warnings = yield from self._ensure_audio_capture_helper(
            context["capture_track"],
            helper_port=helper_port,
        )

        return {
            "status": "ok",
            "scope": context["scope"],
            "record_scope": context["record_scope"],
            "track_index": context["track_index"],
            "clip_index": context["clip_index"],
            "helper": {
                "device_name": getattr(helper_device, "name", HELPER_DEVICE_NAME),
                "track_name": getattr(context["capture_track"], "name", ""),
                "port": helper_port,
            },
            "helper_devices": self._find_audio_capture_devices(),
            "warnings": warnings,
        }

    def _capture_duration(self, context: Payload, params: Payload) -> Tuple[float, float]:
        duration_beats = self._get_audio_capture_duration_beats(
            context["scope"],
            context["trigger_track"]
            if context["scope"] == "session_clip"
            else context["capture_track"],
            context["clip_index"],
            params.get("duration_beats"),
        )
        duration_seconds = (60.0 / float(self._song.tempo)) * duration_beats
        if duration_seconds <= 0:
            raise ValueError("Capture duration must be positive")
        if duration_seconds > float(params.get("max_duration_seconds", 120.0)):
            raise ValueError("Capture duration exceeds max_duration_seconds")
        return duration_beats, duration_seconds

    def _begin_capture_playback(
        self, context: Payload, previous_state: Payload, *, capture_id: str, helper_port: int
    ) -> Generator[None, None, None]:
        try:
            if not same(
                self._find_audio_capture_device_on_track(context["capture_track"]),
                context["helper_device"],
            ):
                raise ValueError("Capture helper changed while awaiting acknowledgement")
            if context["scope"] == "session_clip":
                track = get_track_by_index(self._song, context["track_index"])
                slot = track.clip_slots[context["clip_index"]]
                if (
                    not same(track, context["trigger_track"])
                    or not slot.has_clip
                    or not same(slot.clip, context["trigger_clip"])
                ):
                    raise ValueError("Capture target changed while awaiting acknowledgement")
                previous_state["clip_was_playing"] = slot.clip.is_playing
                slot.fire()
            elif not self._song.is_playing:
                self._song.start_playing()
        except Exception:
            # The helper has started but playback failed. Stop this capture only.
            try:
                yield from self._send_audio_capture_helper_command(
                    {"action": "stop", "capture_id": capture_id},
                    helper_port=helper_port,
                    timeout=0.5,
                )
            except RuntimeError:
                pass
            raise

    def _start_audio_capture(self, params: Payload) -> Steps:
        capture_id = params.get("capture_id")
        file_path = params.get("file_path")
        helper_port = port_number(params.get("helper_port", DEFAULT_HELPER_PORT))
        if not capture_id:
            raise ValueError("capture_id is required")
        if not file_path or not os.path.isabs(file_path):
            raise ValueError("file_path must be an absolute path")

        context = self._get_audio_capture_context(params)
        capture_track = context["capture_track"]
        helper_device, warnings = yield from self._ensure_audio_capture_helper(
            capture_track,
            helper_port=helper_port,
            relocate=False,
            load_if_missing=False,
        )
        duration_beats, duration_seconds = self._capture_duration(context, params)
        previous_state = {
            "was_playing": self._song.is_playing,
            "song_time": self._song.current_song_time,
            "scope": context["scope"],
            "record_scope": context["record_scope"],
            "track_index": context["track_index"],
            "clip_index": context["clip_index"],
        }
        context["helper_device"] = helper_device
        if context["scope"] == "session_clip":
            context["trigger_clip"] = (
                context["trigger_track"].clip_slots[context["clip_index"]].clip
            )
        helper_result = yield from self._send_audio_capture_helper_command(
            {
                "action": "start",
                "capture_id": capture_id,
                "path": file_path,
                "duration_ms": int(duration_seconds * 1000),
            },
            helper_port=helper_port,
        )
        yield from self._begin_capture_playback(
            context, previous_state, capture_id=capture_id, helper_port=helper_port
        )
        self._get_audio_capture_states()[capture_id] = {
            "previous_state": previous_state,
            "trigger_clip": context.get("trigger_clip"),
            "file_path": file_path,
            "helper_port": helper_port,
        }
        return {
            "capture_id": capture_id,
            "file_path": file_path,
            "duration_beats": duration_beats,
            "duration_seconds": duration_seconds,
            "record_scope": context["record_scope"],
            "helper": {
                "device_name": getattr(helper_device, "name", HELPER_DEVICE_NAME),
                "track_name": getattr(capture_track, "name", ""),
                "port": helper_port,
                "response": helper_result,
            },
            "warnings": warnings,
        }

    def _finish_audio_capture(self, params: Payload) -> Steps:
        states = self._get_audio_capture_states()
        capture_id = params.get("capture_id")
        helper_port = port_number(params.get("helper_port", DEFAULT_HELPER_PORT))
        warnings = []
        restore: Payload = {}

        state = states.get(capture_id) if capture_id is not None else None
        try:
            yield from self._send_audio_capture_helper_command(
                {"action": "stop", "capture_id": capture_id},
                helper_port=helper_port,
                timeout=1.0,
            )
        except RuntimeError as e:
            warnings.append("Helper stop failed: " + str(e))

        if not state or capture_id is None:
            warnings.append("No active capture state found for " + str(capture_id))
            return {"capture_id": capture_id, "warnings": warnings, "restore": restore}

        states.pop(capture_id, None)
        previous_state = state.get("previous_state", {})
        try:
            if previous_state.get("scope") == "session_clip":
                track = get_track_by_index(self._song, previous_state.get("track_index", 0))
                clip_index = previous_state.get("clip_index", 0)
                if not previous_state.get("clip_was_playing") and 0 <= clip_index < len(
                    track.clip_slots
                ):
                    if track.clip_slots[clip_index].has_clip and same(
                        track.clip_slots[clip_index].clip, state.get("trigger_clip")
                    ):
                        track.clip_slots[clip_index].clip.stop()
                        restore["clip_stopped"] = True

            if not previous_state.get("was_playing") and self._song.is_playing:
                self._song.stop_playing()
                restore["transport_stopped"] = True

            if (
                not previous_state.get("was_playing")
                and previous_state.get("song_time") is not None
            ):
                self._song.current_song_time = previous_state.get("song_time")
                restore["song_time"] = previous_state.get("song_time")
        except Exception as e:  # noqa: BLE001 - report partial restoration even if Live fails
            warnings.append("State restore failed: " + str(e))
            self.log_message("Audio capture restore failed: " + traceback.format_exc())

        return {"capture_id": capture_id, "warnings": warnings, "restore": restore}
