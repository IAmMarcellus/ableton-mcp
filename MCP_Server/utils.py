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
