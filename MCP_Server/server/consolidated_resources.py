# MCP resources exposing presets, schemas, and common URIs
from typing import Dict, Any
from fastmcp import Context
from . import mcp
from ..parameter_schemas import (
    EQ_PRESETS,
    DEVICE_SCHEMAS,
)


def _serialize_schema_map() -> Dict[str, Any]:
    """Serialize DEVICE_SCHEMAS to JSON-safe structures.
    Each device maps to a dict of parameter -> schema fields.
    """
    serialized: Dict[str, Any] = {}
    for device, params in DEVICE_SCHEMAS.items():
        device_dict: Dict[str, Any] = {}
        for param_name, schema in params.items():
            # ParameterSchema has attributes used below; convert to primitives
            device_dict[param_name] = {
                "scaling": getattr(schema, "scaling", None).value if getattr(schema, "scaling", None) else None,
                "range_min": getattr(schema, "range_min", None),
                "range_max": getattr(schema, "range_max", None),
                "unit": getattr(schema, "unit", None).value if getattr(schema, "unit", None) else None,
                "musical_meaning": getattr(schema, "musical_meaning", ""),
                "step_size": getattr(schema, "step_size", None),
                "allowed_values": getattr(schema, "allowed_values", None),
            }
        serialized[device] = device_dict
    return serialized


COMMON_DEVICE_URIS: Dict[str, Dict[str, str]] = {
    "instruments": {
        "Analog": "query:Synths#Analog",
        "Operator": "query:Synths#Operator",
        "Simpler": "query:Synths#Simpler",
        "Drum Rack": "query:Drums#Drum Rack",
    },
    "effects": {
        "Reverb": "query:AudioFx#Reverb",
        "Delay": "query:AudioFx#Delay",
        "Auto Filter": "query:AudioFx#Auto Filter",
        "Compressor": "query:AudioFx#Compressor",
        "EQ Eight": "query:AudioFx#EQ Eight",
        "Chorus": "query:AudioFx#Chorus",
        "Saturator": "query:AudioFx#Saturator",
    },
    "midi_effects": {
        "Arpeggiator": "query:MidiFx#Arpeggiator",
        "Chord": "query:MidiFx#Chord",
        "Scale": "query:MidiFx#Scale",
    },
}


@mcp.resource("mcp://ableton/eq_presets")
def eq_presets(ctx: Context) -> Dict[str, Any]:
    """EQ presets for quick recall (from parameter_schemas.EQ_PRESETS)."""
    ctx.info("Serving EQ presets resource")
    return {"status": "ok", "data": EQ_PRESETS}


@mcp.resource("mcp://ableton/device_schemas")
def device_schemas(ctx: Context) -> Dict[str, Any]:
    """Device parameter schemas (JSON-serializable)."""
    ctx.info("Serving device schemas resource")
    return {"status": "ok", "data": _serialize_schema_map()}


@mcp.resource("mcp://ableton/common_device_uris")
def common_device_uris(ctx: Context) -> Dict[str, Any]:
    """Common Ableton browser URIs for instruments/effects."""
    ctx.info("Serving common device URIs resource")
    return {"status": "ok", "data": COMMON_DEVICE_URIS}
