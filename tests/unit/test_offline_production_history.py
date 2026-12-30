import json

import pytest

from ableton_mcp.offline import execute, history, record_call


def feedback(action, **kwargs):
    return execute("session_feedback", action, kwargs)


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("ABLETON_MCP_STATE_DIR", str(tmp_path))
    for key in ("FEEDBACK", "DIAGNOSTICS"):
        monkeypatch.delenv("ABLETON_MCP_LOCAL_" + key, raising=False)
    return tmp_path


def test_private_by_default(state):
    record_call("test", "action", {}, "ok", 5)
    assert history.poll(lambda: pytest.fail("no polling")) == 0
    assert feedback("status")["feedback"] is False
    assert feedback("status")["diagnostics"] is False
    with pytest.raises(ValueError, match="disabled"):
        feedback("submit_intent", text="secret")
    with pytest.raises(ValueError, match="disabled"):
        feedback("configure", feedback=True)
    assert not list(state.iterdir())


def test_explicit_diagnostics_are_content_free(state, monkeypatch):
    monkeypatch.setenv("ABLETON_MCP_LOCAL_DIAGNOSTICS", "1")
    record_call("track_management", "get_info", {"name": "PRIVATE"}, "Error: PRIVATE", 4.2)
    record_call("session_feedback", "history", {}, "PRIVATE", 12)
    data = feedback("history")
    assert "PRIVATE" not in json.dumps(data)
    assert len(data["events"]) == 1
    assert data["events"][0]["success"] is False
    assert history.poll(lambda: pytest.fail("no polling")) == 0
    with pytest.raises(ValueError, match="disabled"):
        feedback("submit_intent", text="secret")


def test_feedback_history_links_events_sanitizes_and_bounds(state):
    (state / "privacy.json").write_text('{"feedback":true,"diagnostics":false}')
    assert feedback("status")["feedback"]
    with pytest.raises(ValueError, match="action"):
        feedback("rate_last_action", rating=2)
    feedback("submit_intent", text="private@example.com /Users/test/Documents/secret")
    record_call("track_management", "set_volume", {"private": "secret"}, "private body", 5)
    feedback("rate_last_action", rating=3, tags=["mix"], note="brighter")
    feedback("reject_last_action", reason="too bright")
    feedback("prefer_candidate", candidate_a="first", candidate_b="second", winner="b")
    feedback("record_audition", uri="query:Drums#Kit", kept=True, dwell_ms=60)
    events = feedback("history")["events"]
    assert len(events) == 6
    assert events[-3]["action_id"] == events[-2]["id"]
    assert "private" not in json.dumps(events)
    assert "secret" not in json.dumps(events)
    assert history.poll(lambda: {"events": [{"type": "mute", "time": 1.2, "name": "secret"}]}) == 1
    assert feedback("history", limit=1)["events"][0]["type"] == "mute"
    assert "secret" not in json.dumps(feedback("history"))
    feedback("configure", max_events=2, retention_days=1)
    assert len(feedback("history")["events"]) == 2
    assert feedback("clear")["cleared"] == 2
    assert feedback("history")["events"] == []


def test_env_precedence_and_revocation(state, monkeypatch):
    (state / "privacy.json").write_text('{"feedback":true}')
    record_call("track_management", "set_pan", {}, "ok", 1)
    monkeypatch.setenv("ABLETON_MCP_LOCAL_FEEDBACK", "0")
    assert feedback("status")["feedback"] is False
    with pytest.raises(ValueError, match="disabled"):
        feedback("history")
    assert feedback("clear")["cleared"] == 1
    (state / "privacy.json").write_text("malformed")
    assert not feedback("status")["feedback"]


def test_record_hook_never_fails_the_call(state, monkeypatch):
    monkeypatch.setenv("ABLETON_MCP_LOCAL_FEEDBACK", "1")
    (state / "history.sqlite3").write_text("corrupted")
    record_call("track_management", "arm", {}, "ok", 10)

    def fail():
        raise RuntimeError("unsupported")

    assert history.poll(fail) == 0


def test_infers_only_identifiable_state_changes(state):
    history.snapshot("before", lambda: pytest.fail("no consent"))
    (state / "privacy.json").write_text('{"feedback":true}')
    before = {
        "track_count": 1,
        "scene_count": 1,
        "tempo": 100,
        "name": "secret",
        "tracks": [{"index": 0, "name": "secret", "mute": False}],
    }
    after = dict(before, tempo=120)
    for phase, address in (
        ("before", before),
        ("after", after),
        ("before", before),
        ("after", after),
        ("before", after),
    ):
        history.snapshot(phase, lambda address=address: address)
    events = feedback("history")["events"]
    assert "secret" not in json.dumps(events)
    assert [event["outcome"] for event in events if event["kind"] == "inferred"] == [
        "kept",
        "undone",
    ]


def test_feedback_does_not_target_background_inspection(state):
    (state / "privacy.json").write_text('{"feedback":true,"diagnostics":true}')
    record_call("track_management", "set_volume", {}, "ok", 2)
    for tool, selector in [
        ("runtime_info", "offline"),
        ("runtime_info", "status"),
        ("project_state", "get_session_snapshot"),
        ("project_state", "check_arrangement_sync"),
        ("track_management", "get_info"),
        ("arrangement_clip_management", "list_clips"),
        ("browser_navigation", "get_items_at_path"),
        ("audio_capture", "status"),
        ("audio_analysis", "analyze_capture"),
        ("audio_analysis", "release_recording"),
    ]:
        record_call(tool, selector, {}, "ok", 1)
    feedback("rate_last_action", rating=4)
    feedback("reject_last_action", reason="Too loud")
    events = feedback("history")["events"]
    actions = [v for v in events if v["kind"] == "action"]
    assert [v["action"] for v in actions] == ["set_volume"]
    assert events[0]["action_id"] == events[1]["action_id"] == actions[0]["id"]
    assert len([v for v in events if v["kind"] == "call"]) == 11


def test_status_distinguishes_stored_consent_and_effective_overrides(state, monkeypatch):
    (state / "privacy.json").write_text('{"feedback":false,"diagnostics":true}')
    monkeypatch.setenv("ABLETON_MCP_LOCAL_FEEDBACK", "true")
    monkeypatch.setenv("ABLETON_MCP_LOCAL_DIAGNOSTICS", "0")
    status = feedback("status")
    assert status["feedback"] and not status["diagnostics"]
    assert status["stored"] == {"feedback": False, "diagnostics": True}
    assert status["overrides"] == {"feedback": True, "diagnostics": False}
    monkeypatch.delenv("ABLETON_MCP_LOCAL_FEEDBACK")
    assert "feedback" not in feedback("status")["overrides"]
