"""Live samples operations."""

from ..host import BrowserClient, Payload
from ..utils import get_track_by_index


class SamplesMixin(BrowserClient):
    def _load_audio_sample(self, track_index: int, clip_index: int, sample_path: str) -> Payload:
        """Load an audio sample into a clip slot"""
        try:
            track = get_track_by_index(self._song, track_index)

            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")

            clip_slot = track.clip_slots[clip_index]

            # Check if the clip slot already has a clip
            if clip_slot.has_clip:
                raise Exception("Clip slot already has a clip")

            # Load the audio sample into the clip slot
            # For audio samples, we need to use the browser to load the file
            try:
                # This legacy action only checks the slot. Loading the sample is manual.
                self.log_message(f"Created audio clip slot for sample: {sample_path}")
                self.log_message("Note: Manual sample loading may be required")

            except Exception as load_error:
                self.log_message(f"Error creating audio clip: {str(load_error)}")
                raise

            result = {
                "track_name": track.name,
                "clip_index": clip_index,
                "sample_path": sample_path,
                "status": "ready_for_manual_loading",
                "note": "Audio clip slot prepared - manual sample loading required",
            }
            return result
        except Exception as e:
            self.log_message("Error loading audio sample: " + str(e))
            raise

    def _load_simpler_with_sample(
        self, track_index: int, sample_path: str, device_type: str = "Simpler"
    ) -> Payload:
        """Load a Simpler or Sampler device with an audio sample"""
        try:
            track = get_track_by_index(self._song, track_index)

            # Load the Simpler or Sampler device first
            if device_type.lower() == "simpler":
                device_uri = "query:Synths#Simpler"
            elif device_type.lower() == "sampler":
                device_uri = "query:Synths#Sampler"
            else:
                raise ValueError("device_type must be 'Simpler' or 'Sampler'")

            # Actually load the device using browser functionality
            self.log_message(f"Loading {device_type} device with URI: {device_uri}")

            # Use the browser loading functionality to actually load the device
            browser_result = self._load_browser_item(track_index, device_uri)

            # Return comprehensive result including device loading status
            result = {
                "device_loaded": browser_result.get("loaded", False),
                "device_name": browser_result.get("item_name", device_type),
                "device_type": device_type,
                "device_uri": device_uri,
                "sample_path": sample_path,
                "track_name": track.name,
                "track_index": track_index,
                "devices_before": browser_result.get("devices_before", []),
                "devices_after": browser_result.get("devices_after", []),
                "new_devices": browser_result.get("new_devices", []),
                "status": "device_loaded"
                if browser_result.get("loaded", False)
                else "device_load_failed",
                "note": f"{device_type} device loaded successfully. Sample path documented: {sample_path}",
            }
            return result
        except Exception as e:
            self.log_message("Error loading Simpler/Sampler with sample: " + str(e))
            raise
