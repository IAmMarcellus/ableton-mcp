# Arrangement View functionality for AbletonMCP Remote Script
import traceback


class ArrangementViewMixin:
    """Mixin class containing arrangement view methods for AbletonMCP"""
    
    def _get_arrangement_view_info(self):
        """Get information about the current arrangement view state"""
        try:
            result = {
                "current_song_time": float(self._song.current_song_time),
                "loop_start": float(self._song.loop_start),
                "loop_length": float(self._song.loop_length),
                "loop_enabled": bool(self._song.loop),
                "is_playing": bool(self._song.is_playing),
                "tempo": float(self._song.tempo),
                "signature_numerator": int(self._song.signature_numerator),
                "signature_denominator": int(self._song.signature_denominator),
                "can_jump_to_next_cue": getattr(self._song, 'can_jump_to_next_cue', False),
                "can_jump_to_prev_cue": getattr(self._song, 'can_jump_to_prev_cue', False),
                "cue_points": self._get_cue_points()
            }
            return result
        except Exception as e:
            self.log_message("Error getting arrangement view info: " + str(e))
            self.log_message(traceback.format_exc())
            raise
    
    def _get_cue_points(self):
        """Get all cue points in the arrangement"""
        try:
            cue_points = []
            if hasattr(self._song, 'cue_points'):
                for cue in self._song.cue_points:
                    cue_points.append({
                        "name": str(cue.name) if hasattr(cue, 'name') else '',
                        "time": float(cue.time) if hasattr(cue, 'time') else 0.0
                    })
            return cue_points
        except Exception as e:
            self.log_message("Error getting cue points: " + str(e))
            return []
    
    def _set_current_song_time(self, time):
        """Set the current playback position in the arrangement"""
        try:
            self._song.current_song_time = time
            
            result = {
                "current_song_time": self._song.current_song_time,
                "is_playing": self._song.is_playing
            }
            return result
        except Exception as e:
            self.log_message("Error setting current song time: " + str(e))
            raise
    
    def _get_automation_recording_status(self):
        """Get current automation recording status - IDENTICAL COPY from working AutomationMixin"""
        try:
            return {
                "session_automation_record": self._song.session_automation_record,
                "arrangement_automation_record": getattr(self._song, 'arrangement_automation_record', False),
                "automation_arm": getattr(self._song, 'automation_arm', False)
            }
        except Exception as e:
            self.log_message("Error getting automation recording status: " + str(e))
            self.log_message(traceback.format_exc())
            raise
