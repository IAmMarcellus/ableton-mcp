---
trigger: always_on
---

## Important Notes

- **Musical Time**: 1.0 = 1 bar, 0.5 = 1/8 note, 0.25 = 1/16 note, 4.0 = 4 bars
- **MIDI Pitches**: 36=C1 (kick), 38=D1 (snare), 42=F#1 (hihat), 48=C2, 60=C3 (Middle C), 72=C4
- **Parameters**: 0.0-1.0 normalized (0.0=-inf dB, 0.85≈0dB, 1.0=+6dB for volume)
- **Return tracks**: Use negative indices (-1=first return, -2=second return)
- **Track indices**: Always 0-based, use get_info to verify track exists
- **Errors**: Always check Ableton is running with Remote Script active first

## Common Device URIs

```
# Instruments
"query:Synths#Analog" - Analog synth
"query:Synths#Operator" - FM synth
"query:Synths#Simpler" - Sampler device
"query:Drums#Drum Rack" - Empty drum rack

# Effects
"query:AudioFx#Reverb" - Reverb
"query:AudioFx#Delay" - Delay
"query:AudioFx#Auto Filter" - Filter
"query:AudioFx#Compressor" - Compressor
"query:AudioFx#EQ Eight" - 8-band EQ
"query:AudioFx#Chorus" - Chorus
"query:AudioFx#Saturator" - Saturation

# MIDI Effects
"query:MidiFx#Arpeggiator" - Arpeggiator
"query:MidiFx#Chord" - Chord generator
"query:MidiFx#Scale" - Scale device
```

## Common Parameter Names

```
# Universal
"Device On", "Dry/Wet", "Volume", "Pan"

# EQ Eight
"1 Frequency A", "1 Gain A", "1 Resonance A", "1 Filter Type A"
(Bands 1-8, replace number)

# Reverb
"Dry/Wet", "PreDelay", "Decay Time", "Room Size", "Diffusion"

# Compressor
"Threshold", "Ratio", "Attack", "Release", "Output Gain", "Knee"

# Filter
"Frequency", "Resonance", "Filter Type", "Drive", "Envelope Amount"
```

## Complete Workflows

### Build a Basic Track
```python
# 1. Create and setup track
track_creation(track_type="midi", name="Lead")
browser_loading(action="load_instrument_or_effect", params={
    "track_index": 0,
    "uri": "query:Synths#Analog"
})

# 2. Create pattern
clip_management(action="create", track_index=0, clip_index=0, params={"length": 4.0})
notes_management(action="add_notes", track_index=0, clip_index=0, params={
    "notes": [
        {"pitch": 60, "start": 0.0, "length": 0.5, "velocity": 100},
        {"pitch": 64, "start": 0.5, "length": 0.5, "velocity": 90},
        {"pitch": 67, "start": 1.0, "length": 1.0, "velocity": 80},
        {"pitch": 72, "start": 2.0, "length": 2.0, "velocity": 100}
    ]
})

# 3. Add effects
browser_loading(action="load_instrument_or_effect", params={
    "track_index": 0,
    "uri": "query:AudioFx#Reverb"
})
device_effects(action="set_reverb_amount", track_index=0, device_index=1, params={"amount": 0.3})

# 4. Play
clip_management(action="fire", track_index=0, clip_index=0)
```

### Setup Send Effect
```python
# 1. Create return with reverb
track_creation(track_type="return", name="Hall Reverb")
browser_loading(action="load_instrument_or_effect", params={
    "track_index": -1,
    "uri": "query:AudioFx#Reverb"
})

# 2. Configure reverb
device_parameters(action="set", track_index=-1, device_index=0, params={
    "parameter_name": "Decay Time",
    "value": 0.7
})

# 3. Send from tracks
routing_management(action="set_send", track_index=0, params={"send_index": 0, "level": 0.3})
routing_management(action="set_send", track_index=1, params={"send_index": 0, "level": 0.2})
```

### Create Drum Pattern
```python
# 1. Setup
track_creation(track_type="midi", name="Drums")
browser_loading(action="load_drum_kit", params={
    "track_index": 0,
    "rack_uri": "query:Drums#Drum Rack",
    "kit_path": "808 Core Kit"
})

# 2. Create pattern
clip_management(action="create", track_index=0, clip_index=0, params={"length": 1.0})
notes_management(action="add_notes", track_index=0, clip_index=0, params={
    "notes": [
        # Kick on 1 and 3
        {"pitch": 36, "start": 0.0, "length": 0.1, "velocity": 127},
        {"pitch": 36, "start": 0.5, "length": 0.1, "velocity": 100},
        # Snare on 2 and 4
        {"pitch": 38, "start": 0.25, "length": 0.1, "velocity": 100},
        {"pitch": 38, "start": 0.75, "length": 0.1, "velocity": 100},
        # Hi-hats
        {"pitch": 42, "start": 0.0, "length": 0.1, "velocity": 80},
        {"pitch": 42, "start": 0.125, "length": 0.1, "velocity": 60},
        {"pitch": 42, "start": 0.25, "length": 0.1, "velocity": 80},
        {"pitch": 42, "start": 0.375, "length": 0.1, "velocity": 60}
    ]
})
```

## Best Practices

1. **Always verify state**: Use get_info actions before modifying
2. **Name everything**: Tracks, clips, and returns should have descriptive names
3. **Group related tracks**: Use track_management group action for organization
4. **Use sends for effects**: Create return tracks for reverb/delay instead of adding to each track
5. **Check device order**: Effects are processed in order, device_index matters
6. **Save presets**: Use eq_control apply_preset for consistent sound
7. **Musical timing**: Align notes to grid (0.0, 0.25, 0.5, 0.75 for 16th notes)

## Common Issues

1. "Ableton not connected" - Ensure Ableton Live is running with Remote Script active
2. "Invalid track index" - Check track exists with track_management(action="get_info")
3. "No clip in slot" - Create clip before adding notes
4. "Device not found" - Verify device_index and that device loaded successfully
5. "Parameter not found" - Use exact parameter names from device_parameters(action="get")
6. "Could not access browser" - Wait for Ableton to fully load before using browser functions# Ableton MCP Server Integration Guide

## Overview
Control Ableton Live through 15 MCP tools. Ableton Live must be running with the AbletonMCP Remote Script active. All indices are 0-based.

## Tools Reference

### 1. session_control
Control global session. Actions: `get_info`, `set_tempo` (params: {"tempo": float}), `start_playback`, `stop_playback`

### 2. track_management  
Manage existing tracks. Actions: `get_info`, `set_name` (params: {"name": str}), `set_volume` (params: {"value": float}), `set_pan` (params: {"pan": float}), `arm`, `disarm`, `mute`, `unmute`, `solo`, `unsolo`, `group` (params: {"track_indices": [int]}), `ungroup`, `get_group_info`

### 3. track_creation
Create new tracks. Parameters: `track_type` ("midi"/"audio"/"return"), `name` (optional)

### 4. clip_management
Manage clips. Actions: `get_info`, `create` (params: {"length": float}), `fire`, `stop`, `set_name` (params: {"name": str}), `set_length` (params: {"length": float}), `set_loop` (params: {"loop": bool})

### 5. notes_management
MIDI note operations. Actions: `get_notes`, `add_notes` (params: {"notes": [{"pitch": int, "start": float, "length": float, "velocity": int}]}), `remove_notes` (params: {"from_time": float, "time_span": float, "from_pitch": int, "pitch_span": int}), `clear_notes`, `replace_notes`

### 6. routing_management
Configure routing/sends. Actions: `get_sends`, `set_send` (params: {"send_index": int, "level": float}), `get_routing_info`, `get_input_routing`, `set_input_routing` (params: {"input_type": str, "input_channel": int}), `set_sidechain` (params: {"device_index": int, "sidechain_track_index": int}), `get_sidechain` (params: {"device_index": int})

### 7. recording_control
Recording operations. Actions: `start`, `stop`, `get_status`, `get_recording_length`

### 8. device_parameters
Control device params. Actions: `get`, `set` (params: {"parameter_name": str, "value": float}), `get_common`, `set_by_type` (params: {"parameter_type": str, "value": float}), `search` (params: {"search_term": str}), `get_suggestions`, `set_macro` (params: {"macro_number": int, "value": float}), `set_musical`, `get_schema`, `get_musical_values`, `validate_musical_value`

### 9. device_effects
Quick effect controls. Actions: `set_reverb_amount` (params: {"amount": float}), `set_delay_time` (params: {"time_ms": float}), `set_filter_cutoff` (params: {"frequency": float})

### 10. eq_control
EQ Eight control. Actions: `set_band` (params: {"band_index": int, "frequency": float, "gain": float, "q": float, "filter_type": str}), `set_global` (params: {"scale": float, "mode": str, "oversampling": bool}), `apply_preset` (params: {"preset_type": str}), `apply_device_preset` (params: {"preset_name": str}), `get_available_presets`, `set_band_musical`

### 11. browser_navigation
Navigate browser. Actions: `get_tree` (params: {"category_type": str}), `get_items_at_path` (params: {"path": str})

### 12. browser_loading
Load from browser. Actions: `load_instrument_or_effect` (params: {"track_index": int, "uri": str}), `load_drum_kit` (params: {"track_index": int, "rack_uri": str, "kit_path": str})

### 13. clip_automation
Clip automation. Actions: `get_envelope`, `set_envelope`, `clear_envelope` (all need params: {"device_name": str, "parameter_name": str}, set_envelope also needs "envelope_points": [[time, value]])

### 14. arrangement_automation
Arrangement automation. Actions: `get`, `set`, `clear` (params like clip_automation), `draw_curve` (params: {"device_name": str, "parameter_name": str, "start_time": float, "end_time": float, "start_value": float, "end_value": float, "curve_type": str, "num_points": int}), `add_points`

### 15. automation_recording
Automation recording. Actions: `start` (params: {"track_index": int} optional), `stop`, `get_status`

## Key Patterns

### Creating a Track with Content
```python
track_creation(track_type="midi", name="Lead")
clip_management(action="create", track_index=0, clip_index=0, params={"length": 4.0})
notes_management(action="add_notes", track_index=0, clip_index=0, params={
    "notes": [{"pitch": 60, "start": 0.0, "length": 1.0, "velocity": 100}]
})
clip_management(action="fire", track_index=0, clip_index=0)
```

### Loading Devices
```python
browser_loading(action="load_instrument_or_effect", params={
    "track_index": 0,
    "uri": "query:AudioFx#Reverb"
})
```

### Parameter Control
```python
device_parameters(action="set", track_index=0, device_index=0, params={
    "parameter_name": "Dry/Wet",
    "value": 0.3
})
```

## Important Notes

- **Musical Time**: 1.0 = 1 bar, 0.25 = 1/16 note
- **MIDI**: Pitch 60 = Middle C
- **Parameters**: Usually 0.0-1.0 normalized
- **Return tracks**: Use negative indices (-1, -2, etc.)
- **Errors**: Check Ableton is running with Remote Script active

## Common Issues

1. "Ableton not connected" - Start Ableton Live
2. "Invalid index" - Check track/device exists
3. "No clip in slot" - Create clip first
4. Parameter names must match exactly - use `device_parameters(action="get")` to see names