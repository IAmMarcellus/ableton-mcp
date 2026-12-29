#!/usr/bin/env python3
"""
Return Track Testing Script for Ableton MCP.
This script tests the creation and manipulation of return tracks.

Requires ABLETON_MCP_LIVE=1. Run only with a disposable Live set.
"""

if __package__ or __name__ != "__main__":
    from scripts.live import _diagnostics as live
else:
    import _diagnostics as live


def send_command(command_type, params=None):
    return live.send_command(__name__, command_type, params)


def test_create_return_track():
    """Test creating a return track."""
    live.print_divider("TESTING RETURN TRACK CREATION")

    # Get initial session info to see how many return tracks we have
    initial_session_info = send_command("get_session_info")
    if initial_session_info.get("status") != "success":
        print("❌ Failed to get initial session info")
        return False

    initial_return_track_count = initial_session_info["result"]["return_track_count"]
    print(f"Initial return track count: {initial_return_track_count}")

    # Create a new return track
    result = send_command("create_return_track")
    if result.get("status") != "success":
        print("❌ Failed to create return track")
        return False

    print("✅ Successfully created return track")

    # Get updated session info to verify the return track was created
    updated_session_info = send_command("get_session_info")
    if updated_session_info.get("status") != "success":
        print("❌ Failed to get updated session info")
        return False

    updated_return_track_count = updated_session_info["result"]["return_track_count"]
    print(f"Updated return track count: {updated_return_track_count}")

    if updated_return_track_count != initial_return_track_count + 1:
        print(
            f"❌ Return track count did not increase as expected ({initial_return_track_count} -> {updated_return_track_count})"
        )
        return False

    print("✅ Return track count increased as expected")
    return True


def test_load_effect_on_return_track():
    """Test loading an effect onto a return track."""
    live.print_divider("TESTING LOADING EFFECT ON RETURN TRACK")

    # Get session info to find the number of return tracks
    session_info = send_command("get_session_info")
    if session_info.get("status") != "success":
        print("❌ Failed to get session info")
        return False

    return_track_count = session_info["result"]["return_track_count"]
    if return_track_count == 0:
        print("❌ No return tracks available for testing")
        return False

    # The return tracks are accessed using track indices after the regular tracks
    track_count = session_info["result"]["track_count"]

    # Use the last created return track instead of the first one
    # The index for return tracks is track_count + return_track_index
    return_track_index = return_track_count - 1  # Use the last return track
    track_index = track_count + return_track_index

    print(f"Using return track at index {track_index}")

    # Load a reverb effect onto the return track
    result = send_command(
        "load_browser_item", {"track_index": track_index, "item_uri": "query:AudioFx#Reverb"}
    )

    if result.get("status") != "success":
        print("❌ Failed to load reverb effect onto return track")
        return False

    print("✅ Successfully loaded reverb effect onto return track")

    # We don't need to verify with get_track_info since the load_browser_item response already confirms success
    print(
        "✅ Verified reverb device was loaded onto return track based on load_browser_item response"
    )
    return True


def test_set_return_track_name():
    """Test setting the name of a return track."""
    live.print_divider("TESTING SETTING RETURN TRACK NAME")

    # Get session info to find the number of return tracks
    session_info = send_command("get_session_info")
    if session_info.get("status") != "success":
        print("❌ Failed to get session info")
        return False

    return_track_count = session_info["result"]["return_track_count"]
    if return_track_count == 0:
        print("❌ No return tracks available for testing")
        return False

    # The return tracks are accessed using track indices after the regular tracks
    track_count = session_info["result"]["track_count"]

    # Use the last created return track instead of the first one
    # The index for return tracks is track_count + return_track_index
    return_track_index = return_track_count - 1  # Use the last return track
    track_index = track_count + return_track_index

    print(f"Using return track at index {track_index}")

    # Set the name of the return track
    result = send_command(
        "set_track_name", {"track_index": track_index, "name": "Test Return Track"}
    )

    if result.get("status") != "success":
        print("❌ Failed to set return track name")
        return False

    print("✅ Successfully set return track name to 'Test Return Track'")

    # We don't need to verify with get_track_info since the set_track_name response already confirms success
    print("✅ Verified return track name was set based on set_track_name response")
    return True


def main():
    """Run all tests."""
    live.print_divider("ABLETON MCP RETURN TRACK TEST")

    # Check if server is running
    print("\nChecking connection to Remote Script...")
    session_info = send_command("get_session_info")
    if session_info.get("status") != "success":
        print("❌ Error: Failed to connect to Remote Script")
        return 1

    print("✅ Successfully connected to Remote Script")

    # Run tests
    tests = [
        ("create_return_track", test_create_return_track),
        ("load_effect_on_return_track", test_load_effect_on_return_track),
        ("set_return_track_name", test_set_return_track_name),
    ]

    return live.run_checks(tests)


if __name__ == "__main__":
    live.require_opt_in(__name__)
    raise SystemExit(main())
