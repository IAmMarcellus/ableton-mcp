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

## Everything here runs on Live's main thread

That is the single most important property of this directory. There is no worker thread to
hide slow work on: while a Remote Script call runs, Live's UI is frozen, audio scheduling is
at risk, and **the client's socket timeout cannot stop it** — by the time the caller gives
up, the work is inside Live and nothing can cancel it. Dropping the connection just means
nobody is listening when it finishes.

The practical consequence: **any traversal, retry or wait added here needs its own ceiling.**
Never rely on the caller's timeout as the bound.

`_find_browser_item_by_uri` is the worked example. It is a depth-first walk of Live's whole
browser tree comparing `.uri` on every node, and a URI that matches nothing visits all of
them — every visit crossing the boost::python boundary and building strings. Observed
2026-08-29: `query:Audio Effects#Delay` is a *search expression*, not any item's `uri`, so it
could never match. Live sat at ~180% CPU with its main thread parked in a timer callback,
unusable for over ten minutes, after the caller had already timed out at 30s and re-sent the
same request.

Two things now bound it, and both should stay:

- `_BrowserSearchBudget` — a wall clock (`BROWSER_SEARCH_MAX_SECONDS`, 15s) and a node
  ceiling (`BROWSER_SEARCH_MAX_NODES`). Node count alone is a poor proxy, since a cold
  folder costs orders of magnitude more than a warm one; the deadline is what actually
  bounds how long the UI is frozen. An exhausted search raises a **distinct** error from
  "not found" — collapsing the two is what makes a caller retry and queue a second freeze.
- `_ordered_root_categories` — searches the root the URI names first. `audio_effects` is
  fourth in declaration order, so an audio-effect lookup used to walk `instruments`,
  `sounds` and `drums` in full before reaching the right tree. A URI naming nothing
  recognisable keeps the plain order, so non-`query:` URIs are unaffected.

The budget sits inside the MCP socket budget (`BROWSER_COMMAND_TIMEOUT_SECONDS`, 60s), which
sits inside the client's browser budget. Keep that ordering: the innermost bound should
fire first, so the caller gets a real error instead of an uninterpretable timeout.

Covered by `tests/test_browser_uri_cache.py`, which is offline-safe.
