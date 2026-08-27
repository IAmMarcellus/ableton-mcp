---
paths:
  - "MCP_Server/**/*.py"
---

# MCP server layer

## Tool shape

One tool per domain taking an `action` string, not one tool per operation. `MCP_Server/server/tool_contracts.py` is the source of truth for what exists; handlers live in `MCP_Server/server/consolidated_<domain>.py`. `track_creation` is the sole exception — it dispatches on `track_type`, not `action`.

Adding or renaming an action means changing the action list in **three** places, all of which restate it independently:

1. The `_action(...)` entry in `tool_contracts.py`
2. The handler's **docstring** — FastMCP ships it to the model as the tool description
3. The trailing `"Available actions: …"` string in the handler's `else` branch

Then update `tests/test_tool_contracts.py`, which asserts the catalog matches the handlers.

## Error handling

**Handlers return `str` and never raise.** A failure comes back as a normal successful tool result whose text starts with `"Error: "`. Nothing downstream can distinguish it by exception, so never treat "no exception" as success.

`send_command` returns `response.get("result", {})` and only raises when `status == "error"`. When the Remote Script fails to parse a request it replies with no `status` key at all — so **an empty dict is a failure signal**, not an empty result.

## Bars, beats, and round-trips

The MCP surface speaks **bars**; the Live API speaks **beats**. Conversion happens here, and every converting call re-fetches `get_session_info` first to compute `beats_per_bar = numerator * (4.0 / denominator)` — so each note/clip/transport call costs an extra round-trip. The helper is copy-pasted in four files (`consolidated_clip.py`, `consolidated_arrangement.py`, `consolidated_native_program_change.py`, and inline in `consolidated_notes.py`); if you fix one, fix all four.

Note fields are renamed across the boundary: public `{pitch, start, length, velocity}` in bars becomes wire `{pitch, time, duration, velocity}` in beats. A note missing any required field aborts the whole batch.

## Connection pool

Hold the pooled connection for the entire operation. `consolidated_eq.py:36` opens `with get_ableton_connection() as ableton:` around a single assignment, then makes 30+ `send_command` calls **after** the block has returned the connection to the pool. That is a bug — don't copy the shape. `consolidated_effects.py:29` is the correct pattern.

## Values and compatibility

- Two value spaces, same wire command: `device_parameters(action="set")` passes **raw native** values validated against `param.min`/`param.max`, while `set_musical`, `eq_control`, and `device_effects` convert to **0–1 normalized** first.
- Clamps enforced here: volume `0.0–1.0`, pan `-1.0–1.0`, send `0.0–1.0`, macro `1–8`, EQ band index `0–7`.
- Don't drop back-compat aliases: `set_volume` accepts `volume` **or** `value`; `eq_control.set_band` accepts `q` **or** `resonance`, and `filter_type` **or** `type`.
- Requests are capped at 4096 bytes by the Remote Script's single `recv` — batch large `notes`, `envelope_points`, and drum-rack `operations` arrays.

## Verify

`uv run --with pytest pytest tests/test_tool_contracts.py`. pytest is not a declared dependency, hence `--with`. Never run bare `pytest` — it collects the live integration scripts.
