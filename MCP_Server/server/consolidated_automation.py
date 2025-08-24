# Consolidated automation functionality for AbletonMCP
import json
from typing import Dict, Any, Optional, Literal
import time
from fastmcp import Context
from . import mcp, get_ableton_connection

BAR_TO_BEAT = 4.0  # 4/4 time: 1 bar = 4 beats

def _points_bars_to_beats(points):
    if isinstance(points, list):
        return [
            {"time": float(p.get("time", 0.0)) * BAR_TO_BEAT, "value": p.get("value")}
            for p in points
        ]
    return points

def _beats_per_bar_from_session(session: Dict[str, Any]) -> float:
    num = session.get("signature_numerator", 4) or 4
    den = session.get("signature_denominator", 4) or 4
    return float(num) * (4.0 / float(den)) if den else 4.0

def _seconds_per_bar(tempo_bpm: float, beats_per_bar: float) -> float:
    seconds_per_beat = 60.0 / float(tempo_bpm if tempo_bpm else 120.0)
    return seconds_per_beat * beats_per_bar

def _points_beats_to_bars(points):
    if isinstance(points, list):
        return [{"time": float(p.get("time", 0.0)) / BAR_TO_BEAT, "value": p.get("value")}
                for p in points]
    return points

@mcp.tool()
def clip_automation(
    ctx: Context,
    action: Literal["get_envelope", "set_envelope", "clear_envelope"],
    track_index: int,
    clip_index: int,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Control clip automation envelopes.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot
    - params: Optional parameters for the action
    
    Actions:
    - get_envelope: Get automation envelope data (params: {"device_name": str, "parameter_name": str})
    - set_envelope: Set automation envelope points (params: {"device_name": str, "parameter_name": str, "envelope_points": str})
    - clear_envelope: Clear automation envelope (params: {"device_name": str, "parameter_name": str})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get_envelope":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                target_preference = params.get("target_preference")
                
                if device_name is None or parameter_name is None:
                    return {"status": "error", "message": "device_name and parameter_name are required", "action": action}
                
                ctx.info(f"Getting clip envelope t={track_index} c={clip_index} device='{device_name}' param='{parameter_name}'")
                result = ableton.send_command("get_clip_envelope", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "target_preference": target_preference
                })
                # Convert returned times from beats -> bars
                if isinstance(result, dict) and "envelope_points" in result:
                    result["envelope_points"] = _points_beats_to_bars(result.get("envelope_points", []))
                return {"status": "ok", "data": result}
                
            elif action == "set_envelope":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                envelope_points = params.get("envelope_points")
                target_preference = params.get("target_preference")
                
                if device_name is None or parameter_name is None or envelope_points is None:
                    return {"status": "error", "message": "device_name, parameter_name, and envelope_points are required", "action": action}

                # Mark unsupported with guidance
                ctx.warn("clip_automation.set_envelope is not officially supported by the Live API without real-time recording.")
                return {
                    "status": "unsupported",
                    "action": action,
                    "message": (
                        "Programmatic insertion of clip envelope breakpoints is not officially supported by the Live API. "
                        "Use a supported workflow: (1) real-time recording: start automation recording and set the parameter values during playback; "
                        "or (2) arrangement_automation where applicable."
                    ),
                    "alternatives": {
                        "real_time_recording": [
                            "automation_recording(start, params={track_index})",
                            "session_control(start_playback)",
                            "device_parameters(set) at scheduled times to write automation",
                            "automation_recording(stop)"
                        ],
                        "arrangement": [
                            "arrangement_automation(set, params={device_name, parameter_name, envelope_points})"
                        ]
                    },
                    "params_echo": {
                        "track_index": track_index,
                        "clip_index": clip_index,
                        "device_name": device_name,
                        "parameter_name": parameter_name,
                        "target_preference": target_preference
                    }
                }
                
            elif action == "clear_envelope":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                target_preference = params.get("target_preference")
                
                if device_name is None or parameter_name is None:
                    return {"status": "error", "message": "device_name and parameter_name are required", "action": action}
                    
                ctx.info(f"Clearing clip envelope t={track_index} c={clip_index} device='{device_name}' param='{parameter_name}'")
                result = ableton.send_command("clear_clip_envelope", {
                    "track_index": track_index,
                    "clip_index": clip_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "target_preference": target_preference
                })
                return {"status": "ok", "data": result}
            
            else:
                return {"status": "error", "message": "Unknown action", "action": str(action)}
            
    except Exception as e:
        ctx.error(f"Error in clip_automation: {str(e)}")
        return {"status": "error", "message": str(e)}

@mcp.tool()
def automation_scheduler(
    ctx: Context,
    action: Literal["record_parameter_sequence"],
    track_index: int,
    device_index: int,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Schedule deterministic parameter changes during real-time automation recording.

    Actions:
    - record_parameter_sequence: Record a sequence of parameter value changes at musical times (bars)

    Params for record_parameter_sequence:
    {
      "parameter_name": str,                  # name of the parameter to change (preferred)
      "parameter_index": int,                 # alternatively specify parameter by index
      "points": List[{"time": float, "value": float}],  # times in BARS (relative to start)
      "start_offset_bars": float = 0.0,       # delay before first change
      "fire_clip": {"clip_index": int} | null,   # optionally fire a clip slot prior to recording
      "stop_after_bars": float | null,        # optionally stop recording/playback after this many bars
      "arm_track": bool = True                # arm the track for automation recording
    }
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            if action != "record_parameter_sequence":
                return {"status": "error", "message": "Unknown action", "action": str(action)}

            parameter_name = params.get("parameter_name")
            parameter_index = params.get("parameter_index")
            points = params.get("points") or []
            start_offset_bars = float(params.get("start_offset_bars", 0.0))
            fire_clip = params.get("fire_clip")
            stop_after_bars = params.get("stop_after_bars")
            arm_track = bool(params.get("arm_track", True))

            if not parameter_name and parameter_index is None:
                return {"status": "error", "message": "parameter_name or parameter_index is required"}
            if not isinstance(points, list) or not all(isinstance(p, dict) and "time" in p and "value" in p for p in points):
                return {"status": "error", "message": "points must be a list of {time, value}"}

            # Sort points by time (bars)
            points_sorted = sorted(points, key=lambda p: float(p.get("time", 0.0)))

            # Get session info for tempo and time signature
            session = ableton.send_command("get_session_info", {})
            tempo_bpm = float(session.get("tempo", 120.0)) if isinstance(session, dict) else 120.0
            beats_per_bar = _beats_per_bar_from_session(session if isinstance(session, dict) else {})
            sec_per_bar = _seconds_per_bar(tempo_bpm, beats_per_bar)

            ctx.info(f"Recording parameter sequence t={track_index} d={device_index} param='{parameter_name or parameter_index}' points={len(points_sorted)} tempo={tempo_bpm} sec/bar={sec_per_bar}")

            # Optionally arm automation recording
            if arm_track:
                ableton.send_command("start_automation_recording", {"track_index": track_index})

            # Optionally fire a clip before starting
            if isinstance(fire_clip, dict) and "clip_index" in fire_clip:
                try:
                    ableton.send_command("fire_clip", {"track_index": track_index, "clip_index": int(fire_clip["clip_index"])})
                except Exception:
                    pass

            # Ensure playback is running
            ableton.send_command("start_playback")

            start_delay_sec = max(0.0, start_offset_bars) * sec_per_bar

            # Block until start offset
            if start_delay_sec > 0:
                time.sleep(start_delay_sec)

            # Execute points synchronously to keep the connection open (incremental waits)
            last_bar = 0.0
            for p in points_sorted:
                target_bars = float(p.get("time", 0.0))
                delta_bars = max(0.0, target_bars - last_bar)
                if delta_bars > 0:
                    time.sleep(delta_bars * sec_per_bar)
                try:
                    payload = {
                        "track_index": track_index,
                        "device_index": device_index,
                        "parameter_name": parameter_name,
                        "parameter_index": parameter_index,
                        "value": float(p.get("value")),
                    }
                    ableton.send_command("set_device_parameter", payload)
                except Exception as ex:
                    ctx.error(f"Error setting parameter at scheduled time: {ex}")
                last_bar = target_bars

            # Optionally stop after duration
            if stop_after_bars is not None:
                remaining_bars = max(0.0, float(stop_after_bars) - (start_offset_bars + (points_sorted[-1].get("time", 0.0) if points_sorted else 0.0)))
                if remaining_bars > 0:
                    time.sleep(remaining_bars * sec_per_bar)
                try:
                    ableton.send_command("stop_playback")
                    ableton.send_command("stop_automation_recording", {})
                except Exception:
                    pass

            return {
                "status": "ok",
                "data": {
                    "tempo_bpm": tempo_bpm,
                    "beats_per_bar": beats_per_bar,
                    "seconds_per_bar": sec_per_bar,
                    "scheduled_points": len(points_sorted),
                    "track_index": track_index,
                    "device_index": device_index,
                    "parameter": parameter_name or parameter_index,
                    "recording_armed": arm_track,
                    "playback_started": True,
                }
            }

    except Exception as e:
        ctx.error(f"Error in automation_scheduler: {str(e)}")
        return {"status": "error", "message": str(e)}

@mcp.tool()
def arrangement_automation(
    ctx: Context,
    action: Literal["get", "set", "clear", "draw_curve", "add_points"],
    track_index: int,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Control arrangement view automation.
    
    Parameters:
    - action: The action to perform
    - track_index: The index of the track
    - params: Optional parameters for the action
    
    Actions:
    - get: Get arrangement automation data (params: {"device_name": str, "parameter_name": str})
    - set: Set arrangement automation points (params: {"device_name": str, "parameter_name": str, "envelope_points": str})
    - clear: Clear arrangement automation (params: {"device_name": str, "parameter_name": str})
    - draw_curve: Draw a smooth automation curve (params: {"device_name": str, "parameter_name": str, "start_time": float, "end_time": float, "start_value": float, "end_value": float, "curve_type": str, "num_points": int})
    - add_points: Add individual automation points (params: {"device_name": str, "parameter_name": str, "points": str})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                
                if device_name is None or parameter_name is None:
                    return {"status": "error", "message": "device_name and parameter_name are required", "action": action}
                    
                ctx.info(f"Getting arrangement automation t={track_index} device='{device_name}' param='{parameter_name}'")
                result = ableton.send_command("get_arrangement_automation", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name
                })
                # Convert returned times from beats -> bars
                if isinstance(result, dict) and "envelope_points" in result:
                    result["envelope_points"] = _points_beats_to_bars(result.get("envelope_points", []))
                return {"status": "ok", "data": result}
                
            elif action == "set":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                envelope_points = params.get("envelope_points")
                
                if device_name is None or parameter_name is None or envelope_points is None:
                    return {"status": "error", "message": "device_name, parameter_name, and envelope_points are required", "action": action}
                    
                points = json.loads(envelope_points) if isinstance(envelope_points, str) else envelope_points
                # Convert outbound times from bars -> beats
                points = _points_bars_to_beats(points)
                ctx.info(f"Setting arrangement automation t={track_index} device='{device_name}' param='{parameter_name}' points={len(points) if isinstance(points, list) else 'n/a'}")
                result = ableton.send_command("set_arrangement_automation", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "envelope_points": points
                })
                # Convert echoed times to bars if present
                if isinstance(result, dict) and "envelope_points" in result:
                    result["envelope_points"] = _points_beats_to_bars(result.get("envelope_points", []))
                return {"status": "ok", "data": result}
                
            elif action == "clear":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                
                if device_name is None or parameter_name is None:
                    return {"status": "error", "message": "device_name and parameter_name are required", "action": action}
                    
                ctx.info(f"Clearing arrangement automation t={track_index} device='{device_name}' param='{parameter_name}'")
                result = ableton.send_command("clear_arrangement_automation", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name
                })
                return {"status": "ok", "data": result}
                
            elif action == "draw_curve":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                start_time = params.get("start_time")
                end_time = params.get("end_time")
                start_value = params.get("start_value")
                end_value = params.get("end_value")
                curve_type = params.get("curve_type", "linear")
                num_points = params.get("num_points", 10)
                
                required_params = ["device_name", "parameter_name", "start_time", "end_time", "start_value", "end_value"]
                missing_params = [p for p in required_params if params.get(p) is None]
                if missing_params:
                    return {"status": "error", "message": f"Missing required params: {', '.join(missing_params)}", "action": action}
                    
                ctx.info(f"Drawing automation curve t={track_index} device='{device_name}' param='{parameter_name}' {start_time}->{end_time} {start_value}->{end_value} type={curve_type} points={num_points}")
                # Convert times bars -> beats
                start_time_b = float(start_time) * BAR_TO_BEAT
                end_time_b = float(end_time) * BAR_TO_BEAT
                result = ableton.send_command("draw_automation_curve", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "start_time": start_time_b,
                    "end_time": end_time_b,
                    "start_value": start_value,
                    "end_value": end_value,
                    "curve_type": curve_type,
                    "num_points": num_points
                })
                # Convert returned envelope points to bars if present
                if isinstance(result, dict) and "envelope_points" in result:
                    result["envelope_points"] = _points_beats_to_bars(result.get("envelope_points", []))
                return {"status": "ok", "data": result}
                
            elif action == "add_points":
                device_name = params.get("device_name")
                parameter_name = params.get("parameter_name")
                points = params.get("points")
                
                if device_name is None or parameter_name is None or points is None:
                    return {"status": "error", "message": "device_name, parameter_name, and points are required", "action": action}
                    
                point_list = json.loads(points) if isinstance(points, str) else points
                # Convert outbound times from bars -> beats
                point_list = _points_bars_to_beats(point_list)
                ctx.info(f"Adding automation points t={track_index} device='{device_name}' param='{parameter_name}' count={len(point_list) if isinstance(point_list, list) else 'n/a'}")
                result = ableton.send_command("add_automation_points", {
                    "track_index": track_index,
                    "device_name": device_name,
                    "parameter_name": parameter_name,
                    "points": point_list,
                    "target": "arrangement"
                })
                # Convert returned envelope points to bars if present
                if isinstance(result, dict) and "envelope_points" in result:
                    result["envelope_points"] = _points_beats_to_bars(result.get("envelope_points", []))
                return {"status": "ok", "data": result}
                
            else:
                return {"status": "error", "message": "Unknown action", "action": str(action)}
            
    except Exception as e:
        ctx.error(f"Error in arrangement_automation: {str(e)}")
        return {"status": "error", "message": str(e)}

@mcp.tool()
def automation_recording(
    ctx: Context,
    action: Literal["start", "stop", "get_status"],
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Control automation recording.
    
    Parameters:
    - action: The action to perform
    - params: Optional parameters for the action
    
    Actions:
    - start: Start automation recording (params: {"track_index": int} - optional)
    - stop: Stop automation recording
    - get_status: Get current automation recording status
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "start":
                track_index = params.get("track_index")
                ctx.info(f"Starting automation recording track_index={track_index}")
                result = ableton.send_command("start_automation_recording", {
                    "track_index": track_index
                })
                return {"status": "ok", "message": "Automation recording started", "data": result}
                
            elif action == "stop":
                ctx.info("Stopping automation recording")
                result = ableton.send_command("stop_automation_recording", {})
                return {"status": "ok", "data": result}
                
            elif action == "get_status":
                ctx.info("Getting automation recording status")
                result = ableton.send_command("get_automation_recording_status", {})
                return {"status": "ok", "data": result}
                
            else:
                return {"status": "error", "message": "Unknown action", "action": action}
            
    except Exception as e:
        ctx.error(f"Error in automation_recording: {str(e)}")
        return {"status": "error", "message": str(e), "error_code": "automation_recording_error"}