# Consolidated Drum Rack functionality for AbletonMCP
import json
import logging
from typing import Any, Dict, Optional

from mcp.server.fastmcp import Context

from . import get_ableton_connection, mcp

logger = logging.getLogger("AbletonMCPServer")

DEFAULT_DRUM_RACK_URI = "query:Drums#Drum%20Rack"


@mcp.tool()
def drum_rack_management(
    ctx: Context,
    action: str,
    track_index: int,
    rack_device_index: Optional[int] = None,
    params: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Create and manage Drum Rack pads.

    Parameters:
    - action: create, update_pads, or inspect
    - track_index: The target track index
    - rack_device_index: Optional Drum Rack device index. Defaults to the first Drum Rack on the track.
    - params: Action-specific parameters

    Actions:
    - create: Create a blank Drum Rack and optionally load pad devices
      params: {"pads": [{"note": int, "uri": str, "mode": "replace"|"append"}], "rack_uri": str, "name": str}
    - update_pads: Mutate pads on an existing Drum Rack
      params: {"operations": [{"type": "set"|"clear"|"copy", ...}]}
    - inspect: Inspect Drum Rack pads and chains
      params: {"notes": [int], "include_empty": bool}
    """
    try:
        params = params or {}
        payload = {
            "action": action,
            "track_index": track_index,
        }
        if rack_device_index is not None:
            payload["rack_device_index"] = rack_device_index

        if action == "create":
            if "pads" not in params:
                return "Error: params.pads is required for create"
            pads = params.get("pads", [])
            if not isinstance(pads, list):
                return "Error: params.pads must be a list for create"
            payload["pads"] = pads
            payload["rack_uri"] = params.get("rack_uri", DEFAULT_DRUM_RACK_URI)
            if params.get("name") is not None:
                payload["name"] = params.get("name")

        elif action == "update_pads":
            operations = params.get("operations")
            if not isinstance(operations, list):
                return "Error: params.operations must be a list for update_pads"
            payload["operations"] = operations

        elif action == "inspect":
            if params.get("notes") is not None:
                if not isinstance(params.get("notes"), list):
                    return "Error: params.notes must be a list for inspect"
                payload["notes"] = params.get("notes")
            payload["include_empty"] = bool(params.get("include_empty", False))

        else:
            return "Error: Unknown action '{0}'. Available actions: create, update_pads, inspect".format(action)

        with get_ableton_connection() as ableton:
            result = ableton.send_command("drum_rack_management", payload)
            return json.dumps(result, indent=2)
    except Exception as e:
        logger.error("Error in drum_rack_management: %s", str(e))
        return "Error: {0}".format(str(e))
