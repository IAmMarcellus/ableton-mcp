---
paths:
  - "AbletonMCP_Remote_Script/**"
---

# Ableton Remote Script

This runs inside Ableton Live's embedded Python interpreter, not your venv. No third-party imports, no f-strings-only assumptions — match the existing conservative style in these files.

## The installed script is a copy

Editing files here changes nothing until `ableton-mcp install` runs **and Live restarts**. That command kills Live without saving, so it is the user's to run, never yours. Say explicitly when a change requires a reinstall to take effect.

## Socket contract

- TCP `localhost:9877`, `listen(5)`. The MCP server is the client.
- **A single `client.recv(4096)` with no accumulation loop.** Any request whose JSON exceeds 4096 bytes is silently truncated and rejected as invalid JSON. This is the real ceiling on batch sizes.
- Replies use `client.send(...)`, not `sendall` — a large response can be short-written with no retry.
- Response envelope is `{"status": "success"|"error", "result": {...}, "message": "…"}`. **Always include `status`**: a reply without it makes the client silently return `{}`.

## Main-thread scheduling

Any command that mutates Live state must run on Live's main thread via `schedule_message(0, main_thread_task)`, not on the client handler thread. Adding a mutating command means editing `__init__.py` in **two** places: the main-thread command list (near line 294) and the dispatch branch inside `main_thread_task`. Miss the first and it runs on the wrong thread; miss the second and it returns `Unknown command`.

Operations that can exceed the 10s default need an entry in `MAIN_THREAD_COMMAND_TIMEOUTS`.

## Two divergent "mutates Live" lists

The main-thread list here has 63 entries; the settle-delay list in `MCP_Server/connection.py:444` has 35. Twenty-eight mutating commands are missing from the client-side list and get no settle time. Adding a command to one and not the other is an invisible mistake — check both.

## Indexing traps

`get_track_by_index` does `if track_index < len(song.tracks)` first, so a **negative index falls through to Python negative list indexing and returns the last regular track**. Return tracks are only reachable at `len(song.tracks) + return_index`. Any doc or example passing `track_index: -1` to mean "first return track" is wrong.

`drum_rack_management` is the one tool that forwards its `action` verbatim into a second dispatch layer inside `drum_rack.py` — rename it in both places or neither.
