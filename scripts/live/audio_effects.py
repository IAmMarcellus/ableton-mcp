#!/usr/bin/env python3
"""
Audio Effects Testing Script for Ableton MCP.
This script tests parameter control for various audio effects to ensure
the generic device parameter control implementation works across different devices.

Requires ABLETON_MCP_LIVE=1. Run only with a disposable Live set.
"""

if __package__ or __name__ != "__main__":
    from scripts.live import _diagnostics as live
else:
    import _diagnostics as live


def send_command(command_type, params=None):
    return live.send_command(__name__, command_type, params)


def setup_test_track(track_name="Audio Effects Test Track"):
    """Set up a test track and return its index."""
    live.print_divider(f"SETTING UP TEST TRACK: {track_name}")

    # Create a MIDI track
    track_result = send_command("create_midi_track")
    if track_result.get("status") != "success" or "index" not in track_result.get("result", {}):
        print("❌ Failed to create a MIDI track for testing")
        return None

    track_index = track_result["result"]["index"]
    print(f"✅ Created MIDI track at index {track_index}")

    # Rename the track for clarity
    rename_result = send_command("set_track_name", {"track_index": track_index, "name": track_name})
    if rename_result.get("status") == "success":
        print(f"✅ Renamed track to '{track_name}'")

    return track_index


def load_device(track_index, device_uri, device_name):
    """Load a device onto a track and return its index."""
    live.print_divider(f"LOADING DEVICE: {device_name}")

    if track_index is None:
        print("❌ Cannot load device without a valid track")
        return None

    # Load the device onto the track
    device_result = send_command(
        "load_browser_item", {"track_index": track_index, "item_uri": device_uri}
    )

    if device_result.get("status") != "success":
        print(
            f"❌ Failed to load {device_name}. Error: {device_result.get('message', 'Unknown error')}"
        )
        return None

    print(f"✅ Successfully loaded {device_name} onto the track")

    # Get track info to find the device index
    track_info = send_command("get_track_info", {"track_index": track_index})

    if track_info.get("status") != "success" or "devices" not in track_info.get("result", {}):
        print("❌ Failed to get track info")
        return None

    # Find the device
    devices = track_info["result"]["devices"]
    device_index = None
    for device in devices:
        if device_name in device.get("name", ""):
            device_index = device.get("index", 0)
            break

    if device_index is None:
        print(f"❌ Could not find {device_name} device in track")
        return None

    print(f"✅ Found {device_name} at device index {device_index}")

    return device_index


def test_device_parameters(track_index, device_index, device_name):
    """Test getting and setting parameters for a device."""
    live.print_divider(f"TESTING PARAMETERS FOR: {device_name}")

    if track_index is None or device_index is None:
        print("❌ Cannot test without track and device indices")
        return False

    # Get all parameters for the device
    params_result = send_command(
        "get_device_parameters", {"track_index": track_index, "device_index": device_index}
    )

    if params_result.get("status") != "success" or "parameters" not in params_result.get(
        "result", {}
    ):
        print(f"❌ Failed to get parameters for {device_name}")
        return False

    parameters = params_result["result"]["parameters"]
    print(f"✅ Successfully retrieved {len(parameters)} parameters for {device_name}")

    test_parameters = [
        param
        for param in parameters
        if param.get("name") != "Device On"
        and (not param.get("is_quantized") or "value_items" in param)
    ][:5]

    print(f"Selected {len(test_parameters)} parameters to test:")
    for param in test_parameters:
        print(
            f"  - {param.get('name')}: {param.get('value')} (min: {param.get('min')}, max: {param.get('max')})"
        )

    all_passed = True
    for param in test_parameters:
        if not check_parameter(track_index, device_index, param):
            all_passed = False
    return all_passed


def check_parameter(track_index, device_index, param):
    """Exercise each named option or the minimum, midpoint, and maximum."""
    name = param["name"]
    if param.get("is_quantized"):
        values = enumerate(param["value_items"])
    else:
        low, high = param.get("min", 0), param.get("max", 1)
        values = ((value, value) for value in (low, (low + high) / 2, high))

    all_passed = True
    for value, label in values:
        print(f"\nTesting {name} = {label}")
        response = send_command(
            "set_device_parameter",
            {
                "track_index": track_index,
                "device_index": device_index,
                "parameter_name": name,
                "value": value,
            },
        )
        if response.get("status") != "success":
            print(f"❌ Failed to set {name} to {label}")
            all_passed = False
            continue

        actual = response["result"]["value"]
        if abs(actual - value) < 0.01:
            print(f"✅ Set {name} to {label} (actual: {actual})")
        else:
            print(f"⚠️ Set {name} to {label}, but actual value is {actual}")
            all_passed = False
    return all_passed


def test_compressor(track_index):
    """Test parameter control for the Compressor device."""
    device_name = "Compressor"
    device_uri = "query:AudioFx#Compressor"

    device_index = load_device(track_index, device_uri, device_name)
    if device_index is None:
        return False

    return test_device_parameters(track_index, device_index, device_name)


def test_reverb(track_index):
    """Test parameter control for the Reverb device."""
    device_name = "Reverb"
    device_uri = "query:AudioFx#Reverb"

    device_index = load_device(track_index, device_uri, device_name)
    if device_index is None:
        return False

    return test_device_parameters(track_index, device_index, device_name)


def test_auto_filter(track_index):
    """Test parameter control for the Auto Filter device."""
    device_name = "Auto Filter"
    device_uri = "query:AudioFx#Auto%20Filter"

    device_index = load_device(track_index, device_uri, device_name)
    if device_index is None:
        return False

    return test_device_parameters(track_index, device_index, device_name)


def test_delay(track_index):
    """Test parameter control for the Delay device."""
    device_name = "Delay"
    device_uri = "query:AudioFx#Delay"

    device_index = load_device(track_index, device_uri, device_name)
    if device_index is None:
        return False

    return test_device_parameters(track_index, device_index, device_name)


def main():
    """Run all tests."""
    live.print_divider("ABLETON MCP AUDIO EFFECTS PARAMETER CONTROL TEST")

    # Check if server is running
    print("\nChecking connection to Remote Script...")
    session_info = send_command("get_session_info")
    if session_info.get("status") != "success":
        print("❌ Error: Failed to connect to Remote Script")
        return 1

    print("✅ Successfully connected to Remote Script")

    # Run tests for each device type
    tests = [
        ("compressor", lambda: test_compressor(setup_test_track("Compressor Test Track"))),
        ("reverb", lambda: test_reverb(setup_test_track("Reverb Test Track"))),
        ("auto_filter", lambda: test_auto_filter(setup_test_track("Auto Filter Test Track"))),
        ("delay", lambda: test_delay(setup_test_track("Delay Test Track"))),
    ]

    return live.run_checks(tests)


if __name__ == "__main__":
    live.require_opt_in(__name__)
    raise SystemExit(main())
