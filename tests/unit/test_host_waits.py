"""Bounded display ticks with fake Max sockets and lazy browser proxies."""

import json
from types import SimpleNamespace as Obj
from unittest.mock import MagicMock, Mock

import pytest

from AbletonMCP_Remote_Script import browser, max_helpers
from AbletonMCP_Remote_Script.audio_capture import AudioCaptureMixin
from AbletonMCP_Remote_Script.browser import BrowserMixin, BrowserSearchExhausted
from AbletonMCP_Remote_Script.midi_program_change import MidiProgramChangeMixin
from tests.helpers.live import FakeDevice, FakeSong, FakeTrack, complete


@pytest.fixture
def udp(monkeypatch):
    reply, request = MagicMock(), MagicMock()
    reply.getsockname.return_value = ("127.0.0.1", 4567)
    for sock in (reply, request):
        sock.__enter__.return_value = sock
        sock.settimeout.side_effect = AssertionError("Blocking timeout")
    reply.recvfrom.side_effect = BlockingIOError
    clock = Obj(now=0.0)
    monkeypatch.setattr(
        max_helpers,
        "socket",
        Obj(AF_INET=2, SOCK_DGRAM=2, socket=Mock(side_effect=[reply, request])),
    )
    monkeypatch.setattr(max_helpers, "time", Obj(monotonic=lambda: clock.now))
    return reply, request, clock


@pytest.mark.parametrize("action", ["status", "send", "start", "stop"])
def test_max_reply_can_arrive_on_a_later_tick(udp, action):
    reply, request, clock = udp
    op = max_helpers.exchange("Test", {"action": action}, 9878, 1)
    next(op)
    next(op)
    for sock in (reply, request):
        sock.setblocking.assert_called_once_with(False)
    request.sendto.assert_called_once()
    packet, destination = request.sendto.call_args.args
    assert destination == ("127.0.0.1", 9878)
    assert json.loads(packet)["reply_port"] == 4567
    clock.now = 0.2
    reply.recvfrom.side_effect = None
    reply.recvfrom.return_value = (b'{"status":"ok"}', ("127.0.0.1", 1234))
    assert complete(op) == {"status": "ok"}
    request.sendto.assert_called_once()
    reply.__exit__.assert_called_once()
    request.__exit__.assert_called_once()


@pytest.mark.parametrize("cancel", [False, True])
def test_cancel_or_timeout_never_replays_a_program_send(udp, cancel):
    reply, request, clock = udp
    op = MidiProgramChangeMixin()._send_program_change_helper_command({"action": "send"})
    next(op)
    if cancel:
        op.close()
    else:
        clock.now = 5
        with pytest.raises(RuntimeError, match="outcome unknown"):
            next(op)
    request.sendto.assert_called_once()
    reply.__exit__.assert_called_once()
    request.__exit__.assert_called_once()


@pytest.mark.parametrize(
    "params",
    [
        {"helper_status_attempts": 100000},
        {"helper_retry_delay": -1},
        {"helper_timeout": 1e6},
        {"helper_timeout": float("nan")},
        {"helper_timeout": True},
        {"helper_status_attempts": 4, "helper_timeout": 2},
        {"helper_port": 65536},
    ],
)
def test_malicious_delays_fail_before_any_reload(params):
    s = MidiProgramChangeMixin()
    s._reload_bridge_target = Mock()
    with pytest.raises(ValueError, match=r"[Hh]elper"):
        complete(s._ensure_midi_program_change_bridge({**params, "force_reload": True}))
    s._reload_bridge_target.assert_not_called()


def test_cancelled_unacknowledged_capture_stops_only_its_own_id(udp):
    reply, request, _ = udp
    op = AudioCaptureMixin()._send_audio_capture_helper_command(
        {"action": "start", "capture_id": "our-capture"}
    )
    next(op)
    op.close()
    packets = [json.loads(call.args[0]) for call in request.sendto.call_args_list]
    assert [(p["action"], p["capture_id"]) for p in packets] == [
        ("start", "our-capture"),
        ("stop", "our-capture"),
    ]
    reply.recvfrom.assert_called_once()


def test_program_send_revalidates_target_after_status(udp):
    reply, request, _ = udp
    host = MidiProgramChangeMixin()
    bridge = FakeDevice("AbletonMCP Program Change")
    track = FakeTrack(devices=[bridge, FakeDevice()])
    host._song = FakeSong([track])
    op = host._send_midi_program_change({"track_index": 0, "target_device_index": 1, "program": 2})
    next(op)
    track.devices[1] = FakeDevice()
    reply.recvfrom.side_effect = None
    reply.recvfrom.return_value = (b'{"status":"ok"}', ("127.0.0.1", 1234))
    with pytest.raises(ValueError, match="changed"):
        next(op)
    request.sendto.assert_called_once()
    assert json.loads(request.sendto.call_args.args[0])["action"] == "status"


def test_audio_status_waits_without_sleep(udp):
    surface = AudioCaptureMixin()
    surface._find_audio_capture_devices = Mock(return_value=[{"name": "Helper"}])
    op = surface._audio_capture_status()
    next(op)
    udp[2].now = 2.0
    assert complete(op)["status"] == "setup_required"


def _browser(children):
    host = BrowserMixin()
    app = Obj(browser=Obj(sounds=Obj(name="Sounds", children=children), load_item=Mock()))
    host.application = lambda: app
    host.log_message = Mock()
    host._song = FakeSong([FakeTrack()])
    return host


def test_legacy_listing_caps_large_lazy_directories():
    touched = []

    def siblings():
        for i in range(10000):
            touched.append(i)
            yield Obj(name=str(i))

    surface = _browser(siblings())
    result = complete(surface.get_browser_items_at_path("sounds"))
    assert result["truncated"] and len(result["items"]) == 512
    assert len(touched) <= 513


def test_path_lookup_bounds_suggestions_and_depth():
    host = _browser([Obj(name=f"Name-{i}") for i in range(64)])
    with pytest.raises(ValueError, match="Name-0") as exc:
        complete(host.get_browser_items_at_path("sounds/missing"))
    assert "Name-8" not in str(exc.value)
    with pytest.raises(ValueError, match="depth"):
        complete(host.get_browser_items_at_path("sounds" + "/folder" * 13))


def test_exhausted_uri_cannot_start_another_path_walk(monkeypatch):
    monkeypatch.setattr(browser, "BROWSER_SEARCH_MAX_NODES", 4)
    surface = _browser([Obj(name=str(i)) for i in range(10)])
    with pytest.raises(BrowserSearchExhausted):
        complete(surface._get_browser_item("query:Sounds#miss", "sounds"))
    with pytest.raises(BrowserSearchExhausted):
        complete(surface.get_browser_items_at_path("sounds/miss"))


@pytest.mark.parametrize("cancel", [True, False])
def test_cooperative_uri_lookup_cannot_load_after_cancellation_or_reorder(cancel):
    items = [Obj(name=str(i)) for i in range(1024)]
    items.append(Obj(name="Target", uri="query:Sounds#hit", is_loadable=True))
    surface = _browser(items)
    op = surface._load_browser_item(0, "query:Sounds#hit")
    next(op)
    if cancel:
        op.close()
    else:
        surface._song.tracks[0] = FakeTrack()
        with pytest.raises(ValueError, match="moved"):
            complete(op)
    surface.application().browser.load_item.assert_not_called()
