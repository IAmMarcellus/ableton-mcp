# Session-related functionality for AbletonMCP Remote Script
import traceback


class SessionMixin:
    """Mixin class containing session-related methods for AbletonMCP"""
    
    def _get_session_info(self):
        """Get information about the current session"""
        try:
            result = {
                "name": self._song.name,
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
