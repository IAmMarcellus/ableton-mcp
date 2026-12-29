"""Stable surfaces used by the Remote Script. Live provides these objects at runtime."""

from collections.abc import Sequence
from typing import SupportsInt

class CuePoint:
    name: str
    time: float
    def jump(self) -> None: ...

class Parameter:
    name: str
    value: float
    min: float
    max: float
    is_enabled: bool
    is_quantized: bool
    value_items: Sequence[object]

class Mixer:
    volume: Parameter
    panning: Parameter
    sends: Sequence[Parameter]

class Device:
    name: str
    class_name: str
    parameters: Sequence[Parameter]
    can_have_drum_pads: bool
    can_have_chains: bool
    presets: Sequence[object]
    selected_preset_index: SupportsInt

Note = tuple[int, float, float, int, bool]

class Clip:
    end_marker: float
    loop_end: float
    looping: bool
    def get_notes(
        self, time: float, pitch: int, span: float, pitch_span: int
    ) -> Sequence[Note]: ...
    def set_notes(self, notes: Sequence[Note]) -> None: ...
    def remove_notes_extended(
        self, pitch: int, pitch_span: int, time: float, span: float
    ) -> None: ...
    def delete(self) -> None: ...
    name: str
    length: float
    is_midi_clip: bool
    is_audio_clip: bool
    is_playing: bool
    is_recording: bool
    color: int
    start_time: float
    def stop(self) -> None: ...

class ClipSlot:
    has_clip: bool
    clip: Clip | None
    def create_clip(self, length: float) -> None: ...
    def fire(self) -> None: ...
    def stop(self) -> None: ...

class RoutingOption:
    display_name: str

class Track:
    current_monitoring_state: int
    input_routing_type: RoutingOption
    input_routing_channel: RoutingOption
    available_input_routing_types: Sequence[RoutingOption]
    available_input_routing_channels: Sequence[RoutingOption]
    def create_midi_clip(self, start: float, length: float) -> Clip | None: ...
    def duplicate_clip_to_arrangement(self, clip: Clip, destination: float) -> None: ...
    def delete_clip(self, clip: Clip) -> None: ...
    name: str
    arm: bool
    can_be_armed: bool
    mute: bool
    solo: bool
    has_audio_input: bool
    has_midi_input: bool
    mixer_device: Mixer
    devices: Sequence[Device]
    clip_slots: Sequence[ClipSlot]
    arrangement_clips: Sequence[Clip]
    group_track: Track | None
    grouped_tracks: Sequence[Track]
    is_grouped: bool
    is_group_track: bool
    def delete_device(self, index: int) -> None: ...

class SongView:
    selected_track: Track
    selected_device: Device
    highlighted_clip_slot: ClipSlot
    detail_clip: Clip | None

class Song:
    name: str
    file_path: object
    tempo: float
    signature_numerator: int
    signature_denominator: int
    is_playing: bool
    current_song_time: float
    loop_start: float
    loop_length: float
    loop: bool
    session_automation_record: bool
    master_track: Track
    tracks: Sequence[Track]
    return_tracks: Sequence[Track]
    scenes: Sequence[object]
    cue_points: Sequence[CuePoint]
    view: SongView
    def jump_by(self, beats: float) -> None: ...
    def start_playing(self) -> None: ...
    def stop_playing(self) -> None: ...
    def continue_playing(self) -> None: ...
    def create_scene(self, index: int) -> None: ...
    def create_audio_track(self, index: int) -> None: ...
    def create_midi_track(self, index: int) -> None: ...
    def create_return_track(self) -> None: ...
    def group_track(self, tracks: Sequence[Track]) -> Track: ...
    def group_tracks(self, tracks: Sequence[Track]) -> Track: ...
    def ungroup_track(self, track: Track) -> Sequence[Track]: ...
    def ungroup_tracks(self, track: Track) -> Sequence[Track]: ...

class Browser:
    def load_item(self, item: object) -> None: ...

class ApplicationView:
    def show_view(self, name: str) -> None: ...

class Application:
    browser: Browser
    view: ApplicationView
