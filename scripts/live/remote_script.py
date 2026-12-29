#!/usr/bin/env python3
"""
AbletonMCP Remote Script Test Tool
This script helps diagnose connection issues between the MCP server and Ableton Live Remote Script.

Requires ABLETON_MCP_LIVE=1 to inspect a running Live instance.
"""

import errno
import os
import socket

if __package__ or __name__ != "__main__":
    from scripts.live import _diagnostics as live
else:
    import _diagnostics as live


def test_socket_connection():
    """Test basic socket connection to Ableton Remote Script"""
    print("\n🔌 Testing Socket Connection...")

    host, port = live.address(__name__)
    from ableton_mcp.transport.environment import running_in_wsl

    print(f"WSL Environment: {running_in_wsl()}")
    print(f"Attempting connection to: {host}:{port}")
    try:
        with socket.create_connection((host, port), timeout=5.0):
            print("✅ Socket connection successful!")
            return True
    except OSError as exc:
        print(f"❌ Socket connection failed: {exc}")
        return False


def test_command_communication():
    """Check that Live responds to a read-only command."""
    print("\n📡 Testing Command Communication...")
    response = live.send_command(__name__, "get_session_info")
    print(f"   Response keys: {list(response)}")
    if "error" in response:
        print(f"   ⚠️  Error in response: {response['error']}")
        return False
    if response.get("status") != "success":
        return False
    print("   ✅ Command executed successfully!")
    return True


def check_ableton_installation():
    """Check if Ableton Live is installed and find Remote Scripts directory"""
    print("\n🎵 Checking Ableton Live Installation...")

    # Common Ableton installation paths on macOS
    ableton_paths = [
        "/Applications/Ableton Live 11 Suite.app",
        "/Applications/Ableton Live 11 Standard.app",
        "/Applications/Ableton Live 11 Intro.app",
        "/Applications/Ableton Live 12 Suite.app",
        "/Applications/Ableton Live 12 Standard.app",
        "/Applications/Ableton Live 12 Intro.app",
    ]

    found_ableton = None
    for path in ableton_paths:
        if os.path.exists(path):
            found_ableton = path
            print(f"✅ Found Ableton Live at: {path}")
            break

    if not found_ableton:
        print("❌ Ableton Live not found in standard locations")
        print("   Please check if Ableton Live is installed")
        return None

    # Check Remote Scripts directory
    remote_scripts_path = os.path.join(found_ableton, "Contents/App-Resources/MIDI Remote Scripts")
    if os.path.exists(remote_scripts_path):
        print(f"✅ Remote Scripts directory found: {remote_scripts_path}")

        # Check if AbletonMCP is installed
        ableton_mcp_path = os.path.join(remote_scripts_path, "AbletonMCP")
        if os.path.exists(ableton_mcp_path):
            print("✅ AbletonMCP Remote Script is installed!")
            return ableton_mcp_path
        else:
            print("❌ AbletonMCP Remote Script NOT found in Remote Scripts directory")
            print(f"   Expected location: {ableton_mcp_path}")
            return None
    else:
        print(f"❌ Remote Scripts directory not found: {remote_scripts_path}")
        return None


def check_port_availability():
    """Check if port 9877 is available or in use"""
    print("\n🔍 Checking Port Availability...")

    host, port = live.address(__name__)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as test_sock:
            test_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            test_sock.bind((host, port))
        print(f"✅ Port {port} is available (not in use)")
        return "available"
    except OSError as e:
        if e.errno == errno.EADDRINUSE:  # Address already in use
            print(f"🔄 Port {port} is in use (this could be good - Remote Script might be running)")
            return "in_use"
        else:
            print(f"❌ Error checking port {port}: {e}")
            return "error"


def install_remote_script():
    """Provide instructions for installing the Remote Script"""
    print("\n📦 Remote Script Installation Instructions:")
    print("1. Find your Ableton Live installation directory")
    print("2. Navigate to: Contents/App-Resources/MIDI Remote Scripts/")
    print("3. Copy the 'AbletonMCP_Remote_Script' folder there")
    print("4. Rename it to just 'AbletonMCP' (remove '_Remote_Script')")
    print("5. Restart Ableton Live")
    print("6. Go to Preferences → Link/Tempo/MIDI")
    print("7. Select 'AbletonMCP' from the Control Surface dropdown")
    print("8. Set Input and Output to 'None'")


def main():
    """Run all diagnostic tests"""
    print("🚀 AbletonMCP Remote Script Diagnostic Tool")
    print("=" * 50)

    # Test 1: Check Ableton installation
    ableton_mcp_path = check_ableton_installation()

    # Test 2: Check port availability
    port_status = check_port_availability()

    # Test 3: Test socket connection
    socket_ok = test_socket_connection()

    # Test 4: Test command communication (only if socket works)
    command_ok = False
    if socket_ok:
        command_ok = test_command_communication()

    # Summary
    print("\n" + "=" * 50)
    print("📊 DIAGNOSTIC SUMMARY")
    print("=" * 50)

    print(f"Ableton Installation: {'✅ Found' if ableton_mcp_path else '❌ Not Found'}")
    print(f"Remote Script Installed: {'✅ Yes' if ableton_mcp_path else '❌ No'}")
    print(
        f"Port Status: {'🔄 In Use' if port_status == 'in_use' else '✅ Available' if port_status == 'available' else '❌ Error'}"
    )
    print(f"Socket Connection: {'✅ Success' if socket_ok else '❌ Failed'}")
    print(f"Command Communication: {'✅ Success' if command_ok else '❌ Failed'}")

    # Recommendations
    print("\n🎯 RECOMMENDATIONS:")
    if not ableton_mcp_path:
        print("1. Install the AbletonMCP Remote Script (see instructions below)")
    elif not socket_ok:
        print("1. Make sure Ableton Live is running")
        print("2. Check that AbletonMCP is selected in Control Surface preferences")
        print("3. Look for error messages in Ableton's Log.txt file")
    elif not command_ok:
        print("1. The Remote Script is running but not responding properly")
        print("2. Check Ableton's Log.txt for Python errors")
        print("3. Try restarting Ableton Live")
    else:
        print("🎉 Everything looks good! The Remote Script should be working.")

    if not ableton_mcp_path:
        install_remote_script()


if __name__ == "__main__":
    live.require_opt_in(__name__)
    raise SystemExit(main())
