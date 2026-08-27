#!/usr/bin/env python3
"""
AbletonMCP Remote Script Test Tool
This script helps diagnose connection issues between the MCP server and Ableton Live Remote Script.
"""

import socket
import json
import time
import platform
import sys
import os

# Add the MCP_Server directory to the path so we can import utils
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'MCP_Server'))

try:
    from utils import get_ableton_connection_details
    print("✅ Successfully imported utils module")
except ImportError as e:
    print(f"❌ Failed to import utils: {e}")
    print("Using fallback connection details...")
    def get_ableton_connection_details(port=9877, is_wsl=False):
        if is_wsl:
            # Try to get Windows host IP for WSL
            try:
                with open('/etc/resolv.conf', 'r') as f:
                    for line in f:
                        if line.startswith('nameserver'):
                            return line.split()[1], port
            except:
                pass
        return 'localhost', port

def test_socket_connection():
    """Test basic socket connection to Ableton Remote Script"""
    print("\n🔌 Testing Socket Connection...")
    
    # Detect WSL environment
    is_wsl = 'microsoft' in platform.uname().release.lower() or 'wsl' in platform.uname().release.lower()
    print(f"WSL Environment: {is_wsl}")
    
    # Get connection details
    host, port = get_ableton_connection_details(9877, is_wsl)
    print(f"Attempting connection to: {host}:{port}")
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5.0)  # 5 second timeout
        
        result = sock.connect_ex((host, port))
        if result == 0:
            print("✅ Socket connection successful!")
            sock.close()
            return True
        else:
            print(f"❌ Socket connection failed with error code: {result}")
            return False
            
    except Exception as e:
        print(f"❌ Socket connection failed: {e}")
        return False

def test_command_communication():
    """Test sending a simple command to the Remote Script"""
    print("\n📡 Testing Command Communication...")
    
    is_wsl = 'microsoft' in platform.uname().release.lower() or 'wsl' in platform.uname().release.lower()
    host, port = get_ableton_connection_details(9877, is_wsl)
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(10.0)
        sock.connect((host, port))
        
        # Send a simple test command
        test_command = {
            "type": "get_session_info",
            "params": {}
        }
        
        message = json.dumps(test_command).encode('utf-8')
        sock.sendall(message)
        print(f"✅ Sent command: {test_command['type']}")
        
        # Try to receive response
        response_data = b''
        while True:
            try:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                response_data += chunk
                
                # Try to parse as JSON
                try:
                    response = json.loads(response_data.decode('utf-8'))
                    print("✅ Received valid JSON response:")
                    print(f"   Response keys: {list(response.keys())}")
                    
                    # Check for errors in the response
                    if 'error' in response:
                        print(f"   ⚠️  Error in response: {response['error']}")
                        return False
                    elif response.get('status') == 'error':
                        print(f"   ⚠️  Response error: {response.get('message')}")
                        return False
                    elif response.get('status') == 'success':
                        print("   ✅ Command executed successfully!")
                        sock.close()
                        return True
                    else:
                        print("   ⚠️  Unexpected response format (no status field)")
                        return False
                except json.JSONDecodeError:
                    # Not complete JSON yet, continue receiving
                    continue
                    
            except socket.timeout:
                print("⏰ Timeout waiting for response")
                break
                
        sock.close()
        
        if response_data:
            print(f"❌ Received incomplete response: {response_data[:100]}...")
        else:
            print("❌ No response received")
        return False
        
    except Exception as e:
        print(f"❌ Command communication failed: {e}")
        return False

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
    
    is_wsl = 'microsoft' in platform.uname().release.lower() or 'wsl' in platform.uname().release.lower()
    host, port = get_ableton_connection_details(9877, is_wsl)
    
    try:
        # Try to bind to the port to see if it's available
        test_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        test_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        test_sock.bind((host, port))
        test_sock.close()
        print(f"✅ Port {port} is available (not in use)")
        return "available"
    except OSError as e:
        if e.errno == 48:  # Address already in use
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
    print(f"Port Status: {'🔄 In Use' if port_status == 'in_use' else '✅ Available' if port_status == 'available' else '❌ Error'}")
    print(f"Socket Connection: {'✅ Success' if socket_ok else '❌ Failed'}")
    print(f"Command Communication: {'✅ Success' if command_ok else '❌ Failed'}")
    
    # Recommendations
    print("\n🎯 RECOMMENDATIONS:")
    if not ableton_mcp_path:
        print("1. Install the AbletonMCP Remote Script (see instructions above)")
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
    main()
