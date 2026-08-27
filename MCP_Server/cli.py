#!/usr/bin/env python3
"""
Ableton MCP CLI - Command line interface for Ableton Live integration through MCP
"""

import argparse
import logging
import sys
import os
import platform
from typing import List, Optional
import importlib.metadata
import subprocess

from .utils import is_ableton_running

from .server import mcp, main as server_main

# Configure logging
logger = logging.getLogger("AbletonMCP-CLI")

def get_version() -> str:
    """Get the current version of the package."""
    try:
        return importlib.metadata.version("ableton-mcp")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"

def parse_args(args: Optional[List[str]] = None) -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        prog="ableton-mcp",
        description="Ableton Live integration through the Model Context Protocol",
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Server command
    server_parser = subparsers.add_parser("server", help="Start the MCP server")
    server_parser.add_argument(
        "--host", 
        type=str, 
        default="127.0.0.1", 
        help="Host to bind the server to (default: 127.0.0.1)"
    )
    server_parser.add_argument(
        "--port", 
        type=int, 
        default=8000, 
        help="Port to bind the server to (default: 8000)"
    )
    server_parser.add_argument(
        "--debug", 
        action="store_true", 
        help="Enable debug logging"
    )
    server_parser.add_argument(
        "--pool-size",
        type=int,
        default=None,
        help="Connection pool size (overrides ABLETON_MCP_POOL_SIZE). Default 4."
    )
    server_parser.add_argument(
        "--pool-timeout",
        type=float,
        default=None,
        help="Seconds to wait for a connection from the pool (overrides ABLETON_MCP_POOL_TIMEOUT). Default 5.0."
    )
    
    # Info command
    info_parser = subparsers.add_parser("info", help="Show information about the MCP server")
    
    # Version command
    version_parser = subparsers.add_parser("version", help="Show version information")
    
    # Install command for Ableton Live Remote Script
    install_parser = subparsers.add_parser(
        "install", 
        help="Install the Ableton Live Remote Script"
    )
    install_parser.add_argument(
        "--ableton-path", 
        type=str, 
        help="Path to Ableton Live installation (optional, will try to auto-detect)"
    )
    install_parser.add_argument(
        "--force", 
        action="store_true", 
        help="Force installation even if the script already exists"
    )
    
    return parser.parse_args(args)

def show_version() -> None:
    """Show version information."""
    print(f"Ableton MCP v{get_version()}")
    print("Ableton Live integration through the Model Context Protocol")
    print("https://github.com/itsuzef/ableton-mcp")

def show_info() -> None:
    """Show information about the MCP server."""
    print(f"Ableton MCP v{get_version()}")
    print("\nAvailable MCP functions:")
    
    # Get all registered functions from the MCP server
    functions = mcp.list_functions()
    for func in functions:
        print(f"  - {func}")
    
    print("\nFor more information, start the server and visit http://localhost:8000/docs")

def find_ableton_script_path() -> Optional[str]:
    """
    Attempt to find the Ableton Live Remote Scripts directory.
    Returns None if not found.
    """
    possible_paths = []

    # WSL paths
    uname = platform.uname().release.lower()
    if "standard-wsl" in uname:
        print("WSL detected")
        possible_paths.extend([
            # "/mnt/c/Users/Marcellus/AppData/Roaming/Ableton/Live 12.2.1/Preferences/User Remote Scripts",
            "/mnt/c/ProgramData/Ableton/Live 12 Suite/Resources/MIDI Remote Scripts",
            "/mnt/c/ProgramData/Ableton/Live 11 Suite/Resources/MIDI Remote Scripts",
            "/mnt/c/ProgramData/Ableton/Live 10 Suite/Resources/MIDI Remote Scripts",
            "/mnt/c/ProgramData/Ableton/Live 12/Resources/MIDI Remote Scripts",
            "/mnt/c/ProgramData/Ableton/Live 11/Resources/MIDI Remote Scripts",
            "/mnt/c/ProgramData/Ableton/Live 10/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files/Ableton/Live 12 Suite/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files/Ableton/Live 11 Suite/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files/Ableton/Live 10 Suite/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files/Ableton/Live 12/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files/Ableton/Live 11/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files/Ableton/Live 10/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files (x86)/Ableton/Live 12 Suite/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files (x86)/Ableton/Live 11 Suite/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files (x86)/Ableton/Live 10 Suite/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files (x86)/Ableton/Live 12/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files (x86)/Ableton/Live 11/Resources/MIDI Remote Scripts",
            "/mnt/c/Program Files (x86)/Ableton/Live 10/Resources/MIDI Remote Scripts",
        ])
    
    # macOS paths
    if sys.platform == "darwin":
        home = os.path.expanduser("~")
        possible_paths.extend([
            f"{home}/Music/Ableton/Live 12 Suite/Resources/MIDI Remote Scripts",
            f"{home}/Music/Ableton/Live 11 Suite/Resources/MIDI Remote Scripts",
            f"{home}/Music/Ableton/Live 10 Suite/Resources/MIDI Remote Scripts",
            f"{home}/Music/Ableton/Live 12/Resources/MIDI Remote Scripts",
            f"{home}/Music/Ableton/Live 11/Resources/MIDI Remote Scripts",
            f"{home}/Music/Ableton/Live 10/Resources/MIDI Remote Scripts",
            "/Applications/Ableton Live 12 Suite.app/Contents/App-Resources/MIDI Remote Scripts",
            "/Applications/Ableton Live 11 Suite.app/Contents/App-Resources/MIDI Remote Scripts",
            "/Applications/Ableton Live 10 Suite.app/Contents/App-Resources/MIDI Remote Scripts",
            "/Applications/Ableton Live 12.app/Contents/App-Resources/MIDI Remote Scripts",
            "/Applications/Ableton Live 11.app/Contents/App-Resources/MIDI Remote Scripts",
            "/Applications/Ableton Live 10.app/Contents/App-Resources/MIDI Remote Scripts",
        ])
    
    # Windows paths
    elif sys.platform == "win32":
        program_data = os.environ.get("ProgramData", "C:\\ProgramData")
        program_files = os.environ.get("ProgramFiles", "C:\\Program Files")
        program_files_x86 = os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")
        possible_paths.extend([
            f"{program_data}\\Ableton\\Live 12 Suite\\Resources\\MIDI Remote Scripts",
            f"{program_data}\\Ableton\\Live 11 Suite\\Resources\\MIDI Remote Scripts",
            f"{program_data}\\Ableton\\Live 10 Suite\\Resources\\MIDI Remote Scripts",
            f"{program_data}\\Ableton\\Live 12\\Resources\\MIDI Remote Scripts",
            f"{program_data}\\Ableton\\Live 11\\Resources\\MIDI Remote Scripts",
            f"{program_data}\\Ableton\\Live 10\\Resources\\MIDI Remote Scripts",
            f"{program_files}\\Ableton\\Live 12 Suite\\Resources\\MIDI Remote Scripts",
            f"{program_files}\\Ableton\\Live 11 Suite\\Resources\\MIDI Remote Scripts",
            f"{program_files}\\Ableton\\Live 10 Suite\\Resources\\MIDI Remote Scripts",
            f"{program_files}\\Ableton\\Live 12\\Resources\\MIDI Remote Scripts",
            f"{program_files}\\Ableton\\Live 11\\Resources\\MIDI Remote Scripts",
            f"{program_files}\\Ableton\\Live 10\\Resources\\MIDI Remote Scripts",
            f"{program_files_x86}\\Ableton\\Live 12 Suite\\Resources\\MIDI Remote Scripts",
            f"{program_files_x86}\\Ableton\\Live 11 Suite\\Resources\\MIDI Remote Scripts",
            f"{program_files_x86}\\Ableton\\Live 10 Suite\\Resources\\MIDI Remote Scripts",
            f"{program_files_x86}\\Ableton\\Live 12\\Resources\\MIDI Remote Scripts",
            f"{program_files_x86}\\Ableton\\Live 11\\Resources\\MIDI Remote Scripts",
            f"{program_files_x86}\\Ableton\\Live 10\\Resources\\MIDI Remote Scripts",
        ])
    
    # Linux paths
    elif sys.platform == "linux":
        home = os.path.expanduser("~")
        possible_paths.extend([
            f"{home}/.config/ableton/Live 12 Suite/Resources/MIDI Remote Scripts",
            f"{home}/.config/ableton/Live 11 Suite/Resources/MIDI Remote Scripts",
            f"{home}/.config/ableton/Live 10 Suite/Resources/MIDI Remote Scripts",
            f"{home}/.config/ableton/Live 12/Resources/MIDI Remote Scripts",
            f"{home}/.config/ableton/Live 11/Resources/MIDI Remote Scripts",
            f"{home}/.config/ableton/Live 10/Resources/MIDI Remote Scripts",
        ])
    
    # Check if any of the paths exist
    for path in possible_paths:
        if os.path.exists(path):
            return path
    
    return None

def install_remote_script(ableton_path: Optional[str] = None, force: bool = False) -> None:
    """Install the Ableton Live Remote Script."""
    # Determine the source path (where the Remote Script files are in our package)
    package_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    source_path = os.path.join(package_dir, "AbletonMCP_Remote_Script")
    
    if not os.path.exists(source_path):
        print(f"Error: Remote Script source directory not found at {source_path}")
        sys.exit(1)
    
    # Determine the target path (where to install in Ableton)
    target_base_path = ableton_path
    if not target_base_path:
        target_base_path = find_ableton_script_path()
        if not target_base_path:
            print("Error: Could not find Ableton Live Remote Scripts directory.")
            print("Please specify the path using --ableton-path")
            sys.exit(1)

    if not os.path.exists(target_base_path):
        print(f"Error: Target directory not found at {target_base_path}")
        print(f"{platform.uname()}")
        sys.exit(1)
    
    target_path = os.path.join(target_base_path, "AbletonMCP")
    
    # Check if the script is already installed
    if os.path.exists(target_path) and not force:
        print(f"Remote Script is already installed at {target_path}")
        print("Use --force to reinstall")
        return

    import shutil
    if force:
        shutil.rmtree(target_path, ignore_errors=True)
    
    # Create the target directory if it doesn't exist
    os.makedirs(target_path, exist_ok=True)
    
    # Copy all files from source to target
    for item in os.listdir(source_path):
        source_item = os.path.join(source_path, item)
        target_item = os.path.join(target_path, item)
        
        if os.path.isfile(source_item):
            shutil.copy2(source_item, target_item)
            print(f"Copied {item}")
        elif os.path.isdir(source_item):
            shutil.copytree(source_item, target_item, dirs_exist_ok=True)
            print(f"Copied directory {item}")

    audio_helper_path = os.path.join(target_path, "MaxForLive", "AbletonMCP_AudioCapture.amxd")
    if os.path.exists(audio_helper_path):
        print(f"Installed audio capture helper: {audio_helper_path}")
    else:
        print("Warning: audio capture helper was not found after install")
    program_change_helper_path = os.path.join(target_path, "MaxForLive", "AbletonMCP_ProgramChange.amxd")
    if os.path.exists(program_change_helper_path):
        print(f"Installed Program Change helper: {program_change_helper_path}")
    else:
        print("Warning: Program Change helper was not found after install")

    user_library_path = os.path.expanduser("~/Music/Ableton/User Library")
    if os.path.isdir(user_library_path):
        source_helper_dir = os.path.join(source_path, "MaxForLive")
        helper_targets = [
            (
                "audio capture",
                os.path.join(user_library_path, "Presets", "Audio Effects", "Max Audio Effect", "AbletonMCP"),
                ["AbletonMCP_AudioCapture.amxd", "AbletonMCP_AudioCapture.js"],
            ),
            (
                "Program Change",
                os.path.join(user_library_path, "Presets", "MIDI Effects", "Max MIDI Effect", "AbletonMCP"),
                ["AbletonMCP_ProgramChange.amxd", "AbletonMCP_ProgramChange.js"],
            ),
        ]
        for helper_name, user_helper_dir, helper_files in helper_targets:
            os.makedirs(user_helper_dir, exist_ok=True)
            for helper_file in helper_files:
                source_helper = os.path.join(source_helper_dir, helper_file)
                if os.path.exists(source_helper):
                    shutil.copy2(source_helper, os.path.join(user_helper_dir, helper_file))
            print(f"Installed browser-loadable {helper_name} helper to: {user_helper_dir}")
    else:
        print("Warning: Ableton User Library not found; helper auto-load may not work")

    is_wsl = 'wsl' in platform.uname().release.lower()
    if is_wsl:
        init_path = os.path.join(target_path, "__init__.py")
        with open(init_path, "r") as f:
            lines = f.readlines()
        lines[33] = "    is_wsl = True\n"
        with open(init_path, "w") as f:
            f.writelines(lines)
    
    print(f"\nSuccessfully installed Remote Script to {target_path}")
    print("\nAttempting to restart live...")
    # Below is commented out because we don't want to save blank projects during dev
    should_quit = is_ableton_running()
    """
    print("\nSaving and closing Ableton Live...")
    if should_quit:
        applescript = '''
        tell application "System Events"
            tell process "Live"
                keystroke "s" using {command}
            end tell
        end tell
        '''
    """

    # Detect if we're running in WSL
    is_wsl = 'wsl' in platform.uname().release.lower()
    
    if is_wsl:
        # For WSL, use Windows commands to quit Ableton Live
        print("\nDetected WSL environment, using Windows commands...")
        quit_result = subprocess.run(["powershell.exe", "-Command", "Get-Process | Where-Object {$_.ProcessName -like '*Live*' -or $_.ProcessName -like '*Ableton*'} | Stop-Process -Force"], capture_output=True, text=True)
        print(quit_result.stdout)
        
        if quit_result.returncode != 0 and should_quit:
            print("\nFailed to quit Live using PowerShell")
            # Try alternative method with taskkill
            alt_quit_result = subprocess.run(["cmd.exe", "/c", "taskkill /F /IM Live.exe /T 2>nul || taskkill /F /IM 'Ableton Live*.exe' /T 2>nul"], capture_output=True, text=True)
            if alt_quit_result.returncode != 0:
                print("\nFailed to quit Live with taskkill as well")
                print("\nIMPORTANT: You need to restart Ableton Live for the changes to take effect.")
                print("\nAfter restarting, enable the 'AbletonMCP_Remote_Script' in Ableton's MIDI preferences.")
                return
    else:
        # For non-WSL systems (macOS/Linux), use pkill
        quit_result = subprocess.run(["pkill", "-x", "Live"], capture_output=True, text=True)
        print(quit_result.stdout)
        
        if quit_result.returncode != 0 and should_quit:
            print("\nFailed to quit Live")
            print("\nIMPORTANT: You need to restart Ableton Live for the changes to take effect.")
            print("\nAfter restarting, enable the 'AbletonMCP_Remote_Script' in Ableton's MIDI preferences.")
            return

    print(f"\nSuccessfully quit Live | still running: {is_ableton_running()}")

    # Wait a moment for the process to fully terminate
    import time
    time.sleep(2)

    if platform.system() == "Darwin":
        applescript = '''
        tell application "Ableton Live 12 Suite"
            activate
        tell application "System Events"
            tell process "Live"
                keystroke "y"
            end tell
        end tell
        end tell
        delay 1
        tell application "Windsurf"
            activate
        end tell
        '''
        start_result = subprocess.run(["osascript", "-e", applescript], capture_output=True, text=True)
        if start_result.returncode != 0:
            print(f"\nNote: osascript failed (likely due to permissions). Trying alternative method...")
            # Fallback to simple 'open' command
            start_result = subprocess.run(["open", "-a", "Ableton Live 12 Suite"], capture_output=True, text=True)

        if start_result.returncode != 0:
            print(f"\nFailed to start Live | still running: {is_ableton_running()}")
            print(start_result.stderr)
            return
        print("\nRestarted Live")
    elif is_wsl:
        # For WSL, try to start Ableton Live using Windows commands
        print("\nAttempting to start Ableton Live...")
        
        # Common Ableton Live installation paths on Windows
        ableton_paths = [
            "'C:\\ProgramData\\Ableton\\Live 12 Suite\\Program\\Ableton Live 12 Suite.exe'",
            "'C:\\ProgramData\\Ableton\\Live 11 Suite\\Program\\Ableton Live 11 Suite.exe'",
            "'C:\\Program Files\\Ableton\\Live 12 Suite\\Program\\Ableton Live 12 Suite.exe'",
            "'C:\\Program Files\\Ableton\\Live 11 Suite\\Program\\Ableton Live 11 Suite.exe'"
        ]
        
        started = False
        for path in ableton_paths:
            start_result = subprocess.run(["powershell.exe", "-Command", f"if (Test-Path {path}) {{ Start-Process {path}; exit 0 }} else {{ exit 1 }}"], capture_output=True, text=True)
            if start_result.returncode == 0:
                print(f"\nStarted Ableton Live from {path}")
                started = True
                break
        
        if not started:
            print("\nCould not find Ableton Live installation.")
            print("\nPlease start Ableton Live manually.")
            print("\nAfter starting, enable the 'AbletonMCP_Remote_Script' in Ableton's MIDI preferences.")
            return
        
        # Wait for Ableton to start
        print("\nWaiting for Ableton Live to start...")
        time.sleep(5)
        

        print("\nRestarted Live successfully")
            
        # Handle recovery dialog by sending 'y' keystroke (similar to macOS)
        print("\nHandling potential recovery dialog...")
        time.sleep(2)  # Wait a bit more for the dialog to appear
            
        # Use PowerShell to send 'y' keystroke to Ableton Live window
        recovery_result = subprocess.run([
            "powershell.exe", "-Command", 
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$processes = Get-Process | Where-Object {$_.ProcessName -like '*Live*' -or $_.MainWindowTitle -like '*Ableton Live*'}; "
            "if ($processes) { "
            "    $process = $processes[0]; "
            "    [System.Windows.Forms.SendKeys]::SendWait('y'); "
            "    Start-Sleep -Milliseconds 500; "
            "}"
        ], capture_output=True, text=True)
            
        if recovery_result.returncode == 0:
            print("\nSent recovery dialog response")
        else:
            print("\nNote: Could not send recovery dialog response (this is normal if no dialog appeared)")
        print("\nAbleton Live may still be starting up...")
    else:
        print("\nAutomatic restart is only supported on macOS and Windows WSL.")
        print("\nPlease restart Ableton Live manually for the changes to take effect.")

def main() -> None:
    """Main entry point for the CLI."""
    args = parse_args()
    
    if args.command == "server":
        # Configure logging level
        if args.debug:
            logging.getLogger().setLevel(logging.DEBUG)
        
        # Start the server
        print(f"Starting Ableton MCP server v{get_version()} on http://{args.host}:{args.port}")
        print("Press Ctrl+C to stop the server")
        
        # Set environment variables for the server
        os.environ["MCP_HOST"] = args.host
        os.environ["MCP_PORT"] = str(args.port)
        # Optional tuning for connection pool
        if args.pool_size is not None:
            os.environ["ABLETON_MCP_POOL_SIZE"] = str(args.pool_size)
        if args.pool_timeout is not None:
            os.environ["ABLETON_MCP_POOL_TIMEOUT"] = str(args.pool_timeout)
        
        # Run the server
        server_main()
    
    elif args.command == "version":
        show_version()
    
    elif args.command == "info":
        show_info()
    
    elif args.command == "install":
        install_remote_script(args.ableton_path, args.force)
    
    else:
        # If no command is provided, show help
        parse_args(["--help"])

if __name__ == "__main__":
    main()
