from MCP_Server.server.consolidated_midi_program_change import (
    _retry_after_program_change_bridge_load,
)


class FakeAbleton:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def send_command(self, command_type, payload, max_total_seconds=15.0):
        self.calls.append((command_type, dict(payload), max_total_seconds))
        return self.responses.pop(0)


def test_retry_after_program_change_bridge_load_uses_updated_target_index():
    initial_result = {
        "status": "setup_required",
        "target_device_index": 1,
        "bridge_device_index": 0,
        "helper_ready": False,
    }
    final_result = {"status": "sent", "target_device_index": 1}
    ableton = FakeAbleton([final_result])

    result = _retry_after_program_change_bridge_load(
        ableton,
        "send_midi_program_change",
        {
            "track_index": 0,
            "target_device_index": 0,
            "program": 8,
            "post_load_attempts": 1,
            "post_load_retry_delay": 0,
        },
        initial_result,
    )

    assert result == final_result
    assert ableton.calls == [
        (
            "send_midi_program_change",
            {
                "track_index": 0,
                "target_device_index": 1,
                "program": 8,
                "load_if_missing": False,
            },
            15.0,
        )
    ]


def test_retries_cannot_reload_helpers_or_repeat_a_successful_send():
    client = FakeAbleton([{"status": "sent"}])
    initial = {"status": "setup_required", "bridge_device_index": 0, "helper_ready": False}
    result = _retry_after_program_change_bridge_load(
        client,
        "send_midi_program_change",
        {"force_reload": True, "reload_helper": True, "post_load_retry_delay": 0},
        initial,
    )
    assert result["status"] == "sent"
    assert client.calls == [("send_midi_program_change", {"load_if_missing": False}, 15.0)]


def test_retry_limits_are_validated_before_any_bridge_changes():
    import pytest

    from ableton_mcp.operations.midi_program_change import ensure_bridge

    client = FakeAbleton([])
    for field, value in [
        ("post_load_attempts", 1e12),
        ("post_load_retry_delay", float("inf")),
        ("helper_timeout", 1e9),
        ("helper_status_attempts", True),
    ]:
        with pytest.raises(ValueError, match=field):
            ensure_bridge(
                client, {"track_index": 0, "params": {"target_device_index": 0, field: value}}
            )
    assert not client.calls
