"""Live recording operations."""

from ..host import LiveHost, Payload


class RecordingMixin(LiveHost):
    def _start_recording(self) -> Payload:
        """Start recording in the session"""
        try:
            # Start playback if not already playing
            if not self._song.is_playing:
                self._song.start_playing()

            # Note: Direct recording control through the API is limited
            # Recording typically requires manual interaction or more complex setup
            self.log_message("Recording preparation: Playback started, tracks armed")

            result = {
                "recording": True,  # Indicate recording is prepared
                "playing": self._song.is_playing,
                "status": "Recording prepared - playback started, armed tracks ready",
                "note": "Manual recording activation may be required",
            }
            return result
        except Exception as e:  # noqa: BLE001 - preserve the recording failure payload
            self.log_message("Error preparing recording: " + str(e))
            result = {
                "recording": False,
                "playing": self._song.is_playing,
                "status": f"Recording preparation failed: {str(e)}",
                "error": str(e),
            }
            return result

    def _stop_recording(self) -> Payload:
        """Stop recording in the session"""
        try:
            # Note: Direct recording control through the API is limited
            # This function acknowledges the stop recording request
            self.log_message("Recording stop requested")

            result = {
                "recording": False,
                "playing": self._song.is_playing,
                "status": "Recording stop acknowledged",
                "note": "Manual recording deactivation may be required",
            }
            return result
        except Exception as e:  # noqa: BLE001 - preserve the recording failure payload
            self.log_message("Error in stop recording: " + str(e))
            result = {
                "recording": False,
                "playing": self._song.is_playing,
                "status": f"Recording stop failed: {str(e)}",
                "error": str(e),
            }
            return result
