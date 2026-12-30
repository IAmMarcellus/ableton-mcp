"""Offline guards, verification and host behaviour on the registered production commands."""

import json
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import Mock

import pytest

from AbletonMCP_Remote_Script.production import HANDLERS, guard_arrangement_delete
from AbletonMCP_Remote_Script.production_core import EditError, token, verified
from AbletonMCP_Remote_Script.production_mixer import native_value


def run(s, command, **p):
    result = HANDLERS[command](s, p)
    if not isinstance(result, dict):
        for _ in range(500):
            try:
                assert next(result) is None
            except StopIteration as done:
                result = done.value
                break
    assert isinstance(result, dict)
    json.dumps(result, allow_nan=False)
    return result


def parameter(name="Volume", value=0.5, low=0.0, high=1.0):
    return Obj(
        name=name,
        value=value,
        min=low,
        max=high,
        is_enabled=True,
        str_for_value=lambda v: f"{(v - 0.8) * 50:.3f} dB",
    )


def track(name="Kick"):
    mixer = Obj(volume=parameter(), panning=parameter("Pan", 0, -1), sends=[parameter("A")])
    note = Obj(
        note_id=8,
        pitch=40,
        velocity=110,
        start_time=0.0,
        duration=0.25,
        probability=0.8,
        mute=False,
    )
    clip = Obj(
        name="One",
        is_midi_clip=True,
        is_audio_clip=False,
        notes=[note],
        start_time=0.0,
        end_time=4.0,
        length=4.0,
    )
    clip.get_all_notes_extended = lambda: deepcopy(clip.notes)
    clip.apply_note_modifications = lambda notes: setattr(clip, "notes", notes)
    return Obj(
        name=name,
        mixer_device=mixer,
        arm=False,
        can_be_armed=True,
        mute=False,
        solo=False,
        clip_slots=[Obj(has_clip=True, clip=clip), Obj(has_clip=False)],
        arrangement_clips=[clip],
        devices=[],
        has_audio_input=False,
        has_midi_input=True,
        output_meter_left=0.25,
    )


@pytest.fixture
def s():
    song = Obj(
        tracks=[track(), track("Bass")],
        return_tracks=[track("Reverb")],
        master_track=track("Master"),
        scenes=[Obj(name="One")],
        cue_points=[],
        tempo=110,
        signature_numerator=7,
        signature_denominator=8,
        metronome=False,
        stop_all_clips=Mock(),
        current_song_time=1.0,
        is_playing=False,
    )
    app = Obj(view=Mock(), browser=Obj())
    return Obj(_song=song, _production_instance="instance1", application=lambda: app)


def test_missing_stale_and_evicted_track_id_fail_without_writes(s):
    args = {"track_index": 0, "solo": True}
    with pytest.raises(EditError, match="target_id"):
        run(s, "set_track_mixer", **args)
    key = run(s, "get_target_identity", track_index=0)["target_id"]
    s._song.tracks[0] = track()
    with pytest.raises(EditError, match="target_id"):
        run(s, "set_track_mixer", **args, target_id=key)
    key = token(s, s._song.tracks[0])
    for _ in range(4096):
        token(s, Obj())
    with pytest.raises(EditError, match="target_id"):
        run(s, "set_track_mixer", **args, target_id=key)
    key = token(s, s._song.tracks[0])
    s._production_instance = "instance2"
    with pytest.raises(EditError, match="target_id"):
        run(s, "set_track_mixer", **args, target_id=key)
    assert not s._song.tracks[0].solo


def test_rollback_and_cancellation_restore_original_properties():
    obj = Obj(a=1, b=2)
    op = verified([(obj, "a", 10), (obj, "b", 20)], dict)
    next(op)
    obj.b = 17
    next(op)
    with pytest.raises(EditError, match="Readback") as error:
        next(op)
    assert error.value.details["rollback_complete"]
    assert (obj.a, obj.b) == (1, 2)
    op = verified([(obj, "a", 11)], dict)
    next(op)
    op.close()
    assert obj.a == 1


def test_guarded_mixer_and_routing(s):
    target = s._song.tracks[0]
    s._song.return_tracks[0].solo = True
    key = run(s, "get_mixer_state", track_index=0)["target_id"]
    with pytest.raises(ValueError, match="send_index"):
        run(s, "set_track_mixer", track_index=0, target_id=key, panning=0.4, sends={"2": 0.2})
    assert target.mixer_device.panning.value == 0
    out = run(
        s,
        "set_track_mixer",
        track_index=0,
        target_id=key,
        volume_db=-6,
        panning=0.25,
        solo=True,
        exclusive_solo=True,
        sends={"0": 0.2},
        mute=False,
        arm=True,
    )
    assert out["volume_db"] == pytest.approx(-6, abs=0.001)
    assert out["output_meter_left"] == 0.25 and out["arm"]
    assert target.solo and not s._song.return_tracks[0].solo
    assert out["sends"][0]["value"] == 0.2
    assert (
        run(s, "get_mixer_state", track_index=2)["target_id"]
        == run(s, "get_mixer_state", track_index=0, track_type="return")["target_id"]
    )
    master = run(s, "get_mixer_state", track_type="master")
    result = run(
        s,
        "set_track_mixer",
        target_id=master["target_id"],
        track_type="master",
        track_index=0,
        volume_db="silence",
    )
    assert result["silence"] and result["volume_db"] is None
    target.available_output_routing_types = [Obj(display_name=name) for name in ("A", "B")]
    target.output_routing_type = target.available_output_routing_types[0]
    with pytest.raises(ValueError, match="reread"):
        run(
            s,
            "set_track_routing",
            track_index=0,
            target_id=key,
            output_type="B",
            output_channel="1/2",
        )
    assert target.output_routing_type.display_name == "A"
    result = run(s, "set_track_routing", track_index=0, target_id=key, output_type="B")
    assert result["output_type"] == "B" and result["available_output_types"] == ["A", "B"]


def test_song_and_locator_state(s):
    with pytest.raises(ValueError, match="denominator"):
        run(s, "set_song_settings", tempo=130, signature_denominator=9)
    assert run(s, "get_transport")["tempo"] == 110
    assert run(s, "set_song_settings", tempo=135, metronome=True)["metronome"]
    song = s._song
    song.set_or_delete_cue = lambda: song.cue_points.append(
        Obj(time=song.current_song_time, name="")
    )
    assert run(s, "create_locator", time=7.0, name="Verse")["created"]
    assert song.current_song_time == 1
    assert not run(s, "create_locator", time=7.0, name="Chorus")["created"]
    assert len(song.cue_points) == 1
    cue = run(s, "get_locators")["locators"][0]
    run(s, "jump_to_cue", cue_index=0, cue_id=cue["cue_id"])
    assert song.current_song_time == 7.0
    assert run(s, "stop_all_clips") == {"stop_requested": True}
    song.stop_all_clips.assert_called_once()
    run(s, "switch_to_arrangement_view")
    s.application().view.show_view.assert_called_once_with("Arranger")


def test_track_compound_creation_cleanup_and_scene(s):
    song = s._song

    def insert(pos):
        t = track("New")
        t.clip_slots = [
            Obj(has_clip=False, create_clip=Mock(side_effect=ValueError("invalid length")))
        ]
        song.tracks.insert(pos, t)

    song.create_midi_track = insert
    song.delete_track = song.tracks.pop
    with pytest.raises(EditError, match="invalid length") as error:
        run(
            s,
            "edit_structure",
            action="create_track",
            index=1,
            kind="midi",
            clip_length=4,
            name="Piano",
        )
    assert error.value.details["rollback_complete"]
    assert [t.name for t in song.tracks] == ["Kick", "Bass"]
    run(s, "edit_structure", action="create_track", index=1, kind="midi", name="Piano")
    assert [t.name for t in song.tracks] == ["Kick", "Piano", "Bass"]
    song.create_scene = lambda i: song.scenes.append(Obj(name=""))
    song.duplicate_scene = lambda i: song.scenes.insert(i + 1, deepcopy(song.scenes[i]))
    song.delete_scene = song.scenes.pop
    scene = run(s, "edit_structure", action="create_scene", name="Build")
    assert scene["scene_id"] == run(s, "get_structure", offset=1, limit=1)["scenes"][0]["scene_id"]
    run(
        s,
        "edit_structure",
        action="rename_scene",
        scene_index=1,
        scene_id=scene["scene_id"],
        name="Drop",
    )
    run(s, "edit_structure", action="duplicate_scene", scene_index=1, scene_id=scene["scene_id"])
    run(s, "edit_structure", action="delete_scene", scene_index=1, scene_id=scene["scene_id"])
    assert [c.name for c in song.scenes] == ["One", "Drop"]


def test_clip_duplicate_delete_and_audio_file(s, tmp_path: Path):
    t = s._song.tracks[0]
    source, destination = t.clip_slots

    def duplicate(slot):
        slot.clip = deepcopy(source.clip)
        slot.has_clip = True

    source.duplicate_clip_to = duplicate
    ids = run(s, "get_target_identity", track_index=0, clip_index=0)
    args = {
        "track_index": 0,
        "clip_index": 0,
        "target_id": ids["target_id"],
        "clip_id": ids["clip_id"],
    }
    dest = run(s, "get_target_identity", track_index=0, clip_index=1)
    copied = run(
        s,
        "edit_structure",
        action="duplicate_clip",
        destination_index=1,
        destination_slot_id=dest["slot_id"],
        **args,
    )
    assert destination.clip is not source.clip
    destination.delete_clip = lambda: setattr(destination, "has_clip", False)
    assert copied["target_id"] == args["target_id"] and copied["slot_id"] == dest["slot_id"]
    args.update(clip_index=1, clip_id=copied["clip_id"])
    renamed = run(s, "edit_structure", action="rename_clip", name="Next", **args)
    for key in ("target_id", "slot_id", "clip_id", "clip_index"):
        assert renamed[key] == copied[key]
    run(s, "edit_structure", action="delete_clip", **args)
    assert not destination.has_clip
    t.has_audio_input, t.has_midi_input = True, False
    path = tmp_path / "fixture.wav"
    path.write_bytes(b"offline mock")

    def load(filename):
        assert filename == str(path)
        destination.has_clip = True
        destination.clip = Obj(name="Fixture", length=2.0, is_audio_clip=True)

    destination.create_audio_clip = load
    audio = {
        "track_index": 0,
        "clip_index": 1,
        "target_id": ids["target_id"],
        "slot_id": dest["slot_id"],
        "path": str(path),
    }
    imported = run(s, "create_audio_clip", **audio)
    assert imported["is_audio_clip"]
    actual = run(s, "get_target_identity", track_index=0, clip_index=1)
    for key in ("target_id", "slot_id", "clip_id"):
        assert imported[key] == actual[key]
    assert imported["clip_index"] == actual["clip"]["clip_index"]
    with pytest.raises(ValueError, match="occupied"):
        run(s, "create_audio_clip", **audio)


@pytest.mark.parametrize("location", ["session", "arrangement"])
def test_extended_note_preflight_ids_rollback_and_addition(s, location, monkeypatch):
    addr = {"location": location, "track_index": 0, "clip_index": 0}
    info = run(s, "get_addressed_notes", **addr)
    clip = s._song.tracks[0].clip_slots[0].clip
    addr.update(target_id=info["target_id"], clip_id=info["clip_id"])
    assert info["notes"][0]["time"] == 0.0
    if location == "arrangement":
        guard_arrangement_delete(s, addr)
    with pytest.raises(EditError, match="note_id"):
        run(
            s,
            "modify_notes",
            **addr,
            notes=[{"note_id": 8, "velocity": 1}, {"note_id": 19, "velocity": 2}],
        )
    assert clip.notes[0].velocity == 110
    run(s, "modify_notes", **addr, notes=[{"note_id": 8, "pitch": 72, "time": 1}])
    assert clip.notes[0].probability == 0.8 and clip.notes[0].pitch == 72
    monkeypatch.setitem(sys.modules, "Live", Obj(Clip=Obj(MidiNoteSpecification=Obj)))

    def add(notes):
        for note in notes:
            note.note_id = 10
            clip.notes.append(note)

    clip.add_new_notes = add
    result = run(
        s,
        "add_extended_notes",
        **addr,
        notes=[{"time": 1, "duration": 2, "pitch": 40, "velocity": 1, "probability": 0.15}],
    )
    assert result["added_ids"] == [10] and clip.notes[1].probability == 0.15
    clip.midi_clip_type = 1
    with pytest.raises(EditError, match="piano-roll"):
        run(s, "modify_notes", **addr, notes=[{"note_id": 8, "velocity": 1}])


def test_snapshot_overview_and_sync_reports(s):
    song = s._song
    song.tracks[0].arrangement_clips.extend(
        [Obj(start_time=3.5, end_time=5.0), Obj(start_time=6.0, end_time=7.0)]
    )
    summary = run(s, "get_tracks_overview", offset=1, limit=1)
    assert summary["tracks"][0]["name"] == "Bass"
    report = run(s, "check_arrangement_sync")
    assert report["bar_beats"] == 3.5 and report["off_grid"] == 1
    assert report["overlaps"] == 1 and report["gaps"] == 1 and not report["in_sync"]
    snapshot = run(s, "get_session_snapshot", include_notes=True)
    assert snapshot["tracks"][0]["clip_slots"][0]["clip"]["notes"][0]["note_id"] == 8
    assert (
        snapshot["master_track"]["name"] == "Master"
        and snapshot["return_tracks"][0]["name"] == "Reverb"
    )
    del song.tracks[0].arrangement_clips
    assert run(s, "check_arrangement_sync")["in_sync"] is None


def test_nested_rack_parameter_and_simpler(s):
    channel = track()
    freq = parameter("Frequency", 400, 20, 20000)
    freq.str_for_value = lambda v: f"{v} Hz"
    mix = parameter("Dry/Wet")
    child = Obj(
        name="Simpler",
        class_name="OriginalSimpler",
        parameters=[freq, mix],
        voices=8,
        retrigger=False,
        playback_mode=0,
    )
    channel.devices.append(child)
    rack = Obj(
        name="Rack",
        class_name="InstrumentGroupDevice",
        parameters=[],
        chains=[channel],
        can_have_chains=True,
        macro_map=Mock(),
        rename_macro=Mock(),
        macros_mapped=[True],
    )
    s._song.tracks[0].devices = [rack]
    chain = run(s, "get_device_chain", track_index=0)
    parent = run(s, "get_rack", track_index=0, device_path=[0])
    base = {
        "track_index": 0,
        "target_id": chain["target_id"],
        "device_path": [0],
        "device_id": parent["device_id"],
    }
    run(
        s,
        "set_rack_chain",
        **base,
        chain_index=0,
        chain_id=parent["chains"][0]["chain_id"],
        mute=True,
    )
    assert channel.mute
    assert run(s, "map_rack_magnitude", **base)["mapped"] == 1
    rack.macro_map.assert_called_once_with(0, mix)
    data = parent["chains"][0]["devices"][0]
    base.update(device_id=data["device_id"], device_path=data["device_path"])
    assert run(s, "get_simpler", **base)["voices"] == 8
    assert run(s, "edit_simpler", **base, voices=4)["voices"] == 4
    param_id = data["parameters"][0]["parameter_id"]
    run(
        s,
        "set_device_parameter_value",
        **base,
        parameter_index=0,
        parameter_id=param_id,
        display_value="1 kHz",
    )
    assert freq.value == pytest.approx(1000, rel=0.001)
    with pytest.raises(EditError, match="parameter_id"):
        run(
            s,
            "set_device_parameter_value",
            **base,
            parameter_index=0,
            parameter_id="gone",
            value=120,
        )
    freq.str_for_value = lambda v: f"{abs(v - 12000)} Hz"
    with pytest.raises(ValueError, match="Ambiguous"):
        native_value(freq, "1 kHz")


def test_browser_yields_and_loads_first_kit(s):
    kit = Obj(name="Rock", uri="query:Drums#Rock", is_loadable=True)
    folder = Obj(name="Kits", children=[Obj(name="Other"), kit])
    s.application().browser.drums = Obj(
        name="Drums", children=[folder] + [Obj(name="Pad") for _ in range(50)]
    )
    result = run(s, "search_browser", category="drums", query="rock")
    assert result["results"][0]["path"] == "drums/Kits/Rock"
    assert run(s, "search_browser", query="pad", max_nodes=2)["reason"] == "node_limit"
    assert (
        run(s, "get_browser_folders", path="drums")["folders"][0]["children"][0]["name"] == "Kits"
    )
    s._get_browser_uri_cache = Mock(return_value={})
    from tests.helpers.live import immediate

    s._load_browser_item = Mock(side_effect=lambda *a, **kw: immediate({"loaded": True}))
    result = run(s, "load_drum_kit", track_index=0, rack_uri="rack", kit_path="drums/kits")
    assert result["kit_name"] == "Rock"
    assert [args.args[1] for args in s._load_browser_item.call_args_list] == ["rack", kit.uri]


@pytest.mark.parametrize("location", ["session", "arrangement"])
def test_step_sequencer_rejects_legacy_clear_and_add(s, location):
    from AbletonMCP_Remote_Script.commands.notes import NotesMixin

    surface = NotesMixin()
    surface._song = s._song
    clip = s._song.tracks[0].clip_slots[0].clip
    clip.midi_clip_type = 1
    clip.remove_notes_extended = Mock()
    clip.set_notes = Mock()
    add = (
        surface._add_notes_to_clip
        if location == "session"
        else surface._add_notes_to_arrangement_clip
    )
    clear = (
        surface._remove_notes_extended
        if location == "session"
        else surface._remove_arrangement_clip_notes
    )
    with pytest.raises(EditError, match="piano-roll"):
        add(0, 0, [])
    with pytest.raises(EditError, match="piano-roll"):
        clear(0, 0, 0, 4, 0, 128)
    clip.remove_notes_extended.assert_not_called()
    clip.set_notes.assert_not_called()
