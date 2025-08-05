# Parameter schemas for Ableton Live devices
# Defines scaling, ranges, units, and validation rules for device parameters

from typing import Dict, Optional, List
from enum import Enum

class ScalingType(Enum):
    LINEAR = "linear"
    LOGARITHMIC = "logarithmic"
    EXPONENTIAL = "exponential"
    CUSTOM = "custom"

class ParameterUnit(Enum):
    HZ = "Hz"
    DB = "dB"
    MS = "ms"
    SECONDS = "s"
    PERCENT = "%"
    RATIO = ":1"
    SEMITONES = "semitones"
    BEATS = "beats"
    NONE = None

# Base parameter schema structure
class ParameterSchema:
    def __init__(self, 
                 scaling: ScalingType,
                 range_min: float,
                 range_max: float,
                 unit: ParameterUnit = ParameterUnit.NONE,
                 musical_meaning: str = "",
                 step_size: Optional[float] = None,
                 allowed_values: Optional[List] = None,
                 custom_converter: Optional[callable] = None):
        self.scaling = scaling
        self.range_min = range_min
        self.range_max = range_max
        self.unit = unit
        self.musical_meaning = musical_meaning
        self.step_size = step_size
        self.allowed_values = allowed_values
        self.custom_converter = custom_converter

# EQ Eight parameter schemas
EQ_EIGHT_SCHEMAS = {
    # Band frequencies (logarithmic scaling from 20Hz to 20kHz)
    "1 Frequency A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="Low band center frequency"
    ),
    "2 Frequency A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="Low-mid band center frequency"
    ),
    "3 Frequency A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="Mid band center frequency"
    ),
    "4 Frequency A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="High-mid band center frequency"
    ),
    "5 Frequency A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="High band center frequency"
    ),
    "6 Frequency A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="High band center frequency"
    ),
    "7 Frequency A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="High band center frequency"
    ),
    "8 Frequency A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="High band center frequency"
    ),
    
    # Band gains (linear scaling from -15dB to +15dB)
    "1 Gain A": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-15.0,
        range_max=15.0,
        unit=ParameterUnit.DB,
        musical_meaning="Low band gain boost/cut"
    ),
    "2 Gain A": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-15.0,
        range_max=15.0,
        unit=ParameterUnit.DB,
        musical_meaning="Low-mid band gain boost/cut"
    ),
    "3 Gain A": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-15.0,
        range_max=15.0,
        unit=ParameterUnit.DB,
        musical_meaning="Mid band gain boost/cut"
    ),
    "4 Gain A": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-15.0,
        range_max=15.0,
        unit=ParameterUnit.DB,
        musical_meaning="High-mid band gain boost/cut"
    ),
    "5 Gain A": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-15.0,
        range_max=15.0,
        unit=ParameterUnit.DB,
        musical_meaning="High band gain boost/cut"
    ),
    "6 Gain A": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-15.0,
        range_max=15.0,
        unit=ParameterUnit.DB,
        musical_meaning="High band gain boost/cut"
    ),
    "7 Gain A": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-15.0,
        range_max=15.0,
        unit=ParameterUnit.DB,
        musical_meaning="High band gain boost/cut"
    ),
    "8 Gain A": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-15.0,
        range_max=15.0,
        unit=ParameterUnit.DB,
        musical_meaning="High band gain boost/cut"
    ),
    
    # Q factors (logarithmic scaling from 0.1 to 40)
    "1 Resonance A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=0.1,
        range_max=40.0,
        unit=ParameterUnit.NONE,
        musical_meaning="Low band Q factor (bandwidth)"
    ),
    "2 Resonance A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=0.1,
        range_max=40.0,
        unit=ParameterUnit.NONE,
        musical_meaning="Low-mid band Q factor (bandwidth)"
    ),
    "3 Resonance A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=0.1,
        range_max=40.0,
        unit=ParameterUnit.NONE,
        musical_meaning="Mid band Q factor (bandwidth)"
    ),
    "4 Resonance A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=0.1,
        range_max=40.0,
        unit=ParameterUnit.NONE,
        musical_meaning="High-mid band Q factor (bandwidth)"
    ),
    "5 Resonance A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=0.1,
        range_max=40.0,
        unit=ParameterUnit.NONE,
        musical_meaning="High band Q factor (bandwidth)"
    ),
    "6 Resonance A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=0.1,
        range_max=40.0,
        unit=ParameterUnit.NONE,
        musical_meaning="High band Q factor (bandwidth)"
    ),
    "7 Resonance A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=0.1,
        range_max=40.0,
        unit=ParameterUnit.NONE,
        musical_meaning="High band Q factor (bandwidth)"
    ),
    "8 Resonance A": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=0.1,
        range_max=40.0,
        unit=ParameterUnit.NONE,
        musical_meaning="High band Q factor (bandwidth)"
    ),
    
    # Filter types (discrete values)
    "1 Filter Type A": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=7,
        unit=ParameterUnit.NONE,
        musical_meaning="Low band filter type",
        allowed_values=["Low Cut 48", "Low Cut 12", "Low Shelf", "Bell", "Notch", "High Shelf", "High Cut 12", "High Cut 48"]
    ),
    "2 Filter Type A": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=7,
        unit=ParameterUnit.NONE,
        musical_meaning="Low-mid band filter type",
        allowed_values=["Low Cut 48", "Low Cut 12", "Low Shelf", "Bell", "Notch", "High Shelf", "High Cut 12", "High Cut 48"]
    ),
    "3 Filter Type A": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=7,
        unit=ParameterUnit.NONE,
        musical_meaning="Mid band filter type",
        allowed_values=["Low Cut 48", "Low Cut 12", "Low Shelf", "Bell", "Notch", "High Shelf", "High Cut 12", "High Cut 48"]
    ),
    "4 Filter Type A": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=7,
        unit=ParameterUnit.NONE,
        musical_meaning="High-mid band filter type",
        allowed_values=["Low Cut 48", "Low Cut 12", "Low Shelf", "Bell", "Notch", "High Shelf", "High Cut 12", "High Cut 48"]
    ),
    "5 Filter Type A": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=7,
        unit=ParameterUnit.NONE,
        musical_meaning="High band filter type",
        allowed_values=["Low Cut 48", "Low Cut 12", "Low Shelf", "Bell", "Notch", "High Shelf", "High Cut 12", "High Cut 48"]
    ),
    "6 Filter Type A": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=7,
        unit=ParameterUnit.NONE,
        musical_meaning="High band filter type",
        allowed_values=["Low Cut 48", "Low Cut 12", "Low Shelf", "Bell", "Notch", "High Shelf", "High Cut 12", "High Cut 48"]
    ),
    "7 Filter Type A": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=7,
        unit=ParameterUnit.NONE,
        musical_meaning="High band filter type",
        allowed_values=["Low Cut 48", "Low Cut 12", "Low Shelf", "Bell", "Notch", "High Shelf", "High Cut 12", "High Cut 48"]
    ),
    "8 Filter Type A": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=7,
        unit=ParameterUnit.NONE,
        musical_meaning="High band filter type",
        allowed_values=["Low Cut 48", "Low Cut 12", "Low Shelf", "Bell", "Notch", "High Shelf", "High Cut 12", "High Cut 48"]
    ),
    
    # Global parameters
    "Scale": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-15.0,
        range_max=15.0,
        unit=ParameterUnit.DB,
        musical_meaning="Overall EQ output gain"
    ),
    "Mode": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=1,
        unit=ParameterUnit.NONE,
        musical_meaning="EQ processing mode",
        allowed_values=["L/R", "M/S"]
    ),
    "Oversampling": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=1,
        unit=ParameterUnit.NONE,
        musical_meaning="Enable oversampling for higher quality",
        allowed_values=["Off", "On"]
    )
}

# Compressor parameter schemas
COMPRESSOR_SCHEMAS = {
    "Ratio": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=1.0,
        range_max=20.0,
        unit=ParameterUnit.RATIO,
        musical_meaning="Compression ratio (input:output)"
    ),
    "Threshold": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-60.0,
        range_max=0.0,
        unit=ParameterUnit.DB,
        musical_meaning="Level above which compression begins"
    ),
    "Attack": ParameterSchema(
        scaling=ScalingType.EXPONENTIAL,
        range_min=0.01,
        range_max=100.0,
        unit=ParameterUnit.MS,
        musical_meaning="Time to reach full compression"
    ),
    "Release": ParameterSchema(
        scaling=ScalingType.EXPONENTIAL,
        range_min=1.0,
        range_max=1000.0,
        unit=ParameterUnit.MS,
        musical_meaning="Time to return to no compression"
    ),
    "Knee": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=10.0,
        unit=ParameterUnit.DB,
        musical_meaning="Softness of compression onset"
    ),
    "Makeup": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=30.0,
        unit=ParameterUnit.DB,
        musical_meaning="Output gain compensation"
    ),
    "Dry/Wet": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Mix between dry and compressed signal"
    ),
    "Peak/RMS": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=1,
        unit=ParameterUnit.NONE,
        musical_meaning="Detection mode",
        allowed_values=["Peak", "RMS"]
    )
}

# Reverb parameter schemas
REVERB_SCHEMAS = {
    "Room Size": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Size of the reverb space"
    ),
    "Decay Time": ParameterSchema(
        scaling=ScalingType.EXPONENTIAL,
        range_min=0.1,
        range_max=60.0,
        unit=ParameterUnit.SECONDS,
        musical_meaning="Time for reverb to decay by 60dB"
    ),
    "Pre Delay": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=250.0,
        unit=ParameterUnit.MS,
        musical_meaning="Delay before reverb begins"
    ),
    "Damping": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="High frequency absorption"
    ),
    "Diffusion": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Density of early reflections"
    ),
    "Dry/Wet": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Mix between dry and reverb signal"
    ),
    "Early Reflections": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Level of early reflections"
    ),
    "Chorus": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Chorus modulation amount"
    ),
    "Spin": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=10.0,
        unit=ParameterUnit.HZ,
        musical_meaning="Reverb tail modulation rate"
    )
}

# Delay parameter schemas
DELAY_SCHEMAS = {
    "Time": ParameterSchema(
        scaling=ScalingType.EXPONENTIAL,
        range_min=1.0,
        range_max=2000.0,
        unit=ParameterUnit.MS,
        musical_meaning="Delay time in milliseconds"
    ),
    "Time (Sync)": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=15,
        unit=ParameterUnit.BEATS,
        musical_meaning="Delay time synced to tempo",
        allowed_values=["1/32", "1/16T", "1/32D", "1/16", "1/8T", "1/16D", "1/8", "1/4T", "1/8D", "1/4", "1/2T", "1/4D", "1/2", "1/1T", "1/2D", "1/1"]
    ),
    "Feedback": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Amount of delayed signal fed back"
    ),
    "Filter Freq": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="Filter frequency for feedback path"
    ),
    "Filter Type": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=2,
        unit=ParameterUnit.NONE,
        musical_meaning="Filter type for feedback path",
        allowed_values=["Low Pass", "High Pass", "Band Pass"]
    ),
    "Dry/Wet": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Mix between dry and delayed signal"
    ),
    "Ping Pong": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=1,
        unit=ParameterUnit.NONE,
        musical_meaning="Enable stereo ping-pong delay",
        allowed_values=["Off", "On"]
    ),
    "Repitch": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-12.0,
        range_max=12.0,
        unit=ParameterUnit.SEMITONES,
        musical_meaning="Pitch shift of delayed signal"
    )
}

# Auto Filter parameter schemas
AUTO_FILTER_SCHEMAS = {
    "Frequency": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=20.0,
        range_max=20000.0,
        unit=ParameterUnit.HZ,
        musical_meaning="Filter cutoff frequency"
    ),
    "Resonance": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Filter resonance/emphasis"
    ),
    "Filter Type": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=5,
        unit=ParameterUnit.NONE,
        musical_meaning="Type of filter",
        allowed_values=["Low Pass", "High Pass", "Band Pass", "Notch", "Morph", "Formant"]
    ),
    "Drive": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Input drive/saturation"
    ),
    "Env Amount": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-100.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Envelope modulation amount"
    ),
    "LFO Amount": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=-100.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="LFO modulation amount"
    ),
    "LFO Rate": ParameterSchema(
        scaling=ScalingType.LOGARITHMIC,
        range_min=0.01,
        range_max=20.0,
        unit=ParameterUnit.HZ,
        musical_meaning="LFO modulation rate"
    ),
    "LFO Rate (Sync)": ParameterSchema(
        scaling=ScalingType.CUSTOM,
        range_min=0,
        range_max=15,
        unit=ParameterUnit.BEATS,
        musical_meaning="LFO rate synced to tempo",
        allowed_values=["1/32", "1/16T", "1/32D", "1/16", "1/8T", "1/16D", "1/8", "1/4T", "1/8D", "1/4", "1/2T", "1/4D", "1/2", "1/1T", "1/2D", "1/1"]
    ),
    "Dry/Wet": ParameterSchema(
        scaling=ScalingType.LINEAR,
        range_min=0.0,
        range_max=100.0,
        unit=ParameterUnit.PERCENT,
        musical_meaning="Mix between dry and filtered signal"
    )
}

# Master device schema registry
DEVICE_SCHEMAS = {
    "EQ Eight": EQ_EIGHT_SCHEMAS,
    "Compressor": COMPRESSOR_SCHEMAS,
    "Reverb": REVERB_SCHEMAS,
    "Delay": DELAY_SCHEMAS,
    "Auto Filter": AUTO_FILTER_SCHEMAS,
    # Add more devices as needed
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
    "filter": "Auto Filter"
}

def get_device_schema(device_name: str) -> Optional[Dict[str, ParameterSchema]]:
    """Get parameter schema for a device by name or alias."""
    # Try direct match first
    if device_name in DEVICE_SCHEMAS:
        return DEVICE_SCHEMAS[device_name]
    
    # Try alias match
    device_name_lower = device_name.lower().replace(" ", "_")
    if device_name_lower in DEVICE_ALIASES:
        canonical_name = DEVICE_ALIASES[device_name_lower]
        return DEVICE_SCHEMAS.get(canonical_name)
    
    # Try partial matching
    for schema_name in DEVICE_SCHEMAS.keys():
        if device_name.lower() in schema_name.lower() or schema_name.lower() in device_name.lower():
            return DEVICE_SCHEMAS[schema_name]
    
    return None

def get_parameter_schema(device_name: str, parameter_name: str) -> Optional[ParameterSchema]:
    """Get schema for a specific parameter of a device."""
    device_schema = get_device_schema(device_name)
    if not device_schema:
        return None
    
    # Try exact match first
    if parameter_name in device_schema:
        return device_schema[parameter_name]
    
    # Try case-insensitive match
    param_lower = parameter_name.lower()
    for schema_param_name, schema in device_schema.items():
        if schema_param_name.lower() == param_lower:
            return schema
    
    # Try partial matching
    for schema_param_name, schema in device_schema.items():
        if param_lower in schema_param_name.lower() or schema_param_name.lower() in param_lower:
            return schema
    
    return None

def list_supported_devices() -> List[str]:
    """Get list of all supported device names."""
    return list(DEVICE_SCHEMAS.keys())

def list_device_parameters(device_name: str) -> Optional[List[str]]:
    """Get list of all parameters for a device."""
    device_schema = get_device_schema(device_name)
    if device_schema:
        return list(device_schema.keys())
    return None


# ============================================================================
# Schema-related constants migrated from constants.py
# ============================================================================

# Parameter categorization for device_parameters tool
PARAMETER_CATEGORIES = {
    "essential": [],
    "modulation": [],
    "effects": [],
    "filters": [],
    "other": []
}

# Keywords for parameter categorization
ESSENTIAL_KEYWORDS = ["dry/wet", "volume", "gain", "level", "output", "mix", "amount"]
MODULATION_KEYWORDS = ["lfo", "envelope", "modulation", "rate", "depth", "speed", "shape"]
EFFECTS_KEYWORDS = ["delay", "reverb", "decay", "feedback", "time", "size", "diffusion"]
FILTER_KEYWORDS = ["cutoff", "resonance", "frequency", "q", "filter", "high", "low", "band"]

# Parameter suggestion structure for device_parameters tool
PARAMETER_SUGGESTIONS_STRUCTURE = {
    "sound_shaping": [],
    "modulation": [],
    "timing": [],
    "character": []
}

# Device-specific parameter suggestions
DEVICE_SUGGESTIONS = {
    "eq": {
        "sound_shaping": ["frequency", "gain", "resonance", "q"],
        "character": ["filter type", "mode"]
    },
    "compressor": {
        "sound_shaping": ["threshold", "ratio", "knee"],
        "timing": ["attack", "release"],
        "character": ["makeup", "dry/wet"]
    },
    "reverb": {
        "sound_shaping": ["decay", "size", "diffusion"],
        "character": ["density", "reflections", "dry/wet"]
    },
    "delay": {
        "timing": ["time", "sync", "feedback"],
        "character": ["dry/wet", "filter"]
    },
    "filter": {
        "sound_shaping": ["cutoff", "resonance", "frequency"],
        "modulation": ["lfo", "envelope"],
        "character": ["drive", "dry/wet"]
    }
}

# Device type keywords for matching
DEVICE_TYPE_KEYWORDS = {
    "eq": ["eq", "equalizer", "filter"],
    "compressor": ["compressor", "limiter", "dynamics"],
    "reverb": ["reverb", "hall", "room", "ambience"],
    "delay": ["delay", "echo", "ping pong"],
    "filter": ["filter", "auto filter", "lowpass", "highpass"]
}

# Common reverb parameter names in priority order
REVERB_PARAM_NAMES = ["dry/wet", "wet", "wet level", "wet/dry", "mix", "blend"]

# EQ presets for eq_control tool
EQ_PRESETS = {
    "flat": {
        "description": "Flat response (reset)",
        "bands": [
            {"band": 0, "gain": 0, "frequency": 80, "resonance": 0.7, "filter_type": "low_shelf"},
            {"band": 1, "gain": 0, "frequency": 240, "resonance": 0.7, "filter_type": "bell"},
            {"band": 2, "gain": 0, "frequency": 750, "resonance": 0.7, "filter_type": "bell"},
            {"band": 3, "gain": 0, "frequency": 2500, "resonance": 0.7, "filter_type": "bell"},
            {"band": 4, "gain": 0, "frequency": 8000, "resonance": 0.7, "filter_type": "high_shelf"}
        ]
    },
    "bass_boost": {
        "description": "Bass boost for thin sources",
        "bands": [
            {"band": 0, "gain": 6, "frequency": 100, "resonance": 0.7, "filter_type": "low_shelf"},
            {"band": 1, "gain": 2, "frequency": 300, "resonance": 0.8, "filter_type": "bell"}
        ]
    },
    "bass_cut": {
        "description": "Bass reduction for boomy sources",
        "bands": [
            {"band": 0, "gain": -4, "frequency": 120, "resonance": 0.7, "filter_type": "low_shelf"},
            {"band": 1, "gain": -2, "frequency": 250, "resonance": 1.0, "filter_type": "bell"}
        ]
    },
    "mid_scoop": {
        "description": "Mid frequency reduction for clarity",
        "bands": [
            {"band": 2, "gain": -4, "frequency": 800, "resonance": 1.0, "filter_type": "bell"}
        ]
    },
    "presence": {
        "description": "High-mid boost for presence",
        "bands": [
            {"band": 3, "gain": 3, "frequency": 3000, "resonance": 0.8, "filter_type": "bell"}
        ]
    },
    "air": {
        "description": "High frequency boost for air and sparkle",
        "bands": [
            {"band": 4, "gain": 4, "frequency": 10000, "resonance": 0.7, "filter_type": "high_shelf"}
        ]
    },
    "telephone": {
        "description": "Telephone/lo-fi effect",
        "bands": [
            {"band": 0, "gain": -15, "frequency": 600, "resonance": 0.7, "filter_type": "low_cut"},
            {"band": 4, "gain": -15, "frequency": 3000, "resonance": 0.7, "filter_type": "high_cut"}
        ]
    },
    "vocal_presence": {
        "description": "Vocal clarity and presence",
        "bands": [
            {"band": 1, "gain": -2, "frequency": 300, "resonance": 0.7, "filter_type": "bell"},
            {"band": 3, "gain": 3, "frequency": 3500, "resonance": 0.8, "filter_type": "bell"},
            {"band": 4, "gain": 2, "frequency": 10000, "resonance": 0.7, "filter_type": "high_shelf"}
        ]
    }
}

# Device presets for various effects
DEVICE_PRESETS = {
    "reverb_room": {
        "description": "Room reverb with moderate size and decay",
        "parameters": [
            {"name": "Size", "value": 0.3},
            {"name": "Decay", "value": 1000},
            {"name": "Diffusion", "value": 0.6},
            {"name": "Dry/Wet", "value": 0.3}
        ]
    },
    "reverb_hall": {
        "description": "Hall reverb with large size and long decay",
        "parameters": [
            {"name": "Size", "value": 0.7},
            {"name": "Decay", "value": 3000},
            {"name": "Diffusion", "value": 0.7},
            {"name": "Dry/Wet", "value": 0.35}
        ]
    },
    "reverb_plate": {
        "description": "Plate reverb with classic metallic character",
        "parameters": [
            {"name": "Size", "value": 0.5},
            {"name": "Decay", "value": 1500},
            {"name": "Diffusion", "value": 0.8},
            {"name": "Dry/Wet", "value": 0.4}
        ]
    },
    "reverb_ambient": {
        "description": "Ambient reverb with large size and very long decay",
        "parameters": [
            {"name": "Size", "value": 0.8},
            {"name": "Decay", "value": 6000},
            {"name": "Diffusion", "value": 0.5},
            {"name": "Dry/Wet", "value": 0.5}
        ]
    },
    "delay_slap": {
        "description": "Short slap delay for rhythmic effect",
        "parameters": [
            {"name": "Time", "value": 100},
            {"name": "Feedback", "value": 0.2},
            {"name": "Dry/Wet", "value": 0.3}
        ]
    },
    "delay_echo": {
        "description": "Medium echo delay for atmospheric effect",
        "parameters": [
            {"name": "Time", "value": 300},
            {"name": "Feedback", "value": 0.4},
            {"name": "Dry/Wet", "value": 0.4}
        ]
    },
    "delay_long": {
        "description": "Long delay with high feedback for spacious effect",
        "parameters": [
            {"name": "Time", "value": 500},
            {"name": "Feedback", "value": 0.6},
            {"name": "Dry/Wet", "value": 0.35}
        ]
    },
    "delay_ping_pong": {
        "description": "Ping pong delay for stereo movement",
        "parameters": [
            {"name": "Time", "value": 250},
            {"name": "Feedback", "value": 0.5},
            {"name": "Dry/Wet", "value": 0.4}
        ]
    },
    "filter_lowpass": {
        "description": "Low pass filter for removing high frequencies",
        "parameters": [
            {"name": "Cutoff", "value": 1000},
            {"name": "Resonance", "value": 0.4},
            {"name": "Dry/Wet", "value": 1.0}
        ]
    },
    "filter_highpass": {
        "description": "High pass filter for removing low frequencies",
        "parameters": [
            {"name": "Cutoff", "value": 500},
            {"name": "Resonance", "value": 0.3},
            {"name": "Dry/Wet", "value": 1.0}
        ]
    },
    "filter_bandpass": {
        "description": "Band pass filter for isolating frequency range",
        "parameters": [
            {"name": "Cutoff", "value": 800},
            {"name": "Resonance", "value": 0.7},
            {"name": "Dry/Wet", "value": 1.0}
        ]
    },
    "filter_notch": {
        "description": "Notch filter for removing specific frequency",
        "parameters": [
            {"name": "Cutoff", "value": 1200},
            {"name": "Resonance", "value": 0.8},
            {"name": "Dry/Wet", "value": 1.0}
        ]
    }
}
