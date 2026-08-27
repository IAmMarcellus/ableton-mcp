# Consolidated arrangement view functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")


def _get_beats_per_bar(ableton):
    """Helper to get beats_per_bar from session time signature"""
    session = ableton.send_command("get_session_info", {})
    if not isinstance(session, dict) or not session:
        logger.warning("get_session_info returned empty or invalid data; defaulting to 4/4")
        num, den = 4, 4
    else:
        num = session.get("signature_numerator", 4)
        den = session.get("signature_denominator", 4)
    beats_per_bar = float(num) * (4.0 / float(den)) if den else float(num)
    if beats_per_bar <= 0:
        logger.warning(f"Invalid time signature reported ({num}/{den}); defaulting beats_per_bar to 4.0")
        beats_per_bar = 4.0
    return beats_per_bar


@mcp.tool()
def arrangement_clip_management(ctx: Context, action: str, track_index: int, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Manage clips in Ableton Live's Arrangement View.

    Parameters:
    - action: The action to perform
    - track_index: The index of the track (0-based)
    - params: Optional parameters for the action

    Actions:
    - list_clips: List all arrangement clips on a track
    - create_midi_clip: Create a MIDI clip in arrangement (params: {"start_time": float (bars), "length": float (bars)})
    - duplicate_to_arrangement: Copy a session clip to arrangement (params: {"clip_index": int (session slot), "destination_time": float (bars)})
    - get_notes: Get MIDI notes from an arrangement clip (params: {"clip_index": int})
    - add_notes: Add MIDI notes to an arrangement clip (params: {"clip_index": int, "notes": List[Dict]})
    - remove_notes: Remove notes from an arrangement clip (params: {"clip_index": int, "from_time": float, "time_span": float, "from_pitch": int, "pitch_span": int})
    - clear_notes: Clear all notes from an arrangement clip (params: {"clip_index": int})
    - replace_notes: Replace all notes in an arrangement clip (params: {"clip_index": int, "notes": List[Dict]})
    - delete_clip: Delete an arrangement clip (params: {"clip_index": int})
    - set_name: Set arrangement clip name (params: {"clip_index": int, "name": str})

    Note format for add_notes and replace_notes:
    Each note should be a dict with: {"pitch": int, "start": float, "length": float, "velocity": int}
    - pitch: MIDI note number (0-127)
    - start: Start time in bars (relative to clip start, server converts to beats)
    - length: Note length in bars (server converts to beats)
    - velocity: Note velocity (0-127)
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            beats_per_bar = _get_beats_per_bar(ableton)

            if action == "list_clips":
                result = ableton.send_command("get_arrangement_clips", {
                    "track_index": track_index
                })
                # Convert times from beats to bars for readability
                clips = result.get("arrangement_clips", [])
                for clip in clips:
                    clip["start_time_bars"] = clip["start_time"] / beats_per_bar
                    clip["length_bars"] = clip["length"] / beats_per_bar
                    clip["end_time_bars"] = clip["end_time"] / beats_per_bar
                return json.dumps(result, indent=2)

            elif action == "create_midi_clip":
                start_bars = params.get("start_time", 0.0)
                length_bars = params.get("length", 4.0)
                start_beats = float(start_bars) * beats_per_bar
                length_beats = float(length_bars) * beats_per_bar

                result = ableton.send_command("create_arrangement_midi_clip", {
                    "track_index": track_index,
                    "start_time": start_beats,
                    "length": length_beats
                })
                return f"Created arrangement MIDI clip at bar {start_bars}, length {length_bars} bars on track {track_index}"

            elif action == "duplicate_to_arrangement":
                clip_index = params.get("clip_index")
                dest_bars = params.get("destination_time", 0.0)
                if clip_index is None:
                    return "Error: clip_index parameter is required (session clip slot index)"
                dest_beats = float(dest_bars) * beats_per_bar

                result = ableton.send_command("duplicate_clip_to_arrangement", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "destination_time": dest_beats
                })
                return json.dumps(result, indent=2)

            elif action == "get_notes":
                clip_index = params.get("clip_index")
                if clip_index is None:
                    return "Error: clip_index parameter is required"

                result = ableton.send_command("get_arrangement_clip_notes", {
                    "track_index": track_index,
                    "clip_index": clip_index
                })
                # Convert note times from beats to bars
                notes = result.get("notes", [])
                converted = []
                for n in notes:
                    converted.append({
                        "pitch": n.get("pitch"),
                        "start": float(n.get("time", 0.0)) / beats_per_bar,
                        "length": float(n.get("duration", 0.0)) / beats_per_bar,
                        "velocity": n.get("velocity"),
                        "mute": n.get("mute", False)
                    })
                result["notes"] = converted
                if "start_time" in result:
                    result["start_time_bars"] = result["start_time"] / beats_per_bar
                return json.dumps(result, indent=2)

            elif action == "add_notes":
                clip_index = params.get("clip_index")
                notes = params.get("notes", [])
                if clip_index is None:
                    return "Error: clip_index parameter is required"
                if not notes:
                    return "Error: notes parameter is required"

                converted_notes = []
                for i, note in enumerate(notes):
                    if not all(key in note for key in ["pitch", "start", "length", "velocity"]):
                        return f"Error: Note {i} is missing required fields (pitch, start, length, velocity)"
                    if not (0 <= note["pitch"] <= 127):
                        return f"Error: Note {i} pitch must be between 0 and 127"
                    if not (0 <= note["velocity"] <= 127):
                        return f"Error: Note {i} velocity must be between 0 and 127"
                    if note["length"] <= 0:
                        return f"Error: Note {i} length must be positive"

                    converted_notes.append({
                        "pitch": note["pitch"],
                        "time": float(note["start"]) * beats_per_bar,
                        "duration": float(note["length"]) * beats_per_bar,
                        "velocity": note["velocity"],
                        "mute": note.get("mute", False)
                    })

                result = ableton.send_command("add_notes_to_arrangement_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "notes": converted_notes
                })
                return f"Added {len(notes)} notes to arrangement clip {clip_index} on track {track_index}"

            elif action == "remove_notes":
                clip_index = params.get("clip_index")
                if clip_index is None:
                    return "Error: clip_index parameter is required"
                from_time_bars = params.get("from_time", 0.0)
                time_span_bars = params.get("time_span", 1e9)
                from_pitch = params.get("from_pitch", 0)
                pitch_span = params.get("pitch_span", 128)

                result = ableton.send_command("remove_arrangement_clip_notes", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "from_time": float(from_time_bars) * beats_per_bar,
                    "time_span": float(time_span_bars) * beats_per_bar,
                    "from_pitch": from_pitch,
                    "pitch_span": pitch_span
                })
                return f"Removed notes from arrangement clip {clip_index} on track {track_index}"

            elif action == "clear_notes":
                clip_index = params.get("clip_index")
                if clip_index is None:
                    return "Error: clip_index parameter is required"

                ableton.send_command("remove_arrangement_clip_notes", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "from_time": 0.0,
                    "time_span": 1e9,
                    "from_pitch": 0,
                    "pitch_span": 128
                })
                return f"Cleared all notes from arrangement clip {clip_index} on track {track_index}"

            elif action == "replace_notes":
                clip_index = params.get("clip_index")
                notes = params.get("notes", [])
                if clip_index is None:
                    return "Error: clip_index parameter is required"

                converted_notes = []
                for i, note in enumerate(notes):
                    if not all(key in note for key in ["pitch", "start", "length", "velocity"]):
                        return f"Error: Note {i} is missing required fields (pitch, start, length, velocity)"
                    if not (0 <= note["pitch"] <= 127):
                        return f"Error: Note {i} pitch must be between 0 and 127"
                    if not (0 <= note["velocity"] <= 127):
                        return f"Error: Note {i} velocity must be between 0 and 127"
                    if note["length"] <= 0:
                        return f"Error: Note {i} length must be positive"

                    converted_notes.append({
                        "pitch": note["pitch"],
                        "time": float(note["start"]) * beats_per_bar,
                        "duration": float(note["length"]) * beats_per_bar,
                        "velocity": note["velocity"],
                        "mute": note.get("mute", False)
                    })

                # Clear then add
                ableton.send_command("remove_arrangement_clip_notes", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "from_time": 0.0,
                    "time_span": 1e9,
                    "from_pitch": 0,
                    "pitch_span": 128
                })

                if converted_notes:
                    ableton.send_command("add_notes_to_arrangement_clip", {
                        "track_index": track_index,
                        "clip_index": clip_index,
                        "notes": converted_notes
                    })

                return f"Replaced notes in arrangement clip {clip_index} on track {track_index} with {len(notes)} new notes"

            elif action == "delete_clip":
                clip_index = params.get("clip_index")
                if clip_index is None:
                    return "Error: clip_index parameter is required"

                result = ableton.send_command("delete_arrangement_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index
                })
                return json.dumps(result, indent=2)

            elif action == "set_name":
                clip_index = params.get("clip_index")
                name = params.get("name")
                if clip_index is None or name is None:
                    return "Error: clip_index and name parameters are required"

                result = ableton.send_command("set_arrangement_clip_name", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "name": name
                })
                return f"Set arrangement clip name to '{name}'"

            else:
                return f"Error: Unknown action '{action}'. Available actions: list_clips, create_midi_clip, duplicate_to_arrangement, get_notes, add_notes, remove_notes, clear_notes, replace_notes, delete_clip, set_name"

    except Exception as e:
        logger.error(f"Error in arrangement_clip_management: {str(e)}")
        return f"Error: {str(e)}"
