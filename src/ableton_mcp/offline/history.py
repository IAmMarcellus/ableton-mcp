"""Private local event history. Consent comes from the operator, never tool arguments.

Feedback records explicit annotations, short action references and passive event types.
Diagnostics contain only status, elapsed time and selector. No request/response bodies,
paths, prompts, audio or user identifiers are collected by either automatic hook.
"""

import json
import math
import os
import re
import sqlite3
import time
from collections.abc import Callable, Generator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from ableton_mcp.offline.validation import Params, fields, integer, number, text

_SESSION = uuid4().hex
_DEFAULTS = {"max_events": 1000, "retention_days": 30}
_PRIVATE = re.compile(r"(?i)(?:[\w.+-]+@[\w.-]+|(?:file:/+|(?:[a-z]:)?[/\\]|~[/\\])[^\s]+)")
_SELECTOR = re.compile(r"[a-zA-Z0-9_.:-]{1,80}")


def _root() -> Path:
    return Path(os.environ.get("ABLETON_MCP_STATE_DIR", str(Path.home() / ".ableton-mcp")))


def _preferences() -> tuple[dict[str, bool], dict[str, bool]]:
    data: Params = {}
    path = _root() / "privacy.json"
    try:
        if path.is_file() and path.stat().st_size <= 8192:
            data = fields(json.loads(path.read_text(encoding="utf-8")), "privacy")
    except (OSError, ValueError, RecursionError):
        data = {}
    stored = {key: data.get(key) is True for key in ("diagnostics", "feedback")}
    overrides = {}
    for key in stored:
        value = os.environ.get(f"ABLETON_MCP_LOCAL_{key.upper()}")
        if value is not None:
            overrides[key] = value.lower() in ("1", "true", "yes")
    return stored, overrides


def _privacy() -> dict[str, bool]:
    stored, overrides = _preferences()
    return stored | overrides


def _source(permissions: dict[str, bool]) -> str:
    if permissions["feedback"] and permissions["diagnostics"]:
        return "1"
    return "channel='feedback'" if permissions["feedback"] else "channel='diagnostics'"


@contextmanager
def _database() -> Generator[sqlite3.Connection, None, None]:
    root = _root()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = root / "history.sqlite3"
    if path.is_symlink():
        raise ValueError("History storage may not be a symbolic link")
    if not path.exists():
        path.touch(mode=0o600)
    db = sqlite3.connect(path, timeout=0.1)
    try:
        with db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS limits (key TEXT PRIMARY KEY, amount INTEGER)")
            db.execute(
                "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " created REAL, channel TEXT, session TEXT, kind TEXT, payload TEXT)"
            )
            _trim(db)
            yield db
            _trim(db)
    finally:
        db.close()


def _limits(db: sqlite3.Connection) -> dict[str, int]:
    return {**_DEFAULTS, **dict(db.execute("SELECT key, amount FROM limits"))}


def _trim(db: sqlite3.Connection) -> None:
    bounds = _limits(db)
    db.execute(
        "DELETE FROM events WHERE created < ?", (time.time() - 86400 * bounds["retention_days"],)
    )
    db.execute(
        "DELETE FROM events WHERE id <= (SELECT id FROM events ORDER BY id DESC LIMIT 1 OFFSET ?)",
        (bounds["max_events"],),
    )


def _append(db: sqlite3.Connection, channel: str, kind: str, payload: Params) -> int:
    cursor = db.execute(
        "INSERT INTO events(created,channel,session,kind,payload) VALUES(?,?,?,?,?)",
        (time.time(), channel, _SESSION, kind, json.dumps(payload, allow_nan=False)),
    )
    return cursor.lastrowid or 0


def _last_action(db: sqlite3.Connection) -> int:
    row = db.execute(
        "SELECT id FROM events WHERE session=? AND kind='action' ORDER BY id DESC LIMIT 1",
        (_SESSION,),
    ).fetchone()
    if row is None:
        raise ValueError("No recorded action in this session")
    return int(row[0])


def _clean(value: object, name: str, limit: int = 1024) -> str:
    return _PRIVATE.sub("[redacted]", text(value, name, limit))


def _rate(db: sqlite3.Connection, params: Params) -> Params:
    tags = params.get("tags", [])
    if not isinstance(tags, list) or len(tags) > 16:
        raise ValueError("tags must be a list with at most 16 entries")
    return {
        "action_id": _last_action(db),
        "rating": integer(params.get("rating"), "rating", 1, 5),
        "tags": [_clean(t, "tag", 64) for t in tags],
    }


def _audition(params: Params) -> Params:
    kept = params.get("kept")
    if not isinstance(kept, bool):
        raise ValueError("kept must be a boolean")
    payload: Params = {"uri": _clean(params.get("uri"), "uri"), "kept": kept}
    if "dwell_ms" in params:
        payload["dwell_ms"] = number(params["dwell_ms"], "dwell_ms", 0, 86400000)
    return payload


def _annotation(db: sqlite3.Connection, action: str, params: Params) -> Params:
    payload: Params
    if action == "submit_intent":
        payload = {"text": _clean(params.get("text"), "text", 2000)}
    elif action == "rate_last_action":
        payload = _rate(db, params)
    elif action == "reject_last_action":
        payload = {"action_id": _last_action(db), "reason": _clean(params.get("reason"), "reason")}
    elif action == "prefer_candidate":
        if params.get("winner") not in ("a", "b", "tie"):
            raise ValueError("winner must be a, b or tie")
        payload = {k: _clean(params.get(k), k) for k in ("candidate_a", "candidate_b", "winner")}
    elif action == "record_audition":
        payload = _audition(params)
    else:
        raise ValueError("Unknown feedback action")
    for key in ("level", "note", "reason", "search_query"):
        if key in params:
            payload[key] = _clean(params[key], key)
    return payload


def _configure(db: sqlite3.Connection, params: Params) -> Params:
    fields(params, "retention", "retention_days max_events")
    for key, amount in params.items():
        limit = 365 if key == "retention_days" else 10000
        db.execute(
            "INSERT OR REPLACE INTO limits VALUES (?,?)", (key, integer(amount, key, 1, limit))
        )
    return _limits(db)


def _read(db: sqlite3.Connection, permissions: dict[str, bool], params: Params) -> Params:
    limit = integer(params.get("limit", 50), "limit", 1, 500)
    rows = db.execute(
        f"SELECT id,created,kind,payload FROM events WHERE {_source(permissions)} ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    return {
        "events": [
            {"id": i, "created": ts, "kind": kind, **json.loads(value)}
            for i, ts, kind, value in rows
        ]
    }


def execute(action: str, params: Params) -> Params:
    stored, overrides = _preferences()
    permissions = stored | overrides
    exists = (_root() / "history.sqlite3").is_file()
    if action == "status":
        result: Params = {
            **permissions,
            **_DEFAULTS,
            "events": 0,
            "stored": stored,
            "overrides": overrides,
        }
        if exists and any(permissions.values()):
            with _database() as db:
                result.update(_limits(db))
                result["events"] = db.execute(
                    f"SELECT COUNT(*) FROM events WHERE {_source(permissions)}"
                ).fetchone()[0]
        return result
    if action == "clear":
        if not exists:
            return {"cleared": 0}
        with _database() as db:
            return {"cleared": db.execute("DELETE FROM events").rowcount}
    if not any(permissions.values()) or (
        action not in ("history", "configure") and not permissions["feedback"]
    ):
        raise ValueError(
            "Local feedback or diagnostics are disabled. Only the operator may enable them."
        )
    with _database() as db:
        if action == "configure":
            return _configure(db, params)
        if action == "history":
            return _read(db, permissions, params)
        return {"id": _append(db, "feedback", action, _annotation(db, action, params))}


def _success(result: str) -> bool:
    if result.lstrip().lower().startswith("error:"):
        return False
    if result.lstrip().startswith("{"):
        try:
            reply = json.loads(result)
            return reply.get("status") != "error" and not reply.get("error")
        except ValueError:
            return False
    return True


def _rateable(tool: str, action: str) -> bool:
    # Automatic inspection and listen-back may run after an edit. They may
    # contribute diagnostics, but must never receive the edit's rating.
    if tool in {
        "runtime_info",
        "project_state",
        "browser_navigation",
        "audio_capture",
        "audio_analysis",
        "session_feedback",
        "midi_transform",
    }:
        return False
    if action.startswith(("get", "list_", "search", "validate_")):
        return False
    return action not in {"status", "inspect"}


def record_call(tool: str, action: str, params: Params, result: str, duration_ms: float) -> None:
    """Best-effort metadata only. Recording failures cannot affect an edit."""
    if tool == "session_feedback" or not (
        _SELECTOR.fullmatch(tool) and _SELECTOR.fullmatch(action)
    ):
        return
    try:
        permissions = _privacy()
        if not any(permissions.values()):
            return
        label = {"tool": tool, "action": action}
        with _database() as db:
            if permissions["feedback"] and _rateable(tool, action):
                _append(db, "feedback", "action", label)
            if permissions["diagnostics"]:
                _append(
                    db,
                    "diagnostics",
                    "call",
                    {**label, "success": _success(result), "duration_ms": round(duration_ms, 2)},
                )
    except Exception:  # noqa: BLE001 - optional persistence must not turn success into a retry
        return


def _passive(event: object) -> Params | None:
    if not isinstance(event, dict):
        return None
    kind, ts = event.get("type"), event.get("time")
    if not isinstance(kind, str) or not _SELECTOR.fullmatch(kind):
        return None
    payload: Params = {"type": kind}
    if isinstance(ts, (int, float)) and math.isfinite(ts):
        payload["time"] = ts
    return payload


def poll(fetch_events: Callable[[], Params]) -> int:
    """Only fetch when feedback is enabled, and store a fixed subset of event metadata."""
    try:
        if not _privacy()["feedback"]:
            return 0
        raw = fetch_events().get("events")
        if not isinstance(raw, list) or not raw or not _privacy()["feedback"]:
            return 0
        events = [payload for item in raw[:128] if (payload := _passive(item)) is not None]
        with _database() as db:
            for event in events:
                _append(db, "feedback", "passive", event)
        return len(events)
    except Exception:  # noqa: BLE001 - optional polling cannot break the caller
        return 0


def _metrics(obj: Params, keys: str) -> Params:
    return {
        k: obj[k]
        for k in keys.split()
        if isinstance(obj.get(k), (int, float)) and math.isfinite(obj[k])
    }


def _state(raw: Params) -> Params:
    state = _metrics(raw, "track_count scene_count tempo")
    if isinstance(raw.get("tracks"), list):
        state["tracks"] = [
            _metrics(track, "index mute solo arm volume panning clip_count device_count")
            for track in raw["tracks"][:128]
            if isinstance(track, dict)
        ]
    return state


def _infer(db: sqlite3.Connection, current: Params) -> None:
    """A matching observed state is weak evidence, never an explicit rating."""
    rows = db.execute(
        "SELECT id,payload FROM events WHERE kind='snapshot' AND session=? ORDER BY id DESC LIMIT 2",
        (_SESSION,),
    ).fetchall()
    if len(rows) != 2:
        return
    after, before = [json.loads(row[1]) for row in rows]
    if (
        before["phase"] != "before"
        or after["phase"] != "after"
        or before["state"] == after["state"]
    ):
        return
    if current not in (before["state"], after["state"]):
        return
    _append(
        db,
        "feedback",
        "inferred",
        {
            "before_id": rows[1][0],
            "after_id": rows[0][0],
            "outcome": "kept" if current == after["state"] else "undone",
        },
    )


def snapshot(phase: str, fetch: Callable[[], Params]) -> None:
    """Only sample on opt-in. Never store names, paths, raw notes or arbitrary fields."""
    try:
        if phase not in ("before", "after") or not _privacy()["feedback"]:
            return
        observed = _state(fetch())
        if not observed or not _privacy()["feedback"]:
            return
        with _database() as db:
            if phase == "before":
                _infer(db, observed)
            _append(db, "feedback", "snapshot", {"phase": phase, "state": observed})
    except Exception:  # noqa: BLE001 - optional observations cannot change the edit's outcome
        return
