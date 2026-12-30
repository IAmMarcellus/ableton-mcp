from MCP_Server.server.consolidated_browser import (
    ensure_playable_instrument_on_track,
    is_playable_device,
    track_has_playable_device,
)


class FakeAbleton:
    def __init__(self, browser_items, tracks_before, tracks_after=None):
        self.browser_items = browser_items
        self.tracks_before = tracks_before
        self.tracks_after = tracks_after or {}
        self.loaded_uri = None
        self.commands = []

    def send_command(self, command, params):
        self.commands.append((command, params))
        if command == "get_track_info":
            if self.loaded_uri and self.loaded_uri in self.tracks_after:
                return self.tracks_after[self.loaded_uri]
            return self.tracks_before
        if command == "get_browser_items_at_path":
            return self.browser_items.get(params["path"], {"items": []})
        if command == "load_browser_item":
            self.loaded_uri = params["item_uri"]
            return {
                "loaded": True,
                "item_name": self.loaded_uri.rsplit("#", 1)[-1],
                "item_uri": self.loaded_uri,
                "devices_after": [],
                "new_devices": [],
            }
        raise AssertionError(f"unexpected command: {command}")


def midi_track_with_devices(devices):
    return {
        "is_midi_track": True,
        "devices": devices,
    }


def test_blank_drum_rack_is_not_playable():
    device = {
        "name": "Drum Rack",
        "class_name": "DrumGroupDevice",
        "type": "drum_rack",
        "populated_pad_count": 0,
    }

    assert not is_playable_device(device)
    assert not track_has_playable_device(midi_track_with_devices([device]), "drums", [36])


def test_populated_drum_rack_is_playable():
    device = {
        "name": "Drum Rack",
        "class_name": "DrumGroupDevice",
        "type": "drum_rack",
        "populated_pad_count": 4,
    }

    assert is_playable_device(device)
    assert track_has_playable_device(midi_track_with_devices([device]), "drums", [36, 38])


def test_unplayable_drum_check_returns_warning_without_loading():
    ableton = FakeAbleton({}, midi_track_with_devices([]))

    result = ensure_playable_instrument_on_track(ableton, 0, "drums", [36, 38])

    assert result["status"] == "warning"
    assert result["playable"] is False
    assert result["loaded"] is False
    assert result["action"] == "not_playable"
    assert "no device was loaded automatically" in result["message"]
    assert ableton.loaded_uri is None
    assert ableton.commands == [("get_track_info", {"track_index": 0})]


def test_playable_drum_check_returns_ok_without_loading():
    ableton = FakeAbleton(
        {},
        midi_track_with_devices(
            [
                {
                    "name": "Core 808 Kit",
                    "class_name": "DrumGroupDevice",
                    "type": "drum_rack",
                    "populated_pad_count": 8,
                }
            ]
        ),
    )

    result = ensure_playable_instrument_on_track(ableton, 0, "drums", [36, 38])

    assert result["status"] == "ok"
    assert result["playable"] is True
    assert result["loaded"] is False
    assert result["action"] == "already_playable"
    assert result["message"] is None
    assert ableton.loaded_uri is None
