# Arrangement View functionality for AbletonMCP Remote Script
import traceback


class ArrangementMixin:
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
    
    def _get_arrangement_view_info(self):
        """Get information about the current arrangement view state"""
        try:
            # Minimal test - just return a simple dict
            return {
                "test_status": "arrangement_view_method_working",
                "current_song_time": 0.0
            }
            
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
    
    def _set_arrangement_loop(self, start_time, length):
        """Set the arrangement loop start and length"""
        try:
            self._song.loop_start = start_time
            self._song.loop_length = length
            
            result = {
                "loop_start": self._song.loop_start,
                "loop_length": self._song.loop_length,
                "loop_enabled": self._song.loop
            }
            return result
        except Exception as e:
            self.log_message("Error setting arrangement loop: " + str(e))
            raise
    
    def _set_arrangement_loop_enabled(self, enabled):
        """Enable or disable the arrangement loop"""
        try:
            self._song.loop = enabled
            
            result = {
                "loop_enabled": self._song.loop,
                "loop_start": self._song.loop_start,
                "loop_length": self._song.loop_length
            }
            return result
        except Exception as e:
            self.log_message("Error setting arrangement loop enabled: " + str(e))
            raise
    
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
    
    def _jump_to_next_cue(self):
        """Jump to the next cue point in the arrangement"""
        try:
            if self._song.can_jump_to_next_cue:
                self._song.jump_to_next_cue()
                
            result = {
                "current_song_time": self._song.current_song_time,
                "can_jump_to_next_cue": self._song.can_jump_to_next_cue,
                "can_jump_to_prev_cue": self._song.can_jump_to_prev_cue
            }
            return result
        except Exception as e:
            self.log_message("Error jumping to next cue: " + str(e))
            raise
    
    def _jump_to_prev_cue(self):
        """Jump to the previous cue point in the arrangement"""
        try:
            if self._song.can_jump_to_prev_cue:
                self._song.jump_to_prev_cue()
                
            result = {
                "current_song_time": self._song.current_song_time,
                "can_jump_to_next_cue": self._song.can_jump_to_next_cue,
                "can_jump_to_prev_cue": self._song.can_jump_to_prev_cue
            }
            return result
        except Exception as e:
            self.log_message("Error jumping to previous cue: " + str(e))
            raise
    
    def _create_cue_point(self, time, name=""):
        """Create a new cue point at the specified time"""
        try:
            # Create cue point using Ableton's set_or_delete_cue API
            # According to API docs, this function creates or deletes cue points
            if hasattr(self._song, 'set_or_delete_cue'):
                self._song.set_or_delete_cue(time, name if name else "")
                result = {
                    "cue_points": self._get_cue_points(),
                    "created_at_time": time,
                    "name": name
                }
                return result
            else:
                raise Exception("set_or_delete_cue function not available")
        except Exception as e:
            self.log_message("Error creating cue point: " + str(e))
            raise
    
    def _delete_cue_point(self, time):
        """Delete a cue point at the specified time"""
        try:
            # Delete cue point using Ableton's set_or_delete_cue API
            # According to API docs, calling with empty name deletes the cue point
            if hasattr(self._song, 'set_or_delete_cue'):
                # Find the cue point at this time first to get its info
                deleted_cue_info = None
                for cue in self._song.cue_points:
                    if abs(cue.time - time) < 0.1:  # Within 0.1 beats tolerance
                        deleted_cue_info = {
                            "time": float(cue.time),
                            "name": str(cue.name) if hasattr(cue, 'name') else ''
                        }
                        break
                
                if deleted_cue_info:
                    # Delete by calling set_or_delete_cue with empty name
                    self._song.set_or_delete_cue(time, "")
                    result = {
                        "cue_points": self._get_cue_points(),
                        "deleted_at_time": deleted_cue_info["time"],
                        "deleted_name": deleted_cue_info["name"]
                    }
                    return result
                else:
                    raise Exception(f"No cue point found near time {time}")
            else:
                raise Exception("set_or_delete_cue function not available")
        except Exception as e:
            self.log_message("Error deleting cue point: " + str(e))
            raise
    
    def _capture_and_insert_scene(self, scene_index=None):
        """Capture the current arrangement selection and insert it as a scene"""
        try:
            if scene_index is None:
                scene_index = len(self._song.scenes)
            
            # Capture arrangement into session
            self._song.capture_and_insert_scene(scene_index)
            
            result = {
                "scene_index": scene_index,
                "num_scenes": len(self._song.scenes),
                "captured": True
            }
            return result
        except Exception as e:
            self.log_message("Error capturing and inserting scene: " + str(e))
            raise
    
    def _duplicate_arrangement_section(self, start_time, end_time, insert_time):
        """Duplicate a section of the arrangement"""
        try:
            # Get all tracks
            all_tracks = list(self._song.tracks) + list(self._song.return_tracks)
            
            duplicated_clips = []
            
            for track_index, track in enumerate(all_tracks):
                # Find clips in the specified time range
                for clip_slot in track.clip_slots:
                    if clip_slot.has_clip:
                        clip = clip_slot.clip
                        clip_start = clip.start_time if hasattr(clip, 'start_time') else 0
                        clip_end = clip_start + clip.length if hasattr(clip, 'length') else 0
                        
                        # Check if clip overlaps with the selection
                        if clip_start < end_time and clip_end > start_time:
                            # Calculate new position
                            new_start = insert_time + (clip_start - start_time)
                            
                            # This is a simplified approach - in reality, arrangement clip duplication
                            # would require more complex Live API calls that may not be directly available
                            duplicated_clips.append({
                                "track_index": track_index,
                                "original_start": clip_start,
                                "new_start": new_start,
                                "length": clip.length if hasattr(clip, 'length') else 0,
                                "name": clip.name if hasattr(clip, 'name') else ""
                            })
            
            result = {
                "start_time": start_time,
                "end_time": end_time,
                "insert_time": insert_time,
                "duplicated_clips": duplicated_clips,
                "note": "Arrangement clip duplication requires manual implementation due to Live API limitations"
            }
            return result
        except Exception as e:
            self.log_message("Error duplicating arrangement section: " + str(e))
            raise
    
    def _get_arrangement_clips_in_range(self, start_time, end_time, track_index=None):
        """Get information about clips in a specific time range"""
        try:
            clips_info = []
            
            # Determine which tracks to check
            if track_index is not None:
                if track_index < len(self._song.tracks):
                    tracks_to_check = [self._song.tracks[track_index]]
                elif track_index - len(self._song.tracks) < len(self._song.return_tracks):
                    tracks_to_check = [self._song.return_tracks[track_index - len(self._song.tracks)]]
                else:
                    tracks_to_check = []
            else:
                tracks_to_check = list(self._song.tracks) + list(self._song.return_tracks)
            
            for idx, track in enumerate(tracks_to_check):
                actual_track_index = track_index if track_index is not None else idx
                
                for slot_index, clip_slot in enumerate(track.clip_slots):
                    if clip_slot.has_clip:
                        clip = clip_slot.clip
                        
                        # For arrangement clips, we need different logic than session clips
                        # This is a simplified approach
                        clip_info = {
                            "track_index": actual_track_index,
                            "slot_index": slot_index,
                            "name": clip.name if hasattr(clip, 'name') else "",
                            "length": clip.length if hasattr(clip, 'length') else 0,
                            "is_midi_clip": clip.is_midi_clip if hasattr(clip, 'is_midi_clip') else False,
                            "is_audio_clip": clip.is_audio_clip if hasattr(clip, 'is_audio_clip') else False,
                            "is_playing": clip.is_playing if hasattr(clip, 'is_playing') else False
                        }
                        
                        # Add start time if available (arrangement clips)
                        if hasattr(clip, 'start_time'):
                            clip_info["start_time"] = clip.start_time
                            clip_info["end_time"] = clip.start_time + clip.length
                            
                            # Check if clip is in the specified range
                            if clip.start_time < end_time and (clip.start_time + clip.length) > start_time:
                                clips_info.append(clip_info)
                        else:
                            # Session clip - include without time filtering
                            clips_info.append(clip_info)
            
            result = {
                "start_time": start_time,
                "end_time": end_time,
                "track_index": track_index,
                "clips": clips_info,
                "total_clips": len(clips_info)
            }
            return result
        except Exception as e:
            self.log_message("Error getting arrangement clips in range: " + str(e))
            raise
    
    def _set_time_signature(self, numerator, denominator):
        """Set the time signature for the arrangement"""
        try:
            self._song.signature_numerator = numerator
            self._song.signature_denominator = denominator
            
            result = {
                "signature_numerator": self._song.signature_numerator,
                "signature_denominator": self._song.signature_denominator
            }
            return result
        except Exception as e:
            self.log_message("Error setting time signature: " + str(e))
            raise
