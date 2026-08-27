# Consolidated session control functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def session_control(ctx: Context, action: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Control session-level operations.

    Parameters:
    - action: The action to perform
    - params: Optional parameters for the action

    Actions:
    - get_info: Get detailed information about the current Ableton session
    - set_tempo: Set the tempo (requires params: {"tempo": float})
    - start_playback: Start playing the Ableton session
    - stop_playback: Stop playing the Ableton session
    - continue_playing: Continue playing from current position in arrangement view
    - set_playhead: Set the playhead position (requires params: {"time": float} in bars)
    - jump_by: Jump the playhead by an amount (requires params: {"bars": float}, positive or negative)
    - get_cue_points: Get all arrangement cue points/locators
    - jump_to_cue_point: Jump to a cue point (requires params: {"index": int})
    - set_loop_range: Set arrangement loop range (requires params: {"start": float (bars), "length": float (bars)})
    - set_loop_enabled: Enable/disable arrangement loop (requires params: {"enabled": bool})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}

            if action == "get_info":
                result = ableton.send_command("get_session_info", {})
                return json.dumps(result, indent=2)

            elif action == "set_tempo":
                tempo = params.get("tempo")
                if tempo is None:
                    return "Error: tempo parameter is required for set_tempo action"
                result = ableton.send_command("set_tempo", {"tempo": tempo})
                return f"Set tempo to {tempo} BPM"

            elif action == "start_playback":
                result = ableton.send_command("start_playback")
                return "Started playback"

            elif action == "stop_playback":
                result = ableton.send_command("stop_playback")
                return "Stopped playback"

            elif action == "continue_playing":
                result = ableton.send_command("continue_playing", {})
                return json.dumps(result, indent=2)

            elif action == "set_playhead":
                time_bars = params.get("time")
                if time_bars is None:
                    return "Error: time parameter (in bars) is required for set_playhead action"
                # Convert bars to beats
                session = ableton.send_command("get_session_info", {})
                num = session.get("signature_numerator", 4) if isinstance(session, dict) else 4
                den = session.get("signature_denominator", 4) if isinstance(session, dict) else 4
                beats_per_bar = float(num) * (4.0 / float(den)) if den else float(num)
                time_beats = float(time_bars) * beats_per_bar

                result = ableton.send_command("set_song_time", {"time": time_beats})
                return f"Set playhead to bar {time_bars}"

            elif action == "jump_by":
                bars = params.get("bars")
                if bars is None:
                    return "Error: bars parameter is required for jump_by action"
                session = ableton.send_command("get_session_info", {})
                num = session.get("signature_numerator", 4) if isinstance(session, dict) else 4
                den = session.get("signature_denominator", 4) if isinstance(session, dict) else 4
                beats_per_bar = float(num) * (4.0 / float(den)) if den else float(num)
                beats = float(bars) * beats_per_bar

                result = ableton.send_command("jump_by", {"beats": beats})
                return json.dumps(result, indent=2)

            elif action == "get_cue_points":
                result = ableton.send_command("get_cue_points", {})
                # Convert cue point times to bars for readability
                session = ableton.send_command("get_session_info", {})
                num = session.get("signature_numerator", 4) if isinstance(session, dict) else 4
                den = session.get("signature_denominator", 4) if isinstance(session, dict) else 4
                beats_per_bar = float(num) * (4.0 / float(den)) if den else float(num)
                for cue in result.get("cue_points", []):
                    cue["time_bars"] = cue["time"] / beats_per_bar
                return json.dumps(result, indent=2)

            elif action == "jump_to_cue_point":
                index = params.get("index")
                if index is None:
                    return "Error: index parameter is required for jump_to_cue_point action"
                result = ableton.send_command("jump_to_cue_point", {"index": index})
                return json.dumps(result, indent=2)

            elif action == "set_loop_range":
                start_bars = params.get("start")
                length_bars = params.get("length")
                if start_bars is None or length_bars is None:
                    return "Error: start and length parameters (in bars) are required for set_loop_range action"
                session = ableton.send_command("get_session_info", {})
                num = session.get("signature_numerator", 4) if isinstance(session, dict) else 4
                den = session.get("signature_denominator", 4) if isinstance(session, dict) else 4
                beats_per_bar = float(num) * (4.0 / float(den)) if den else float(num)

                result = ableton.send_command("set_loop_range", {
                    "start": float(start_bars) * beats_per_bar,
                    "length": float(length_bars) * beats_per_bar
                })
                return f"Set loop range: start bar {start_bars}, length {length_bars} bars"

            elif action == "set_loop_enabled":
                enabled = params.get("enabled")
                if enabled is None:
                    return "Error: enabled parameter is required for set_loop_enabled action"
                result = ableton.send_command("set_loop_enabled", {"enabled": enabled})
                return json.dumps(result, indent=2)

            else:
                return f"Error: Unknown action '{action}'. Available actions: get_info, set_tempo, start_playback, stop_playback, continue_playing, set_playhead, jump_by, get_cue_points, jump_to_cue_point, set_loop_range, set_loop_enabled"

    except Exception as e:
        logger.error(f"Error in session_control: {str(e)}")
        return f"Error: {str(e)}"