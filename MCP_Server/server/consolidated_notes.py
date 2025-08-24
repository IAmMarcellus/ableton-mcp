# Consolidated notes functionality for AbletonMCP
import logging
from typing import Dict, Any, Optional, Literal
from fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def notes_management(
    ctx: Context,
    action: Literal["get_notes", "add_notes", "remove_notes", "clear_notes", "replace_notes"],
    track_index: int,
    clip_index: int,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Manage MIDI notes in clips.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track (0-based)
    - clip_index: The index of the clip slot (0-based)
    - params: Optional parameters for the action
    
    Actions:
    - get_notes: Get all notes in a clip
    - add_notes: Add notes to a clip (requires params: {"notes": List[Dict]})
    - remove_notes: Remove notes within time and pitch ranges (requires params with optional: "from_time", "time_span", "from_pitch", "pitch_span")
    - clear_notes: Clear all notes from a clip
    - replace_notes: Replace all notes in a clip (requires params: {"notes": List[Dict]})
    
    Note format for add_notes and replace_notes:
    Each note should be a dict with: {"pitch": int, "start": float, "length": float, "velocity": int}
    Always send start/length in BARS and align to the musical grid. Example: a 1/16 note = 0.125 bars.
    - pitch: MIDI note number (0-127)
    - start: Start time in bars (server converts to beats for Remote Script)
    - length: Note length in bars (server converts to beats for Remote Script)
    - velocity: Note velocity (0-127)
    
    For remove_notes, optional parameters:
    - from_time: Start time for removal range (default: 0.0)
    - time_span: Time span for removal (default: 1e9 to cover entire clip)
    - from_pitch: Start pitch for removal range (default: 0)
    - pitch_span: Pitch span for removal (default: 128 to cover all pitches)
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            # Fetch session time signature for bar<->beat conversion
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

            if action == "get_notes":
                result = ableton.send_command("get_notes", {
                    "track_index": track_index,
                    "clip_index": clip_index
                })
                # Convert note times from beats -> bars for the response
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
                return {"status": "ok", "data": {"notes": converted}}
                
            elif action == "add_notes":
                notes = params.get("notes", [])
                if not notes:
                    return {"status": "error", "message": "notes parameter is required for add_notes action"}
                
                # Validate note format and convert field names
                converted_notes = []
                for i, note in enumerate(notes):
                    if not all(key in note for key in ["pitch", "start", "length", "velocity"]):
                        return {"status": "error", "message": f"Note {i} is missing required fields (pitch, start, length, velocity)"}
                    if not (0 <= note["pitch"] <= 127):
                        return {"status": "error", "message": f"Note {i} pitch must be between 0 and 127"}
                    if not (0 <= note["velocity"] <= 127):
                        return {"status": "error", "message": f"Note {i} velocity must be between 0 and 127"}
                    if note["length"] <= 0:
                        return {"status": "error", "message": f"Note {i} length must be positive"}
                    
                    # Convert from bars -> beats for Remote Script compatibility
                    converted_note = {
                        "pitch": note["pitch"],
                        "time": float(note["start"]) * beats_per_bar,  # start (bars) -> time (beats)
                        "duration": float(note["length"]) * beats_per_bar,  # length (bars) -> duration (beats)
                        "velocity": note["velocity"]
                    }
                    if "mute" in note:
                        converted_note["mute"] = note["mute"]
                    converted_notes.append(converted_note)

                result = ableton.send_command("add_notes_to_clip", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "notes": converted_notes
                })
                return {"status": "ok", "message": "Notes added", "data": {"count": len(notes), "result": result}}
                
            elif action == "remove_notes":
                # Get optional parameters for note removal
                from_time_bars = params.get("from_time", 0.0)
                time_span_bars = params.get("time_span", 1e9)  # Large number to cover entire clip by default
                from_pitch = params.get("from_pitch", 0)
                pitch_span = params.get("pitch_span", 128)  # Cover all MIDI pitches by default
                
                result = ableton.send_command("remove_notes_extended", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    # Convert bars -> beats for the removal range
                    "from_time": float(from_time_bars) * beats_per_bar,
                    "time_span": float(time_span_bars) * beats_per_bar,
                    "from_pitch": from_pitch,
                    "pitch_span": pitch_span
                })
                return {"status": "ok", "message": "Notes removed", "data": {"from_time_bars": from_time_bars, "time_span_bars": time_span_bars, "from_pitch": from_pitch, "pitch_span": pitch_span, "result": result}}
                
            elif action == "clear_notes":
                # Implement clear by removing across full time/pitch range
                ableton.send_command("remove_notes_extended", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "from_time": 0.0,
                    "time_span": 1e9,  # effectively entire clip
                    "from_pitch": 0,
                    "pitch_span": 128
                })
                return {"status": "ok", "message": "All notes cleared"}
                
            elif action == "replace_notes":
                notes = params.get("notes", [])
                
                # Validate note format and convert field names
                converted_notes = []
                max_end_bars = 0.0
                for i, note in enumerate(notes):
                    if not all(key in note for key in ["pitch", "start", "length", "velocity"]):
                        return {"status": "error", "message": f"Note {i} is missing required fields (pitch, start, length, velocity)"}
                    if not (0 <= note["pitch"] <= 127):
                        return {"status": "error", "message": f"Note {i} pitch must be between 0 and 127"}
                    if not (0 <= note["velocity"] <= 127):
                        return {"status": "error", "message": f"Note {i} velocity must be between 0 and 127"}
                    if note["length"] <= 0:
                        return {"status": "error", "message": f"Note {i} length must be positive"}
                    
                    # Convert from bars -> beats for Remote Script compatibility
                    converted_note = {
                        "pitch": note["pitch"],
                        "time": float(note["start"]) * beats_per_bar,  # start (bars) -> time (beats)
                        "duration": float(note["length"]) * beats_per_bar,  # length (bars) -> duration (beats)
                        "velocity": note["velocity"]
                    }
                    if "mute" in note:
                        converted_note["mute"] = note["mute"]
                    converted_notes.append(converted_note)

                    # Track maximum end position in bars to ensure clip is long enough
                    try:
                        start_bars = float(note["start"]) if note["start"] is not None else 0.0
                        length_bars = float(note["length"]) if note["length"] is not None else 0.0
                        max_end_bars = max(max_end_bars, start_bars + length_bars)
                    except Exception:
                        pass

                # Ensure clip is long enough to contain the last note
                if max_end_bars > 0:
                    try:
                        ableton.send_command("set_clip_length", {
                            "track_index": track_index,
                            "clip_index": clip_index,
                            # Convert bars -> beats
                            "length": float(max_end_bars) * beats_per_bar
                        })
                    except Exception:
                        # Non-fatal: continue even if we couldn't adjust length
                        logger.warning("set_clip_length failed before replacing notes; proceeding anyway")

                # First clear existing notes (via remove_notes_extended), then add new ones
                ableton.send_command("remove_notes_extended", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "from_time": 0.0,
                    "time_span": 1e9,
                    "from_pitch": 0,
                    "pitch_span": 128
                })
                
                if converted_notes:  # Only add notes if there are any
                    ableton.send_command("add_notes_to_clip", {
                        "track_index": track_index,
                        "clip_index": clip_index,
                        "notes": converted_notes
                    })
                
                return {"status": "ok", "message": "Notes replaced", "data": {"count": len(notes)}}
                
            else:
                return {"status": "error", "message": "Unknown action", "action": str(action)}
            
    except Exception as e:
        logger.error(f"Error in notes_management: {str(e)}")
        return {"status": "error", "message": str(e)}
