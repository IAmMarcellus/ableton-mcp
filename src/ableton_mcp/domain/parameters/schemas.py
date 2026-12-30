"""Device registry. Exact and case-insensitive matches precede partial matches."""

from ableton_mcp.domain.parameters.auto_filter import AUTO_FILTER_SCHEMAS
from ableton_mcp.domain.parameters.compressor import COMPRESSOR_SCHEMAS
from ableton_mcp.domain.parameters.delay import DELAY_SCHEMAS
from ableton_mcp.domain.parameters.eq_eight import EQ_EIGHT_SCHEMAS
from ableton_mcp.domain.parameters.models import ParameterSchema, ParameterUnit, ScalingType
from ableton_mcp.domain.parameters.presets import DEVICE_PRESETS, EQ_PRESETS
from ableton_mcp.domain.parameters.reverb import REVERB_SCHEMAS

__all__ = [
    "AUTO_FILTER_SCHEMAS",
    "COMPRESSOR_SCHEMAS",
    "DELAY_SCHEMAS",
    "DEVICE_ALIASES",
    "DEVICE_PRESETS",
    "DEVICE_SCHEMAS",
    "DEVICE_SUGGESTIONS",
    "DEVICE_TYPE_KEYWORDS",
    "EFFECTS_KEYWORDS",
    "EQ_EIGHT_SCHEMAS",
    "EQ_PRESETS",
    "ESSENTIAL_KEYWORDS",
    "FILTER_KEYWORDS",
    "MODULATION_KEYWORDS",
    "PARAMETER_CATEGORIES",
    "PARAMETER_SUGGESTIONS_STRUCTURE",
    "ParameterSchema",
    "ParameterUnit",
    "REVERB_PARAM_NAMES",
    "REVERB_SCHEMAS",
    "ScalingType",
    "get_device_schema",
    "get_parameter_schema",
    "list_device_parameters",
    "list_supported_devices",
]

DEVICE_SCHEMAS = {
    "EQ Eight": EQ_EIGHT_SCHEMAS,
    "Compressor": COMPRESSOR_SCHEMAS,
    "Reverb": REVERB_SCHEMAS,
    "Delay": DELAY_SCHEMAS,
    "Auto Filter": AUTO_FILTER_SCHEMAS,
}

# Device name aliases for matching
DEVICE_ALIASES = {
    "eq8": "EQ Eight",
    "eq_eight": "EQ Eight",
    "equalizer": "EQ Eight",
    "comp": "Compressor",
    "compressor": "Compressor",
    "limiter": "Compressor",
    "reverb": "Reverb",
    "delay": "Delay",
    "echo": "Delay",
    "autofilter": "Auto Filter",
    "auto_filter": "Auto Filter",
    "filter": "Auto Filter",
}

# Parameter categorization for device_parameters tool
PARAMETER_CATEGORIES: dict[str, list[object]] = {
    "essential": [],
    "modulation": [],
    "effects": [],
    "filters": [],
    "other": [],
}

# Keywords for parameter categorization
ESSENTIAL_KEYWORDS = ["dry/wet", "volume", "gain", "level", "output", "mix", "amount"]
MODULATION_KEYWORDS = ["lfo", "envelope", "modulation", "rate", "depth", "speed", "shape"]
EFFECTS_KEYWORDS = ["delay", "reverb", "decay", "feedback", "time", "size", "diffusion"]
FILTER_KEYWORDS = ["cutoff", "resonance", "frequency", "q", "filter", "high", "low", "band"]

# Parameter suggestion structure for device_parameters tool
PARAMETER_SUGGESTIONS_STRUCTURE: dict[str, list[object]] = {
    "sound_shaping": [],
    "modulation": [],
    "timing": [],
    "character": [],
}

# Device-specific parameter suggestions
DEVICE_SUGGESTIONS = {
    "eq": {
        "sound_shaping": ["frequency", "gain", "resonance", "q"],
        "character": ["filter type", "mode"],
    },
    "compressor": {
        "sound_shaping": ["threshold", "ratio", "knee"],
        "timing": ["attack", "release"],
        "character": ["makeup", "dry/wet"],
    },
    "reverb": {
        "sound_shaping": ["decay", "size", "diffusion"],
        "character": ["density", "reflections", "dry/wet"],
    },
    "delay": {"timing": ["time", "sync", "feedback"], "character": ["dry/wet", "filter"]},
    "filter": {
        "sound_shaping": ["cutoff", "resonance", "frequency"],
        "modulation": ["lfo", "envelope"],
        "character": ["drive", "dry/wet"],
    },
}

# Device type keywords for matching
DEVICE_TYPE_KEYWORDS = {
    "eq": ["eq", "equalizer", "filter"],
    "compressor": ["compressor", "limiter", "dynamics"],
    "reverb": ["reverb", "hall", "room", "ambience"],
    "delay": ["delay", "echo", "ping pong"],
    "filter": ["filter", "auto filter", "lowpass", "highpass"],
}

# Common reverb parameter names in priority order
REVERB_PARAM_NAMES = ["dry/wet", "wet", "wet level", "wet/dry", "mix", "blend"]


def get_device_schema(device_name: str) -> dict[str, ParameterSchema] | None:
    if device_name in DEVICE_SCHEMAS:
        return DEVICE_SCHEMAS[device_name]
    key = device_name.lower()
    canonical = DEVICE_ALIASES.get(key.replace(" ", "_"))
    if canonical:
        return DEVICE_SCHEMAS[canonical]
    for name, schema in DEVICE_SCHEMAS.items():
        if key in name.lower() or name.lower() in key:
            return schema
    return None


def get_parameter_schema(device_name: str, parameter_name: str) -> ParameterSchema | None:
    schemas = get_device_schema(device_name)
    if not schemas:
        return None
    if parameter_name in schemas:
        return schemas[parameter_name]
    key = parameter_name.lower()
    for name, schema in schemas.items():
        if name.lower() == key:
            return schema
    for name, schema in schemas.items():
        if key in name.lower() or name.lower() in key:
            return schema
    return None


def list_supported_devices() -> list[str]:
    return list(DEVICE_SCHEMAS)


def list_device_parameters(device_name: str) -> list[str] | None:
    schemas = get_device_schema(device_name)
    return list(schemas) if schemas else None
