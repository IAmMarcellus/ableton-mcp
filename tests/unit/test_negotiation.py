"""Compatibility checks with in-memory peers, no Live connection."""

import json
import socket
from unittest.mock import Mock

import pytest

from ableton_mcp.transport.connection import AbletonConnection
from ableton_mcp.transport.protocol import CommandTooLarge, InvalidResponse, RemoteError


def _info():
    return {
        "script_version": "2.0",
        "protocol_version": 1,
        "instance_id": "instance",
        "max_request_bytes": 16 * 1024 * 1024,
        "capabilities": ["get_script_info", "get_session_info"],
        "permissions": {"get_script_info": True, "get_session_info": True},
    }


def test_negotiated_limit_applies_to_current_socket_only(monkeypatch):
    first, second = socket.socketpair()
    with first, second:
        conn = AbletonConnection(first)
        exchange = Mock(
            side_effect=[_info(), {"ok": True}, RemoteError("Unknown command: get_script_info")]
        )
        monkeypatch.setattr(conn, "_exchange", exchange)
        assert conn.max_request_bytes == 16 * 1024 * 1024
        assert conn.send_command("get_session_info", {"note": "X" * 4096}) == {"ok": True}
        conn.disconnect()
        conn.sock = second
        with pytest.raises(CommandTooLarge, match="4096"):
            conn.send_command("get_session_info", {"note": "X" * 4096})
        assert [json.loads(c.args[0])["type"] for c in exchange.call_args_list] == [
            "get_script_info",
            "get_session_info",
            "get_script_info",
        ]


def test_legacy_peer_reports_known_safe_defaults(monkeypatch):
    conn = AbletonConnection()
    mock = Mock(side_effect=RemoteError("Unknown command: get_script_info"))
    monkeypatch.setattr(conn, "_exchange", mock)
    assert conn.send_command("get_script_info")["legacy"]
    assert conn.max_request_bytes == 4096
    mock.assert_called_once()


@pytest.mark.parametrize(
    "invalid",
    [
        {"max_request_bytes": True},
        {"protocol_version": 2},
        {"capabilities": "get_session_info"},
        {"permissions": {"set_tempo": "false"}},
        {"instance_id": ""},
    ],
)
def test_invalid_handshake_is_not_a_downgrade(monkeypatch, invalid):
    conn = AbletonConnection()
    monkeypatch.setattr(conn, "_exchange", Mock(return_value=_info() | invalid))
    with pytest.raises(InvalidResponse):
        conn.send_command("get_script_info")


def test_real_peer_error_is_not_a_downgrade(monkeypatch):
    conn = AbletonConnection()
    monkeypatch.setattr(conn, "_exchange", Mock(side_effect=RemoteError("Permission refused")))
    with pytest.raises(RemoteError, match="Permission refused"):
        conn.send_command("get_script_info")


def test_each_explicit_handshake_reports_current_permissions(monkeypatch):
    conn = AbletonConnection()
    mock = Mock(side_effect=[_info(), _info() | {"permissions": {"get_session_info": False}}])
    monkeypatch.setattr(conn, "_exchange", mock)
    assert conn.send_command("get_script_info")["permissions"]["get_session_info"]
    assert not conn.send_command("get_script_info")["permissions"]["get_session_info"]


def test_existing_delete_cannot_bypass_guards_on_legacy_host(monkeypatch):
    conn = AbletonConnection()
    exchange = Mock(side_effect=RemoteError("Unknown command: get_script_info"))
    monkeypatch.setattr(conn, "_exchange", exchange)
    with pytest.raises(RemoteError, match="updated Remote Script"):
        conn.send_command("delete_arrangement_clip", {"track_index": 1, "clip_index": 1})
    exchange.assert_called_once()
    assert json.loads(exchange.call_args.args[0])["type"] == "get_script_info"


def test_replaced_script_cancels_unsent_retry_after_preflight(monkeypatch):
    from ableton_mcp.transport.connection import ConnectionLost, _Unsent

    conn = AbletonConnection()
    monkeypatch.setattr(conn, "connect", Mock(return_value=True))
    exchange = Mock(
        side_effect=[_info(), _Unsent("closed"), _info() | {"instance_id": "different"}]
    )
    monkeypatch.setattr(conn, "_exchange", exchange)
    conn.send_command("get_script_info")
    with pytest.raises(ConnectionLost, match="Script changed"):
        conn.send_command("delete_arrangement_clip", {"track_index": 1, "clip_index": 1})
    assert [json.loads(c.args[0])["type"] for c in exchange.call_args_list] == [
        "get_script_info",
        "delete_arrangement_clip",
        "get_script_info",
    ]


def test_rollback_failures_reach_text_only_clients():
    from ableton_mcp.transport.protocol import decode_response

    response = {
        "status": "error",
        "message": "Readback failed",
        "error": {"code": "edit_failed", "details": {"rollback_complete": False}},
    }
    with pytest.raises(RemoteError, match="Rollback incomplete") as failure:
        decode_response(json.dumps(response).encode())
    assert failure.value.error == response["error"]


@pytest.mark.parametrize(
    "command", ["create_arrangement_midi_clip", "duplicate_clip_to_arrangement"]
)
def test_arrangement_placement_cannot_bypass_negotiation(command, monkeypatch):
    conn = AbletonConnection()
    exchange = Mock(
        side_effect=[_info() | {"arrangement_no_overwrite": True}, {"ok": True}, _info()]
    )
    monkeypatch.setattr(conn, "_exchange", exchange)
    assert conn.send_command(command)["ok"]
    conn.disconnect()
    with pytest.raises(RemoteError, match="updated Remote Script"):
        conn.send_command(command)
    assert [json.loads(c.args[0])["type"] for c in exchange.call_args_list] == [
        "get_script_info",
        command,
        "get_script_info",
    ]
