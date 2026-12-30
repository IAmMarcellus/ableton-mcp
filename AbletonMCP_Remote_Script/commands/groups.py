"""Live groups operations."""

import traceback
from typing import List, Sequence

from ..host import LIVE_API_ERRORS, LiveHost, LiveObject, Payload


class GroupsMixin(LiveHost):
    def _group_tracks(self, track_indices: List[int]) -> Payload:
        """Group multiple tracks together

        Args:
            track_indices: List of track indices to group together

        Returns:
            Dictionary with group information
        """
        try:
            # Validate track indices
            if not track_indices or len(track_indices) < 2:
                raise ValueError("At least 2 tracks are required to create a group")

            # Sort track indices to ensure proper grouping order
            sorted_indices = sorted(track_indices)

            # Validate all track indices exist
            total_tracks = len(self._song.tracks)
            for track_index in sorted_indices:
                if track_index < 0 or track_index >= total_tracks:
                    raise IndexError(
                        f"Track index {track_index} out of range (0-{total_tracks - 1})"
                    )

            # Check if tracks are adjacent (recommended for grouping)
            for i in range(1, len(sorted_indices)):
                if sorted_indices[i] - sorted_indices[i - 1] > 1:
                    self.log_message(
                        f"Warning: Non-adjacent tracks being grouped: {sorted_indices}"
                    )
                    break

            # Get track references before grouping
            tracks_to_group = []
            track_names = []
            for track_index in sorted_indices:
                track = self._song.tracks[track_index]
                tracks_to_group.append(track)
                track_names.append(track.name)

            self.log_message(f"Attempting to group tracks: {track_names}")

            group_track = self._create_group(tracks_to_group)

            # If we successfully created a group, get information about it
            if group_track:
                result = {
                    "success": True,
                    "group_track_name": group_track.name,
                    "group_track_index": list(self._song.tracks).index(group_track),
                    "grouped_track_names": track_names,
                    "grouped_track_indices": sorted_indices,
                    "message": f"Successfully grouped {len(track_names)} tracks into '{group_track.name}'",
                }
            else:
                result = {
                    "success": False,
                    "message": "Failed to create group track",
                    "attempted_tracks": track_names,
                }

            return result

        except Exception as e:
            self.log_message("Error grouping tracks: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _ungroup_tracks(self, group_track_index: int) -> Payload:
        """Ungroup a group track back into individual tracks

        Args:
            group_track_index: Index of the group track to ungroup

        Returns:
            Dictionary with ungroup information
        """
        try:
            # Validate group track index
            total_tracks = len(self._song.tracks)
            if group_track_index < 0 or group_track_index >= total_tracks:
                raise IndexError(
                    f"Track index {group_track_index} out of range (0-{total_tracks - 1})"
                )

            group_track = self._song.tracks[group_track_index]
            group_name = group_track.name

            self.log_message(f"Attempting to ungroup track: {group_name}")

            is_group_track = self._is_group_track(group_track, True)
            if not is_group_track:
                raise ValueError(f"Track '{group_name}' is not a group track")

            ungrouped_tracks = self._release_group(group_track)

            # Get information about the ungrouped tracks
            ungrouped_track_names = []
            ungrouped_track_indices = []

            if ungrouped_tracks:
                for track in ungrouped_tracks:
                    ungrouped_track_names.append(track.name)
                    try:
                        track_index = list(self._song.tracks).index(track)
                        ungrouped_track_indices.append(track_index)
                    except ValueError:
                        # Track might not be in the main tracks list anymore
                        pass

            result = {
                "success": True,
                "original_group_name": group_name,
                "ungrouped_track_names": ungrouped_track_names,
                "ungrouped_track_indices": ungrouped_track_indices,
                "message": f"Successfully ungrouped '{group_name}' into {len(ungrouped_track_names)} individual tracks",
            }

            return result

        except Exception as e:
            self.log_message("Error ungrouping tracks: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _get_group_info(self, track_index: int) -> Payload:
        """Get information about a group track

        Args:
            track_index: Index of the track to check for group information

        Returns:
            Dictionary with group information
        """
        try:
            # Validate track index
            total_tracks = len(self._song.tracks)
            if track_index < 0 or track_index >= total_tracks:
                raise IndexError(f"Track index {track_index} out of range (0-{total_tracks - 1})")

            track = self._song.tracks[track_index]

            # Gather group-related information
            grouped_tracks: List[Payload] = []
            group_info: Payload = {
                "track_index": track_index,
                "track_name": track.name,
                "is_group_track": False,
                "is_in_group": False,
                "group_track_index": None,
                "group_track_name": None,
                "grouped_tracks": grouped_tracks,
            }

            group_info["is_group_track"] = self._is_group_track(track, False)

            # Check if this track is inside a group
            if hasattr(track, "group_track") and track.group_track:
                group_info["is_in_group"] = True
                group_info["group_track_name"] = track.group_track.name
                try:
                    group_info["group_track_index"] = list(self._song.tracks).index(
                        track.group_track
                    )
                except ValueError:
                    pass

            # If this is a group track, try to get information about its contents
            if group_info["is_group_track"]:
                # Try to find tracks that belong to this group
                if hasattr(track, "grouped_tracks"):
                    for grouped_track in track.grouped_tracks:
                        group_info["grouped_tracks"].append(
                            {
                                "name": grouped_track.name,
                                "index": list(self._song.tracks).index(grouped_track)
                                if grouped_track in self._song.tracks
                                else -1,
                            }
                        )
                else:
                    # Fallback: look for tracks that reference this as their group
                    for i, other_track in enumerate(self._song.tracks):
                        if hasattr(other_track, "group_track") and other_track.group_track == track:
                            group_info["grouped_tracks"].append(
                                {"name": other_track.name, "index": i}
                            )

            return group_info

        except Exception as e:
            self.log_message("Error getting group info: " + str(e))
            self.log_message(traceback.format_exc())
            raise

    def _create_group(self, tracks_to_group: List[LiveObject]) -> LiveObject:
        # Try different possible API methods for grouping
        group_track = None

        # Method 1: Try song.group_track() if it exists
        if hasattr(self._song, "group_track"):
            try:
                group_track = self._song.group_track(tracks_to_group)
                self.log_message("Used song.group_track() method")
            except LIVE_API_ERRORS as e:
                self.log_message(f"song.group_track() failed: {str(e)}")

        # Method 2: Try song.group_tracks() if it exists
        if group_track is None and hasattr(self._song, "group_tracks"):
            try:
                group_track = self._song.group_tracks(tracks_to_group)
                self.log_message("Used song.group_tracks() method")
            except LIVE_API_ERRORS as e:
                self.log_message(f"song.group_tracks() failed: {str(e)}")

        # Method 3: Try creating group through track selection and menu action
        if group_track is None:
            try:
                # This is a more complex approach that might require UI automation
                # For now, we'll document the limitation
                raise NotImplementedError(
                    "Direct API grouping methods not found. Manual grouping required."
                )
            except Exception as e:
                self.log_message(f"Alternative grouping method failed: {str(e)}")
                raise
        return group_track

    def _release_group(self, group_track: LiveObject) -> Sequence[LiveObject]:
        # Try different possible API methods for ungrouping
        ungrouped_tracks: Sequence[LiveObject] = []

        # Method 1: Try song.ungroup_track() if it exists
        if hasattr(self._song, "ungroup_track"):
            try:
                ungrouped_tracks = self._song.ungroup_track(group_track)
                self.log_message("Used song.ungroup_track() method")
            except LIVE_API_ERRORS as e:
                self.log_message(f"song.ungroup_track() failed: {str(e)}")

        # Method 2: Try song.ungroup_tracks() if it exists
        if not ungrouped_tracks and hasattr(self._song, "ungroup_tracks"):
            try:
                ungrouped_tracks = self._song.ungroup_tracks(group_track)
                self.log_message("Used song.ungroup_tracks() method")
            except LIVE_API_ERRORS as e:
                self.log_message(f"song.ungroup_tracks() failed: {str(e)}")

        # Method 3: Try group_track.ungroup() if it exists
        if not ungrouped_tracks and hasattr(group_track, "ungroup"):
            try:
                ungrouped_tracks = group_track.ungroup()
                self.log_message("Used group_track.ungroup() method")
            except LIVE_API_ERRORS as e:
                self.log_message(f"group_track.ungroup() failed: {str(e)}")

        # Method 4: Document limitation if no direct API method found
        if not ungrouped_tracks:
            raise NotImplementedError(
                "Direct API ungrouping methods not found. Manual ungrouping required."
            )
        return ungrouped_tracks

    def _is_group_track(self, track: LiveObject, fallback: bool) -> bool:
        # Older versions expose different indicators. Preserve the optimistic
        # fallback when the caller is explicitly asking to ungroup a track.
        if hasattr(track, "is_grouped"):
            return bool(track.is_grouped)
        if hasattr(track, "is_group_track"):
            return bool(track.is_group_track)
        if hasattr(track, "group_track"):
            return track.group_track is not None
        return fallback
