"""Built-in EQ and effect presets in their original wire order."""

from typing import TypedDict


class Band(TypedDict):
    band: int
    gain: float
    frequency: float
    resonance: float
    filter_type: str


class EqualizerPreset(TypedDict):
    description: str
    bands: list[Band]


class Setting(TypedDict):
    name: str
    value: float


class DevicePreset(TypedDict):
    description: str
    parameters: list[Setting]


EQ_PRESETS: dict[str, EqualizerPreset] = {
    "reset_all_bands": {"description": "Disable all eight bands", "bands": []},
    "low_cut": {
        "description": "low_cut at 80 Hz",
        "bands": [
            {"band": 0, "frequency": 80, "gain": 0, "resonance": 0.7, "filter_type": "low_cut"}
        ],
    },
    "high_cut": {
        "description": "high_cut at 10000 Hz",
        "bands": [
            {"band": 7, "frequency": 10000, "gain": 0, "resonance": 0.7, "filter_type": "high_cut"}
        ],
    },
    "low_shelf": {
        "description": "low_shelf at 100 Hz",
        "bands": [
            {"band": 0, "frequency": 100, "gain": -3, "resonance": 0.7, "filter_type": "low_shelf"}
        ],
    },
    "high_shelf": {
        "description": "high_shelf at 8000 Hz",
        "bands": [
            {
                "band": 7,
                "frequency": 8000,
                "gain": -3,
                "resonance": 0.7,
                "filter_type": "high_shelf",
            }
        ],
    },
    "bell": {
        "description": "bell at 1000 Hz",
        "bands": [{"band": 3, "frequency": 1000, "gain": 0, "resonance": 1, "filter_type": "bell"}],
    },
    "notch": {
        "description": "notch at 1000 Hz",
        "bands": [
            {"band": 3, "frequency": 1000, "gain": -12, "resonance": 8, "filter_type": "notch"}
        ],
    },
    "flat": {
        "description": "Flat response (reset)",
        "bands": [
            {"band": 0, "gain": 0, "frequency": 80, "resonance": 0.7, "filter_type": "low_shelf"},
            {"band": 1, "gain": 0, "frequency": 240, "resonance": 0.7, "filter_type": "bell"},
            {"band": 2, "gain": 0, "frequency": 750, "resonance": 0.7, "filter_type": "bell"},
            {"band": 3, "gain": 0, "frequency": 2500, "resonance": 0.7, "filter_type": "bell"},
            {
                "band": 4,
                "gain": 0,
                "frequency": 8000,
                "resonance": 0.7,
                "filter_type": "high_shelf",
            },
        ],
    },
    "bass_boost": {
        "description": "Bass boost for thin sources",
        "bands": [
            {"band": 0, "gain": 6, "frequency": 100, "resonance": 0.7, "filter_type": "low_shelf"},
            {"band": 1, "gain": 2, "frequency": 300, "resonance": 0.8, "filter_type": "bell"},
        ],
    },
    "bass_cut": {
        "description": "Bass reduction for boomy sources",
        "bands": [
            {"band": 0, "gain": -4, "frequency": 120, "resonance": 0.7, "filter_type": "low_shelf"},
            {"band": 1, "gain": -2, "frequency": 250, "resonance": 1.0, "filter_type": "bell"},
        ],
    },
    "mid_scoop": {
        "description": "Mid frequency reduction for clarity",
        "bands": [
            {"band": 2, "gain": -4, "frequency": 800, "resonance": 1.0, "filter_type": "bell"}
        ],
    },
    "presence": {
        "description": "High-mid boost for presence",
        "bands": [
            {"band": 3, "gain": 3, "frequency": 3000, "resonance": 0.8, "filter_type": "bell"}
        ],
    },
    "air": {
        "description": "High frequency boost for air and sparkle",
        "bands": [
            {
                "band": 4,
                "gain": 4,
                "frequency": 10000,
                "resonance": 0.7,
                "filter_type": "high_shelf",
            }
        ],
    },
    "telephone": {
        "description": "Telephone/lo-fi effect",
        "bands": [
            {"band": 0, "gain": -15, "frequency": 600, "resonance": 0.7, "filter_type": "low_cut"},
            {
                "band": 4,
                "gain": -15,
                "frequency": 3000,
                "resonance": 0.7,
                "filter_type": "high_cut",
            },
        ],
    },
    "vocal_presence": {
        "description": "Vocal clarity and presence",
        "bands": [
            {"band": 1, "gain": -2, "frequency": 300, "resonance": 0.7, "filter_type": "bell"},
            {"band": 3, "gain": 3, "frequency": 3500, "resonance": 0.8, "filter_type": "bell"},
            {
                "band": 4,
                "gain": 2,
                "frequency": 10000,
                "resonance": 0.7,
                "filter_type": "high_shelf",
            },
        ],
    },
}

# Device presets for various effects
DEVICE_PRESETS: dict[str, DevicePreset] = {
    "reverb_room": {
        "description": "Room reverb with moderate size and decay",
        "parameters": [
            {"name": "Size", "value": 0.3},
            {"name": "Decay", "value": 1000},
            {"name": "Diffusion", "value": 0.6},
            {"name": "Dry/Wet", "value": 0.3},
        ],
    },
    "reverb_hall": {
        "description": "Hall reverb with large size and long decay",
        "parameters": [
            {"name": "Size", "value": 0.7},
            {"name": "Decay", "value": 3000},
            {"name": "Diffusion", "value": 0.7},
            {"name": "Dry/Wet", "value": 0.35},
        ],
    },
    "reverb_plate": {
        "description": "Plate reverb with classic metallic character",
        "parameters": [
            {"name": "Size", "value": 0.5},
            {"name": "Decay", "value": 1500},
            {"name": "Diffusion", "value": 0.8},
            {"name": "Dry/Wet", "value": 0.4},
        ],
    },
    "reverb_ambient": {
        "description": "Ambient reverb with large size and very long decay",
        "parameters": [
            {"name": "Size", "value": 0.8},
            {"name": "Decay", "value": 6000},
            {"name": "Diffusion", "value": 0.5},
            {"name": "Dry/Wet", "value": 0.5},
        ],
    },
    "delay_slap": {
        "description": "Short slap delay for rhythmic effect",
        "parameters": [
            {"name": "Time", "value": 100},
            {"name": "Feedback", "value": 0.2},
            {"name": "Dry/Wet", "value": 0.3},
        ],
    },
    "delay_echo": {
        "description": "Medium echo delay for atmospheric effect",
        "parameters": [
            {"name": "Time", "value": 300},
            {"name": "Feedback", "value": 0.4},
            {"name": "Dry/Wet", "value": 0.4},
        ],
    },
    "delay_long": {
        "description": "Long delay with high feedback for spacious effect",
        "parameters": [
            {"name": "Time", "value": 500},
            {"name": "Feedback", "value": 0.6},
            {"name": "Dry/Wet", "value": 0.35},
        ],
    },
    "delay_ping_pong": {
        "description": "Ping pong delay for stereo movement",
        "parameters": [
            {"name": "Time", "value": 250},
            {"name": "Feedback", "value": 0.5},
            {"name": "Dry/Wet", "value": 0.4},
        ],
    },
    "filter_lowpass": {
        "description": "Low pass filter for removing high frequencies",
        "parameters": [
            {"name": "Cutoff", "value": 1000},
            {"name": "Resonance", "value": 0.4},
            {"name": "Dry/Wet", "value": 1.0},
        ],
    },
    "filter_highpass": {
        "description": "High pass filter for removing low frequencies",
        "parameters": [
            {"name": "Cutoff", "value": 500},
            {"name": "Resonance", "value": 0.3},
            {"name": "Dry/Wet", "value": 1.0},
        ],
    },
    "filter_bandpass": {
        "description": "Band pass filter for isolating frequency range",
        "parameters": [
            {"name": "Cutoff", "value": 800},
            {"name": "Resonance", "value": 0.7},
            {"name": "Dry/Wet", "value": 1.0},
        ],
    },
    "filter_notch": {
        "description": "Notch filter for removing specific frequency",
        "parameters": [
            {"name": "Cutoff", "value": 1200},
            {"name": "Resonance", "value": 0.8},
            {"name": "Dry/Wet", "value": 1.0},
        ],
    },
}
