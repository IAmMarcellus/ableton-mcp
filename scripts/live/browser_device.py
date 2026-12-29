#!/usr/bin/env python3
"""
Test script for Browser and Device Management functionality in Ableton MCP.
This script tests:
1. get_browser_tree
2. get_browser_items_at_path
3. load_instrument_or_effect
4. drum_rack_management

Requires ABLETON_MCP_LIVE=1. Run only with a disposable Live set.
"""

if __package__ or __name__ != "__main__":
    from scripts.live import _diagnostics as live
else:
    import _diagnostics as live


def send_command(command_type, params=None):
    return live.send_command(__name__, command_type, params)


def test_get_browser_tree():
    """Test the get_browser_tree command."""
    live.print_divider("TESTING GET BROWSER TREE")

    # Test with default category_type
    result = send_command("get_browser_tree")
    if result.get("status") != "success":
        print("❌ Failed to get browser tree with default category_type")
        return False

    # Test with specific category_type
    for category_type in ["instruments", "audio_effects", "midi_effects", "drums", "sounds"]:
        result = send_command("get_browser_tree", {"category_type": category_type})
        if result.get("status") != "success":
            print(f"❌ Failed to get browser tree for category_type: {category_type}")
            return False
        print(f"✅ Successfully retrieved browser tree for: {category_type}")

    return True


def test_get_browser_items_at_path():
    """Test the get_browser_items_at_path command."""
    live.print_divider("TESTING GET BROWSER ITEMS AT PATH")

    # Test with root paths
    root_paths = ["instruments", "audio_effects", "midi_effects", "drums", "sounds"]
    for path in root_paths:
        result = send_command("get_browser_items_at_path", {"path": path})
        if result.get("status") != "success":
            print(f"❌ Failed to get browser items at path: {path}")
            return False
        print(f"✅ Successfully retrieved browser items at path: {path}")

    # Try to find a valid subpath for audio effects
    result = send_command("get_browser_items_at_path", {"path": "audio_effects"})
    if result.get("status") == "success" and "items" in result.get("result", {}):
        items = result["result"]["items"]
        if items and len(items) > 0:
            # Find a folder to navigate into
            for item in items:
                if item.get("is_folder", False):
                    subpath = f"audio_effects/{item['name']}"
                    sub_result = send_command("get_browser_items_at_path", {"path": subpath})
                    if sub_result.get("status") == "success":
                        print(f"✅ Successfully retrieved browser items at subpath: {subpath}")
                        break

    return True


def test_load_instrument_or_effect():
    """Test the load_instrument_or_effect command."""
    live.print_divider("TESTING LOAD INSTRUMENT OR EFFECT")

    # First, create a MIDI track to load the instrument/effect onto
    track_result = send_command("create_midi_track")
    if track_result.get("status") != "success" or "index" not in track_result.get("result", {}):
        print("❌ Failed to create a MIDI track for testing")
        return False

    track_index = track_result["result"]["index"]
    print(f"✅ Created MIDI track at index {track_index}")

    # Rename the track for clarity
    rename_result = send_command(
        "set_track_name", {"track_index": track_index, "name": "Device Test Track"}
    )
    if rename_result.get("status") == "success":
        print("✅ Renamed track to 'Device Test Track'")

    # Try to load an EQ Eight effect
    # IMPORTANT: The server actually sends "load_browser_item" to the Remote Script,
    # not "load_instrument_or_effect"
    eq_result = send_command(
        "load_browser_item", {"track_index": track_index, "item_uri": "query:AudioFx#EQ%20Eight"}
    )

    if eq_result.get("status") == "success":
        print("✅ Successfully loaded EQ Eight onto the track")
        return True
    else:
        print(f"❌ Failed to load EQ Eight. Error: {eq_result.get('message', 'Unknown error')}")
        print("This functionality might not be implemented correctly.")
        return False


def test_drum_rack_management():
    """Test the drum_rack_management command."""
    live.print_divider("TESTING DRUM RACK MANAGEMENT")

    # First, create a MIDI track to load the drum rack onto
    track_result = send_command("create_midi_track")
    if track_result.get("status") != "success" or "index" not in track_result.get("result", {}):
        print("❌ Failed to create a MIDI track for testing")
        return False

    track_index = track_result["result"]["index"]
    print(f"✅ Created MIDI track at index {track_index}")

    # Rename the track for clarity
    rename_result = send_command(
        "set_track_name", {"track_index": track_index, "name": "Drum Kit Test Track"}
    )
    if rename_result.get("status") == "success":
        print("✅ Renamed track to 'Drum Kit Test Track'")

    # Create a blank Drum Rack through the dedicated pad-management command.
    rack_result = send_command(
        "drum_rack_management",
        {
            "action": "create",
            "track_index": track_index,
            "rack_uri": "query:Drums#Drum%20Rack",
            "pads": [],
        },
    )

    if rack_result.get("status") != "success":
        print(f"❌ Failed to load drum rack. Error: {rack_result.get('message', 'Unknown error')}")
        return False

    rack_index = rack_result.get("result", {}).get("rack_device_index")
    if rack_index is None:
        print("❌ Drum Rack create response did not include rack_device_index")
        return False

    print(f"✅ Successfully created Drum Rack at device index {rack_index}")

    inspect_result = send_command(
        "drum_rack_management",
        {
            "action": "inspect",
            "track_index": track_index,
            "rack_device_index": rack_index,
            "include_empty": True,
            "notes": [36, 38, 42],
        },
    )

    if inspect_result.get("status") == "success":
        print("✅ Successfully inspected Drum Rack pads")
        return True
    else:
        print(
            f"❌ Failed to inspect Drum Rack. Error: {inspect_result.get('message', 'Unknown error')}"
        )
        return False


def main():
    """Run all tests."""
    live.print_divider("ABLETON MCP BROWSER & DEVICE MANAGEMENT TEST")

    # Check if server is running
    print("\nChecking connection to Remote Script...")
    session_info = send_command("get_session_info")
    if session_info.get("status") != "success":
        print("❌ Error: Failed to connect to Remote Script")
        return 1

    print("✅ Successfully connected to Remote Script")

    # Run tests
    tests = [
        ("get_browser_tree", test_get_browser_tree),
        ("get_browser_items_at_path", test_get_browser_items_at_path),
        ("load_instrument_or_effect", test_load_instrument_or_effect),
        ("drum_rack_management", test_drum_rack_management),
    ]

    return live.run_checks(tests)


if __name__ == "__main__":
    live.require_opt_in(__name__)
    raise SystemExit(main())
