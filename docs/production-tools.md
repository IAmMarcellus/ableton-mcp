# Production tools

## Check the connected set

Use your MCP client's tool list to discover `tool_contracts`. Its v1 catalog describes the public interface. A command appearing in that catalog does not establish that the installed Remote Script or Live version supports it.

1. Call `runtime_info` with `{"action":"status"}`. Check `script_version`, `legacy`, `policy_valid`, `available_actions`, `blocked_actions` and `offline`. The `offline` action can check optional dependencies without a set.
2. Call `project_state` with `{"action":"get_tracks_overview","params":{"limit":16}}`. Use `get_session_snapshot` for both views, returns, master, device chains and locators. Request `include_notes` and `include_params` only when needed. Read truncation flags and request another page with `offset`. An unavailable track or clip is unknown.
3. Read fresh identities before editing. Track, scene, clip, chain, device and parameter indices start at zero. Explicit `track_type` values are `track`, `return` and `master`. Use a return's own index and zero for master.

In a snapshot, `track_index` is local to its `track_type`. For older commands that take only a track number, use `global_track_index`. With eight regular tracks, the first return has local index 0 and global index 8. Clip mute state can be unknown.

Paging advances tracks, returns and scenes. Clip scans share a 768-entry budget per page, including empty slots, with up to 128 entries per view per track. Check each track's `clip_slots_truncated` and `arrangement_clips_truncated` flags. A missing or unavailable entry requires a targeted read. Only an available slot reporting `clip: null` confirms that the slot is empty.

For example, resolve the first Session slot of the second track with `project_state`.

```json
{"action":"get_target_identity","params":{"track_index":1,"clip_index":0,"location":"session"}}
```

For a rename, pass the returned IDs to `structure_management`. Replace both placeholders before calling it.

```json
{
  "action":"rename_clip",
  "params":{
    "track_index":1,
    "clip_index":0,
    "target_id":"<track ID>",
    "clip_id":"<clip ID>",
    "name":"Verse"
  }
}
```

Session clip duplication, rename and audio import return the owning track's `target_id` separately from `clip_id` and `slot_id`. If naming a newly created locator fails, the script removes it only while its identity and playhead position can be verified. Inspect the set if rollback is incomplete.

IDs expire on script reload, set change or eviction. Stop on a stale ID, a timeout or an incomplete rollback. Inspect the current set before deciding whether another edit is necessary. A timeout can occur after a write reached Live.

## Place clips in the Arrangement

`arrangement_clip_management.create_midi_clip` and `duplicate_to_arrangement` require `arrangement_no_overwrite: true` on the current connection. An older script can still serve reads and unrelated supported actions. The updated script checks the entire destination span immediately before writing. Adjacent clips are allowed. A partial overlap, full overlap or unverifiable span blocks the write even with deletion enabled. Choose a gap or explicitly delete each conflicting clip first and reread the track.

The check refuses tracks with over 4,096 Arrangement clips and unwarped Session audio copies whose beat duration cannot be established safely.

## What to use

| Goal | Tool and constraints |
| --- | --- |
| Edit tracks, scenes and clips | `structure_management` supports creation, duplication, deletion and renaming. Copy Session clips only into verified empty slots. To import audio, supply the absolute path on the Live computer, the track ID and the empty slot ID. Use `arrangement_clip_management` for Arrangement edits. |
| Change transport and song settings | `session_control.get_transport` reports supported fields. Set song settings, stop all Session clips or show the Arrangement. Stop playback before creating or renaming a locator at a bar position, or jumping by cue ID. |
| Check an arrangement | `project_state.check_arrangement_sync` reports off-grid starts, overlaps, gaps and incomplete scans. Gaps may be intentional. The current meter or supplied `bar_beats` applies throughout the scan. |
| Mix and route | Use `mixer_control` for sends, volume, dB, panning, switches, meters and named input/output routes. Change a routing type first, then reread the available channels. `track_management` also supports disarm, mute, unmute, solo, unsolo and set_pan on the updated script. |
| Edit nested devices | Use `rack_control.get_device_chain` for device paths and IDs. A path such as `[1,0,2]` identifies device 1, chain 0, device 2. Inspect a rack or Simpler before changing chain controls, native or display values, sample playback settings or supported Macro 1 mappings. Host APIs differ between Live versions. |
| Find sounds | `browser_navigation.search_browser` and `get_browser_folders` have time and traversal limits. Use returned URIs. `browser_loading.load_drum_kit` takes a rack URI and a kit folder path and loads the first loadable child. A failed second load can leave the rack in place. |
| Apply EQ | Query `eq_control.get_available_presets`. `apply_preset` accepts `low_cut`, `high_cut`, `low_shelf`, `high_shelf`, `bell`, `notch` and `reset_all_bands` among other presets. Reset disables all eight bands. |
| Edit specific notes | `notes_management` and `arrangement_clip_management` expose `get_addressed_notes`, `modify_notes` and `add_extended_notes`. Preserve note IDs for edits and pass only the changed fields. New notes can include probability, velocity deviation and release velocity. Support depends on the clip and Live version. |

Enter musical positions and lengths in bars. In 7/8, one bar spans 3.5 quarter-note beats. Prefer fields ending in `_bars` over their raw beat counterparts in snapshots and transport results. Addressed notes return `start` and `length` in bars. File ranges and loopback durations use seconds.

## Local processing and permissions

- See [offline tools](development/offline-tools.md) for `midi_transform.preview`, optional file analysis, comparison, macOS loopback capture, retention and feedback. NumPy, SciPy and SoundFile belong in the client environment only. Use `uv sync --locked --extra analysis` to enable the extra after installation. FFmpeg and a routed loopback input are separate operator choices.
- Local diagnostics and feedback start off. Passive observation requires consent visible to both the server and Live. Live keeps a bounded, short-lived queue of event types. Listeners expire after approximately one idle minute and detach on disconnect. A client requesting history receives its contents, so only enable it for trusted clients.
- The [local safety policy](development/debugging.md#local-safety-policy) runs in the Remote Script. It blocks track, scene and clip deletion by default, including Arrangement deletion. Saved sets require a second explicit opt-in. The deletion switch does not disable other edits such as clearing MIDI notes. Use read-only mode for inspection.
- Existing clients can keep their original schemas and actions, subject to policy. A legacy script cannot attest to the new features or enforce the policy. Upgrade both components before relying on it. See [installation and recovery](development/debugging.md#checks-for-the-person-operating-live).
