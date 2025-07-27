# Device Parameter Categories
PARAMETER_CATEGORIES = {
    "essential": [],
    "modulation": [],
    "effects": [],
    "filters": [],
    "other": []
}

# Parameter Keywords for Categorization
ESSENTIAL_KEYWORDS = ["dry/wet", "mix", "volume", "gain", "level", "amount"]
MODULATION_KEYWORDS = ["lfo", "env", "envelope", "mod", "rate", "depth"]
EFFECTS_KEYWORDS = ["reverb", "delay", "chorus", "flanger", "phaser", "distortion"]
FILTER_KEYWORDS = ["filter", "freq", "frequency", "cutoff", "resonance", "q"]

# Device-specific parameter name priorities
REVERB_PARAM_NAMES = ["dry/wet", "mix", "wet", "amount", "level"]

# Parameter Suggestions Structure
PARAMETER_SUGGESTIONS_STRUCTURE = {
    "essential": [],
    "creative": [],
    "advanced": []
}

# Device-Specific Parameter Suggestions
DEVICE_SUGGESTIONS = {
    # Reverb devices
    'reverb': {
        'essential': ['dry/wet', 'room size', 'decay time'],
        'creative': ['pre delay', 'damping', 'diffusion'],
        'advanced': ['early reflections', 'chorus', 'spin']
    },
    # Delay devices  
    'delay': {
        'essential': ['dry/wet', 'time', 'feedback'],
        'creative': ['filter freq', 'filter type', 'ping pong'],
        'advanced': ['repitch', 'gate', 'ducking']
    },
    # Filter devices
    'filter': {
        'essential': ['frequency', 'resonance', 'type'],
        'creative': ['drive', 'env amount', 'lfo amount'],
        'advanced': ['morph', 'shaper', 'lfo rate']
    },
    # Compressor devices
    'compressor': {
        'essential': ['ratio', 'threshold', 'attack', 'release'],
        'creative': ['knee', 'makeup', 'dry/wet'],
        'advanced': ['lookahead', 'peak/rms', 'env']
    },
    # EQ devices
    'eq': {
        'essential': ['1 frequency a', '2 frequency a', '3 frequency a'],
        'creative': ['1 gain a', '2 gain a', '3 gain a'],
        'advanced': ['1 resonance a', '2 resonance a', '3 resonance a']
    }
}

# Device Type Keywords for Matching
DEVICE_TYPE_KEYWORDS = {
    'reverb': ['reverb'],
    'delay': ['delay', 'echo'],
    'filter': ['filter', 'autofilter'],
    'compressor': ['compressor', 'limiter'],
    'eq': ['eq', 'equalizer']
}

# Device Presets Configurations
DEVICE_PRESETS = {
    # Reverb presets
    'warm_reverb': {
        'description': 'Warm, medium-sized reverb',
        'parameters': [
            {'type': 'reverb', 'value': 0.4},
            {'name': 'Room Size', 'value': 0.6},
            {'name': 'Damping', 'value': 0.3}
        ]
    },
    'hall_reverb': {
        'description': 'Large hall reverb',
        'parameters': [
            {'type': 'reverb', 'value': 0.6},
            {'name': 'Room Size', 'value': 0.9},
            {'name': 'Damping', 'value': 0.2}
        ]
    },
    'plate_reverb': {
        'description': 'Classic plate reverb',
        'parameters': [
            {'type': 'reverb', 'value': 0.5},
            {'name': 'Room Size', 'value': 0.4},
            {'name': 'Damping', 'value': 0.7}
        ]
    },
    
    # Delay presets
    'short_delay': {
        'description': 'Short slapback delay',
        'parameters': [
            {'type': 'delay', 'value': 0.3},
            {'name': 'Time', 'value': 0.1},  # ~100ms
            {'name': 'Feedback', 'value': 0.2}
        ]
    },
    'echo_delay': {
        'description': 'Medium echo delay',
        'parameters': [
            {'type': 'delay', 'value': 0.4},
            {'name': 'Time', 'value': 0.25},  # ~250ms
            {'name': 'Feedback', 'value': 0.4}
        ]
    },
    'long_delay': {
        'description': 'Long atmospheric delay',
        'parameters': [
            {'type': 'delay', 'value': 0.5},
            {'name': 'Time', 'value': 0.5},  # ~500ms
            {'name': 'Feedback', 'value': 0.6}
        ]
    },
    
    # Filter presets
    'low_pass_filter': {
        'description': 'Warm low-pass filter',
        'parameters': [
            {'type': 'cutoff', 'value': 0.6},  # ~2kHz
            {'type': 'resonance', 'value': 0.3}
        ]
    },
    'high_pass_filter': {
        'description': 'Clean high-pass filter',
        'parameters': [
            {'type': 'cutoff', 'value': 0.2},  # ~200Hz
            {'type': 'resonance', 'value': 0.1}
        ]
    },
    'resonant_filter': {
        'description': 'High resonance filter sweep',
        'parameters': [
            {'type': 'cutoff', 'value': 0.5},
            {'type': 'resonance', 'value': 0.8}
        ]
    },
    
    # Compressor presets
    'vocal_compressor': {
        'description': 'Gentle vocal compression',
        'parameters': [
            {'name': 'Ratio', 'value': 0.3},  # 3:1
            {'name': 'Threshold', 'value': 0.7},
            {'name': 'Attack', 'value': 0.2},
            {'name': 'Release', 'value': 0.4}
        ]
    },
    'drum_compressor': {
        'description': 'Punchy drum compression',
        'parameters': [
            {'name': 'Ratio', 'value': 0.6},  # 6:1
            {'name': 'Threshold', 'value': 0.5},
            {'name': 'Attack', 'value': 0.1},
            {'name': 'Release', 'value': 0.2}
        ]
    }
}

# Preset Categories with Descriptions
PRESET_CATEGORIES = {
    "reverb": {
        "warm_reverb": "Warm, medium-sized reverb",
        "hall_reverb": "Large hall reverb",
        "plate_reverb": "Classic plate reverb"
    },
    "delay": {
        "short_delay": "Short slapback delay",
        "echo_delay": "Medium echo delay",
        "long_delay": "Long atmospheric delay"
    },
    "filter": {
        "low_pass_filter": "Warm low-pass filter",
        "high_pass_filter": "Clean high-pass filter",
        "resonant_filter": "High resonance filter sweep"
    },
    "compressor": {
        "vocal_compressor": "Gentle vocal compression",
        "drum_compressor": "Punchy drum compression"
    }
}

# EQ Presets Configurations
EQ_PRESETS = {
    "low_cut": {
        "description": "High-pass filter to remove low frequencies",
        "bands": [
            {"band": 0, "frequency": 80, "gain": 0, "q": 0.7, "type": "low_cut"}
        ]
    },
    "high_cut": {
        "description": "Low-pass filter to remove high frequencies",
        "bands": [
            {"band": 7, "frequency": 8000, "gain": 0, "q": 0.7, "type": "high_cut"}
        ]
    },
    "low_shelf": {
        "description": "Boost/cut low frequencies with shelf",
        "bands": [
            {"band": 1, "frequency": 200, "gain": 3, "q": 0.7, "type": "low_shelf"}
        ]
    },
    "high_shelf": {
        "description": "Boost/cut high frequencies with shelf",
        "bands": [
            {"band": 6, "frequency": 5000, "gain": 2, "q": 0.7, "type": "high_shelf"}
        ]
    },
    "bell": {
        "description": "Bell curve EQ for mid frequencies",
        "bands": [
            {"band": 3, "frequency": 1000, "gain": 3, "q": 1.0, "type": "bell"}
        ]
    },
    "notch": {
        "description": "Notch filter to remove specific frequency",
        "bands": [
            {"band": 4, "frequency": 2000, "gain": -12, "q": 5.0, "type": "notch"}
        ]
    },
    "flat": {
        "description": "Reset all bands to flat response",
        "bands": [
            {"band": i, "frequency": 1000, "gain": 0, "q": 0.7, "type": "flat"}
            for i in range(8)
        ]
    }
}