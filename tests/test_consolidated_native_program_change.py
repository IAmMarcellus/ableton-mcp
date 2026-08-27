import json

from MCP_Server.server import consolidated_native_program_change as native_pc


class FakeAbleton:
    def __init__(self):
        self.calls = []

    def send_command(self, command_type, payload, max_total_seconds=None):
        self.calls.append((command_type, dict(payload), max_total_seconds))
        if command_type == "get_session_info":
            return {"signature_numerator": 3, "signature_denominator": 4}
        return {"status": "ok", "command_type": command_type, "payload": payload}


class FakeConnection:
    def __init__(self, ableton):
        self.ableton = ableton

    def __enter__(self):
        return self.ableton

    def __exit__(self, exc_type, exc, traceback):
        return False


def test_native_program_change_send_converts_length_to_beats(monkeypatch):
    ableton = FakeAbleton()
    monkeypatch.setattr(native_pc, "get_ableton_connection", lambda: FakeConnection(ableton))

    result = native_pc.native_program_change(
        None,
        "send",
        track_index=4,
        params={
            "program": 8,
            "bank": 1,
            "length": 2.0,
            "reserved_name_prefix": "[Buddy PC]",
        },
    )

    payload = json.loads(result)
    assert payload["status"] == "ok"
    assert ableton.calls == [
        ("get_session_info", {}, None),
        (
            "send_native_program_change",
            {
                "track_index": 4,
                "program": 8,
                "bank": 1,
                "length": 6.0,
                "reserved_name_prefix": "[Buddy PC]",
            },
            15.0,
        ),
    ]


def test_native_program_change_status_uses_status_command(monkeypatch):
    ableton = FakeAbleton()
    monkeypatch.setattr(native_pc, "get_ableton_connection", lambda: FakeConnection(ableton))

    result = native_pc.native_program_change(
        None,
        "status",
        track_index=4,
        params={"reserved_name_prefix": "[Buddy PC]"},
    )

    payload = json.loads(result)
    assert payload["status"] == "ok"
    assert ableton.calls == [
        (
            "native_program_change_status",
            {"track_index": 4, "reserved_name_prefix": "[Buddy PC]"},
            10.0,
        )
    ]
