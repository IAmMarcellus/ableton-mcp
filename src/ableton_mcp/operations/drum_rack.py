"""Drum rack edits share a single remote command."""

import json

from ableton_mcp.operations.context import Arguments, CommandClient, Operation

DEFAULT_DRUM_RACK_URI = "query:Drums#Drum%20Rack"


def _send(client: CommandClient, args: Arguments, action: str, payload: Arguments) -> str:
    payload.update(action=action, track_index=args["track_index"])
    if args.get("rack_device_index") is not None:
        payload["rack_device_index"] = args["rack_device_index"]
    return json.dumps(client.send_command("drum_rack_management", payload), indent=2)


def create(client: CommandClient, args: Arguments) -> str:
    params = args["params"]
    if "pads" not in params:
        return "Error: params.pads is required for create"
    if not isinstance(params["pads"], list):
        return "Error: params.pads must be a list for create"
    payload: Arguments = {
        "pads": params["pads"],
        "rack_uri": params.get("rack_uri", DEFAULT_DRUM_RACK_URI),
    }
    if params.get("name") is not None:
        payload["name"] = params["name"]
    return _send(client, args, "create", payload)


def update_pads(client: CommandClient, args: Arguments) -> str:
    operations = args["params"].get("operations")
    if not isinstance(operations, list):
        return "Error: params.operations must be a list for update_pads"
    return _send(client, args, "update_pads", {"operations": operations})


def inspect(client: CommandClient, args: Arguments) -> str:
    params = args["params"]
    payload: Arguments = {"include_empty": bool(params.get("include_empty", False))}
    if params.get("notes") is not None:
        if not isinstance(params["notes"], list):
            return "Error: params.notes must be a list for inspect"
        payload["notes"] = params["notes"]
    return _send(client, args, "inspect", payload)


ACTIONS: dict[str, Operation] = {"create": create, "update_pads": update_pads, "inspect": inspect}
