# Local production tools

Call `runtime_info` with `action="offline"` to check optional features without connecting
to Live. The actions below use the usual `action` and `params` arguments. They need no Live
connection, network service or Remote Script installation. A client restart picks up a
changed server environment.

## Preview MIDI

`midi_transform.preview` returns `preview_only`, a new `notes` array and the applied
`operations` in order. Supply notes directly. No clip is read or modified. For example,
the following arguments move a single note and add repeatable timing variation.

```json
{
  "action": "preview",
  "params": {
    "clip_length": 2,
    "notes": [
      {"pitch": 60, "start": 0.13, "length": 0.25, "velocity": 91, "note_id": 12}
    ],
    "ops": {
      "quantize": {"grid": 0.125, "strength": 0.75},
      "humanize": {"seed": 17, "timing": 0.003, "velocity": 4}
    }
  }
}
```

Use bars for time, including the grid, offsets and clip length. Input is limited to
10,000 notes and 16 MiB of serialized preview parameters. Each note needs `pitch`,
`start`, `length` and `velocity`. The preview copies IDs and other metadata. Starts wrap
within the clip and MIDI pitch and velocity stay within 0–127.

| Operation | Value |
| --- | --- |
| `transpose` | Integer semitones. Notes with role `drums`, `perc` or `percussion` skip pitch changes. |
| `scale` | Supply `root` as a note name or 0–11 and either a `name` such as `minor` or `dorian`, or semitone `intervals` relative to the root. |
| `quantize` | Set `grid` and optional `strength` from 0 to 1. The default grid is 1/16 of a bar. |
| `swing` | 0–1. Delay odd grid positions by up to half a grid interval. |
| `offset`, `role_offsets` | Shift all notes by a signed number of bars, then apply optional additional shifts keyed by each note's `role`. |
| `velocity` | Use `multiply`, `add`, `min`, `max`, `compress` (0–1) and an optional `accent_map` of evenly spaced offsets per bar. Use `mode="set"` with `value` for an absolute level. |
| `articulation` | Use `mode` and `amount`. `gate` and `staccato` scale lengths, `legato` scales the distance to the next onset within a role (per pitch for drums), and `set` sets a duration in bars. |
| `humanize` | Set a nonnegative integer `seed` and maximum random offsets in `timing`, `length` and integer `velocity`. The default seed is 0. |

## Analyze an existing audio file

For file analysis, sync the **client's** Python environment with the `analysis` extra
(`uv sync --locked --extra analysis` for a local operator using uv). NumPy, SciPy and
SoundFile load only on demand. Leave the extra out for a smaller base installation.

| `audio_analysis` action | Input and limits |
| --- | --- |
| `analyze_file` | `path` to a local SoundFile-readable file, e.g. WAV or AIFF. Select at most 120 seconds and 6 million decoded samples counting all channels. |
| `analyze_capture` | `path` to a recording. Supports up to 180 seconds and 72 million samples using bounded reads. It releases a successful loopback capture created by this server. Other files are never removed. |
| `compare` | Supply `path` and `reference_path`. Both follow the file-analysis limits. Returns both reports and signed differences, mix minus reference. |

Files may contain 1–8 channels at 8–192 kHz and must fit within 128 MiB each. Use
`start_s` and `end_s` to select a segment in seconds. The same range applies to both
files in a comparison. Supply `bpm` for a known tempo, especially when assessing swing.

Reports include peak, RMS, crest factor, samples near full scale, integrated loudness,
loudness range, estimated true peak, spectral centroid, tilt and relative energy by band.
True-peak interpolation retains neighboring samples across internal read boundaries.
For stereo they include left/right levels, balance, correlation and overall and
band-specific side-to-mid ratios.
Loudness uses [ITU-R BS.1770 K-weighting and gating](https://www.itu.int/rec/R-REC-BS.1770)
with conventional WAV channel order. Level readings floor at −120 dBFS. Some results
are `null` when audio is too short, silent or lacks a second channel. The `estimates`
section gives heuristic tempo, onset, swing and key results. When you supply a tempo,
the report also estimates chord labels in four-beat windows. It assumes 4/4 with the
first downbeat at the start of the selection. Check warnings by listening.

## Record an optional loopback input on macOS

Use ffmpeg with AVFoundation and route the desired audio to a virtual input yourself.
The recorder leaves playback and routing unchanged. No analysis extra is needed for
recording alone.

1. Use `audio_analysis.list_inputs`. Recognized device names include BlackHole, Loopback,
   Soundflower and VB-Cable. To expose a custom device, set
   `ABLETON_MCP_LOOPBACK_DEVICE` to its exact name in the client environment.
2. Use `record_loopback` with an exact, unique `device` from the list and `seconds`
   between 0.01 and 30 (default 4). The result contains a temporary stereo WAV `path`
   and `duration_s`.
3. Analyze the recording with `analyze_capture`, or copy it elsewhere and pass the
   original path to `release_recording`. The server accepts only paths it created.
   At most 16 recordings can be outstanding. Timeouts, cancellation and normal server
   shutdown clean up temporary output.

To stop an active recording, send MCP `notifications/cancelled` with the original
request ID. Release the temporary file if a successful reply crossed the cancellation.
Clients that copy the file immediately can set `params._meta["ableton-mcp/temporaryRecording"]`
to `true` on the tool call. Unclaimed temporary output then expires after 60 seconds.
Other requests keep the usual release and shutdown behavior.

## Local feedback and diagnostics

Both are off by default. The operator can enable either with a local
`~/.ableton-mcp/privacy.json` file. For example, this enables feedback only.

```json
{"feedback": true, "diagnostics": false}
```

`ABLETON_MCP_STATE_DIR` overrides the directory. Environment flags
`ABLETON_MCP_LOCAL_FEEDBACK` and `ABLETON_MCP_LOCAL_DIAGNOSTICS` override the file
independently. Set a flag to `1` to enable it or `0` to disable it. Tool calls cannot
grant consent. The status response includes saved preferences in `stored` and only
active environment settings in `overrides`. Keep overrides temporary when updating the file.

- **Diagnostics** records the selector, success flag and duration of calls.
- **Feedback** stores action references, explicit annotations, passive change types and
  compact before/after observations. The latter cover counts, tempo and selected numeric
  track properties. An inferred keep or undo means the next observation matched the
  previous after or before state. This is only a hint. Status refreshes, project
  snapshots, browsing, previews and analysis leave the last rateable edit intact.
- Automatic history excludes request and response bodies, prompts, MIDI notes, paths
  and audio. Explicit annotations contain the text you submit. Keep secrets out.
  History stays in `history.sqlite3` in the local state directory. It is never uploaded
  automatically. Calling `history` returns selected events to the requesting client.

| `session_feedback` action | Arguments |
| --- | --- |
| `status` | Read effective consent, count and storage limits. |
| `configure` | Set `retention_days` (1–365, default 30) and/or `max_events` (1–10,000, default 1,000). Limits apply on storage access. |
| `submit_intent` | Supply `text` and optionally `level`. |
| `rate_last_action`, `reject_last_action` | Rate the latest action in the current process with `rating` (1–5) plus optional `tags` and `note`, or reject with a `reason`. |
| `prefer_candidate` | Provide `candidate_a`, `candidate_b`, `winner` (`a`, `b`, `tie`) and optional `reason`. |
| `record_audition` | Supply `uri`, boolean `kept` and optional `search_query` and `dwell_ms`. |
| `history` | Return the newest events first with optional `limit` (1–500, default 50). |
| `clear` | Delete stored events, including after consent is revoked. Turning recording off alone leaves previous events on disk. |

## Verification

The base offline checks cover MIDI, mocked loopback capture, missing extras, and local
history in temporary directories. Run the synthetic audio measurements in an isolated
environment to exercise the optional stack without changing the client environment.

```sh
UV_PROJECT_ENVIRONMENT=.venv-dev uv run --locked --isolated --extra analysis --group dev \
  python -m pytest -q tests/unit/test_offline_production_analysis.py
```
