import subprocess
from typing import Tuple
import psutil

def format_tree(item, indent=0):
    """Format a hierarchical tree structure for display"""
    output = ""
    if item:
        prefix = "  " * indent
        name = item.get("name", "Unknown")
        path = item.get("path", "")
        has_more = item.get("has_more", False)
        
        # Add this item
        output += f"{prefix}• {name}"
        if path:
            output += f" (path: {path})"
        if has_more:
            output += " [...]"
        output += "\n"
        
        # Add children
        for child in item.get("children", []):
            output += format_tree(child, indent + 1)
    return output


def _get_parameter_purpose(param_name: str) -> str:
    """Get a description of what a parameter does"""
    purposes = {
        'dry/wet': 'blend between original and processed signal',
        'mix': 'blend between original and processed signal', 
        'room size': 'size of the reverb space',
        'decay time': 'how long the reverb lasts',
        'time': 'delay time or rate of modulation',
        'feedback': 'amount of signal fed back into the delay',
        'frequency': 'cutoff frequency of the filter',
        'resonance': 'emphasis at the cutoff frequency',
        'ratio': 'amount of compression applied',
        'threshold': 'level where compression starts',
        'attack': 'how quickly the effect responds',
        'release': 'how quickly the effect stops',
        'gain': 'boost or cut in volume/frequency',
        'amount': 'intensity of the effect'
    }
    return purposes.get(param_name, 'controls an aspect of the effect')

def get_ableton_connection_details(port: int = 9877, is_wsl: bool = False) -> Tuple[str, int]:
    """Get the appropriate host and port for Ableton connection based on environment
    
    Args:
        port: The port to use (default: 9877)
        
    Returns:
        Tuple of (host, port) - host will be localhost for standard environments,
        or the Windows host IP for WSL environments
    """
    
    if is_wsl:
        # Auto-detect Windows host IP from WSL
        try:
            # Try using subprocess first (more reliable)
            result = subprocess.run(['cat', '/etc/resolv.conf'], capture_output=True, text=True)
            for line in result.stdout.split('\n'):
                if 'nameserver' in line:
                    windows_host = line.split()[-1]
                    return windows_host, port
        except Exception:
            # Fallback to direct file reading
            try:
                with open('/etc/resolv.conf', 'r') as f:
                    for line in f:
                        if 'nameserver' in line:
                            windows_host = line.split()[-1]
                            return windows_host, port
            except Exception:
                pass
        
        # Final fallback to common WSL2 gateway
        return "172.20.240.1", port
    else:
        # Standard localhost connection
        return "localhost", port

def is_ableton_running():
    for proc in psutil.process_iter(['name']):
        try:
            name = proc.info['name'] or ''
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        if 'Live' in name or 'Ableton Live' in name:
            return True
    return False
