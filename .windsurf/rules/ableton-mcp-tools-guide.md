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
6. "Could not access browser" - Wait for Ableton to fully load before using browser functions