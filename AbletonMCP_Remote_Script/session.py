# Session-related functionality for AbletonMCP Remote Script
import traceback
from .utils import get_track_by_index


class SessionMixin:
    """Mixin class containing session-related methods for AbletonMCP"""
    
    def _get_session_info(self):
        """Get information about the current session"""
        try:
            file_path = getattr(self._song, "file_path", "") or ""
            result = {
                "name": self._song.name,
                "file_path": str(file_path),
                "tempo": self._song.tempo,
                # Time signature information to support timing conversions
                "signature_numerator": getattr(self._song, "signature_numerator", 4),
                "signature_denominator": getattr(self._song, "signature_denominator", 4),
                "is_playing": self._song.is_playing,
                "current_song_time": self._song.current_song_time,
                "loop_start": self._song.loop_start,
                "loop_length": self._song.loop_length,
                "loop": self._song.loop,
                "num_tracks": len(self._song.tracks),
                "num_return_tracks": len(self._song.return_tracks),
                "track_count": len(self._song.tracks),
                "return_track_count": len(self._song.return_tracks),
                "num_scenes": len(self._song.scenes)
            }
            return result
        except Exception as e:
            self.log_message("Error getting session info: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _set_tempo(self, tempo):
        """Set the tempo of the session"""
        try:
            self._song.tempo = tempo
            result = {
                "tempo": self._song.tempo
            }
            return result
        except Exception as e:
            self.log_message("Error setting tempo: " + str(e))
            raise
    
    def _start_playback(self):
        """Start playing the session"""
        try:
            self._song.start_playing()
            
            result = {
                "playing": self._song.is_playing
            }
            return result
        except Exception as e:
            self.log_message("Error starting playback: " + str(e))
            raise
    
    def _stop_playback(self):
        """Stop playing the session"""
        try:
            self._song.stop_playing()

            result = {
                "playing": self._song.is_playing
            }
            return result
        except Exception as e:
            self.log_message("Error stopping playback: " + str(e))
            raise

    def _continue_playing(self):
        """Continue playing from the current position in arrangement view"""
        try:
            self._song.continue_playing()
            result = {
                "playing": self._song.is_playing,
                "current_song_time": self._song.current_song_time
            }
            return result
        except Exception as e:
            self.log_message("Error continuing playback: " + str(e))
            raise

    def _set_song_time(self, time):
        """Set the playhead position in beats"""
        try:
            self._song.current_song_time = float(time)
            result = {
                "current_song_time": self._song.current_song_time
            }
            return result
        except Exception as e:
            self.log_message("Error setting song time: " + str(e))
            raise

    def _jump_by(self, beats):
        """Jump the playhead by a number of beats (positive or negative)"""
        try:
            self._song.jump_by(float(beats))
            result = {
                "current_song_time": self._song.current_song_time
            }
            return result
        except Exception as e:
            self.log_message("Error jumping by beats: " + str(e))
            raise

    def _get_cue_points(self):
        """Get all cue points (locators) in the arrangement"""
        try:
            cue_points = []
            for i, cue in enumerate(self._song.cue_points):
                cue_points.append({
                    "index": i,
                    "name": cue.name,
                    "time": cue.time
                })
            return {
                "cue_points": cue_points,
                "count": len(cue_points)
            }
        except Exception as e:
            self.log_message("Error getting cue points: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _jump_to_cue_point(self, index):
        """Jump to a specific cue point by index"""
        try:
            cue_points = list(self._song.cue_points)
            if index < 0 or index >= len(cue_points):
                raise IndexError("Cue point index out of range (available: " + str(len(cue_points)) + ")")

            cue = cue_points[index]
            cue.jump()

            return {
                "jumped_to": cue.name,
                "time": cue.time,
                "current_song_time": self._song.current_song_time
            }
        except Exception as e:
            self.log_message("Error jumping to cue point: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _set_loop_range(self, start, length):
        """Set the arrangement loop range in beats"""
        try:
            self._song.loop_start = float(start)
            self._song.loop_length = float(length)
            result = {
                "loop_start": self._song.loop_start,
                "loop_length": self._song.loop_length,
                "loop": self._song.loop
            }
            return result
        except Exception as e:
            self.log_message("Error setting loop range: " + str(e))
            raise

    def _set_loop_enabled(self, enabled):
        """Enable or disable arrangement loop"""
        try:
            self._song.loop = bool(enabled)
            result = {
                "loop": self._song.loop,
                "loop_start": self._song.loop_start,
                "loop_length": self._song.loop_length
            }
            return result
        except Exception as e:
            self.log_message("Error setting loop enabled: " + str(e))
            raise
