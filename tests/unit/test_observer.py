"""Listener lifetime and consent on a fake Live display queue."""

import json
from types import SimpleNamespace

from AbletonMCP_Remote_Script import observer
from AbletonMCP_Remote_Script.dispatch import process_command


def test_observation_requires_operator_consent_and_drops_old_events(monkeypatch, tmp_path):
    monkeypatch.setenv("ABLETON_MCP_STATE_DIR", str(tmp_path))
    monkeypatch.delenv("ABLETON_MCP_LOCAL_FEEDBACK")
    listeners = []
    jobs = []

    def schedule(ticks, callback):
        if ticks == 50:
            jobs.append(callback)
        else:
            callback()

    song = SimpleNamespace(
        tracks=[],
        scenes=[],
        tempo=120,
        file_path="",
        add_tempo_listener=listeners.append,
        remove_tempo_listener=listeners.remove,
    )
    surface = SimpleNamespace(_song=song, schedule_message=schedule)

    def read(**params):
        return process_command(surface, {"type": "drain_passive_events", "params": params})[
            "result"
        ]

    assert read(_consent=1) == {"events": []}
    assert not listeners
    config = tmp_path / "privacy.json"
    config.write_text(json.dumps({"feedback": True}))
    assert read() == {"events": []}
    assert len(listeners) == 1
    for _ in range(140):
        listeners[0]()
    events = read()["events"]
    assert len(events) == 128 and all(event["type"] == "tempo" for event in events)
    assert read()["events"] == []
    listeners[0]()
    assert read(snapshot=True)["tempo"] == 120
    config.write_text("invalid")
    assert read(_consent=1, snapshot=True) == {"events": []}
    assert not listeners
    monkeypatch.setenv("ABLETON_MCP_LOCAL_FEEDBACK", "1")
    assert read()["events"] == []
    assert len(listeners) == 1
    listeners[0]()
    surface._history_observer.expires = 0
    for callback in jobs.copy():
        callback()
    assert not listeners
    assert read()["events"] == []
    observer.stop_observing(surface)
    assert not listeners
