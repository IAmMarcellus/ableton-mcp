# Musical and protocol invariants

## Time and notes

Public clip and note positions use bars. Live measures quarter-note beats. Read the current meter through `operations.context.session_meter` and use `domain.musical_time.beats_per_bar`. A bar in 7/8 is 3.5 beats. Preserve explicitly named beat and second fields such as `duration_beats` and `tail_seconds`.

A note requires `pitch` and `velocity` as integers from 0 to 127, a finite `start` and a positive finite `length`. `mute` is an optional boolean. Use `domain.musical_time.bars_to_beats` to reject overflow after conversion. `domain.notes.Note` maps `start` and `length` to `time` and `duration` on the wire.

Check permission for the entire replacement, then validate its notes and encoded size before clearing a clip. An explicit empty replacement clears the clip. An omitted list is an error. Clearing and adding remain separate edits. If the second command fails, inspect the clip before any further write.

Validate every automation point before clearing a Session or Arrangement envelope. Both `time` and `value` must be finite numbers. A rejected batch must leave the existing envelope intact.

## Indices and values

- Lookups are zero-based and nonnegative. The first return track is at `len(song.tracks)`. Return creation reports an index local to `return_tracks`, so add the regular track count before looking it up. The internal track insertion sentinel `-1` means append.
- Public program numbers use 1–128. Live stores zero-based values. Preserve the existing disable behavior and reserved clip prefix.
- Volume and send levels use 0–1. Pan uses −1 to 1. Macros use 1–8. EQ band indices use 0–7.
- `device_parameters.set` uses native values. Musical setters and EQ normalize continuous values. For quantized parameters, `domain/parameters/native.py` maps a musical choice to a whole host index using the reported labels and order. The fourth of eight choices has index 3 and normalized position 3/7. Keep these units distinct when reading values back.
- Preserve `volume` and `value`, `q` and `resonance`, and `filter_type` and `type` for calls that already accept them.
- Browser loads can change track selection. Resolve a concrete item URI, evict failed cache entries and keep both a node budget and a time budget for tree searches.

- Guarded edits require IDs from a fresh read. They identify Live objects for the current script instance only. Re-read after an identity mismatch, eviction, set change or script reload. In a nested device path, alternate device and chain indices starting with a device.
- Extended MIDI operations can retain Live note IDs during edits. Additions receive new IDs. Native extended note support depends on the clip type and installed Live version.

## Display queue limits

Browser scans yield after 512 visits or 8 ms. Legacy path listings are capped at 12 child levels, 512 results, 200,000 visits and 7 seconds. Check truncation before treating a listing as complete. URI searches have a 15-second limit.

Max helper UDP exchanges poll nonblocking sockets across display ticks. Each helper timeout is 0.05–2 seconds. At most five status attempts and 0–1 second retry delays must fit within five seconds combined. Client retries after helper initialization are bounded separately. A missing response to a send is an uncertain outcome.

## Wire contract

Each request is one JSON object containing `type` and `params`. The encoded request, including keys and delimiters, must fit 4096 bytes until the current socket negotiates a larger limit with `get_script_info`. The ceiling is 16 MiB. Use `encode_command` with the connection’s `max_request_bytes` for preflight. There is no fixed safe count of notes or automation points. Reject nonfinite command numbers and duplicate JSON fields, including nested fields. The client accumulates replies up to 128 MiB and rejects duplicate response fields.

A successful reply has `status` of `success` and an object in `result`. An explicit empty object is valid. Errors carry `status` of `error` and a message. Inspect `error.code` and `error.details` when provided. A failed rollback can leave the set partially changed. Missing status, truncated data and missing results are protocol failures. Public tools usually return error text beginning with `Error:`. Check structured status fields too, especially for audio capture.

The socket protocol version, catalog schema and MCP protocol are independent. The exact unknown-command response to `get_script_info` selects the legacy fallback. Malformed replies, incompatible protocol versions and connection failures never grant additional capabilities. Reconnects discard the old negotiated size. Never replay a request if any part of it might have reached the previous connection.
