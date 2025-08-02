# Consolidated browser functionality for AbletonMCP
import json
import logging
from typing import Dict, Any, Optional
from mcp.server.fastmcp import Context
from . import mcp, get_ableton_connection
from ..utils import format_tree

logger = logging.getLogger("AbletonMCPServer")

@mcp.tool()
def browser_navigation(ctx: Context, action: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Navigate the Ableton browser.
    
    Parameters:
    - action: The action to perform
    - params: Optional parameters for the action
    
    Actions:
    - get_tree: Get hierarchical tree of browser categories (params: {"category_type": str})
    - get_items_at_path: Get browser items at a specific path (params: {"path": str})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "get_tree":
                category_type = params.get("category_type", "all")
                result = ableton.send_command("get_browser_tree", {
                    "category_type": category_type
                })
                
                # Check if we got any categories
                if "available_categories" in result and len(result.get("categories", [])) == 0:
                    available_cats = result.get("available_categories", [])
                    return (f"No categories found for '{category_type}'. "
                           f"Available browser categories: {', '.join(available_cats)}")
                
                # Format the tree in a more readable way
                total_folders = result.get("total_folders", 0)
                formatted_output = f"Browser tree for '{category_type}' (showing {total_folders} folders):\n\n"
                
                # Format each category
                for category in result.get("categories", []):
                    formatted_output += format_tree(category)
                    formatted_output += "\n"
                
                return formatted_output
                
            elif action == "get_items_at_path":
                path = params.get("path")
                if path is None:
                    return "Error: path parameter is required for get_items_at_path action"
                
                result = ableton.send_command("get_browser_items_at_path", {
                    "path": path
                })
                
                # Check if there was an error with available categories
                if "error" in result and "available_categories" in result:
                    error = result.get("error", "")
                    available_cats = result.get("available_categories", [])
                    return (f"Error: {error}\n"
                           f"Available browser categories: {', '.join(available_cats)}")
                
                return json.dumps(result, indent=2)
            
            else:
                return f"Error: Unknown action '{action}'. Available actions: get_tree, get_items_at_path"
            
    except Exception as e:
        error_msg = str(e)
        if "Browser is not available" in error_msg:
            logger.error(f"Browser is not available in Ableton: {error_msg}")
            return f"Error: The Ableton browser is not available. Make sure Ableton Live is fully loaded and try again."
        elif "Could not access Live application" in error_msg:
            logger.error(f"Could not access Live application: {error_msg}")
            return f"Error: Could not access the Ableton Live application. Make sure Ableton Live is running and the Remote Script is loaded."
        else:
            logger.error(f"Error in browser_navigation: {error_msg}")
            return f"Error in browser_navigation: {error_msg}"

@mcp.tool()
def browser_loading(ctx: Context, action: str, params: Optional[Dict[str, Any]] = None) -> str:
    """
    Load instruments and effects from the browser.
    
    Parameters:
    - action: The action to perform
    - params: Optional parameters for the action
    
    Actions:
    - load_instrument_or_effect: Load an instrument or effect (params: {"track_index": int, "uri": str})
    - load_drum_kit: Load a drum kit (params: {"track_index": int, "rack_uri": str, "kit_path": str})
    """
    try:
        with get_ableton_connection() as ableton:
            params = params or {}
            
            if action == "load_instrument_or_effect":
                track_index = params.get("track_index")
                uri = params.get("uri")
                
                if track_index is None or uri is None:
                    return "Error: track_index and uri parameters are required for load_instrument_or_effect action"
                    
                result = ableton.send_command("load_browser_item", {
                    "track_index": track_index,
                    "item_uri": uri
                })
                
                # Check if the instrument was loaded successfully
                if result.get("loaded", False):
                    new_devices = result.get("new_devices", [])
                    if new_devices:
                        return f"Loaded instrument with URI '{uri}' on track {track_index}. New devices: {', '.join(new_devices)}"
                    else:
                        devices = result.get("devices_after", [])
                        return f"Loaded instrument with URI '{uri}' on track {track_index}. Devices on track: {', '.join(devices)}"
                else:
                    return f"Failed to load instrument with URI '{uri}'"
                    
            elif action == "load_drum_kit":
                track_index = params.get("track_index")
                rack_uri = params.get("rack_uri")
                kit_path = params.get("kit_path")
                
                if track_index is None or rack_uri is None or kit_path is None:
                    return "Error: track_index, rack_uri, and kit_path parameters are required for load_drum_kit action"
                    
                # Step 1: Load the drum rack
                result = ableton.send_command("load_browser_item", {
                    "track_index": track_index,
                    "item_uri": rack_uri
                })
                
                if not result.get("loaded", False):
                    return f"Failed to load drum rack with URI '{rack_uri}'"
                
                # Step 2: Get the drum kit items at the specified path
                kit_result = ableton.send_command("get_browser_items_at_path", {
                    "path": kit_path
                })
                
                if "error" in kit_result:
                    return f"Loaded drum rack but failed to find drum kit: {kit_result.get('error')}"
                
                # Step 3: Find a loadable drum kit
                kit_items = kit_result.get("items", [])
                loadable_kits = [item for item in kit_items if item.get("is_loadable", False)]
                
                if not loadable_kits:
                    return f"Loaded drum rack but no loadable drum kits found at '{kit_path}'"
                
                # Step 4: Load the first loadable kit
                kit_uri = loadable_kits[0].get("uri")
                load_result = ableton.send_command("load_browser_item", {
                    "track_index": track_index,
                    "item_uri": kit_uri
                })
                
                return f"Loaded drum rack and kit '{loadable_kits[0].get('name')}' on track {track_index}"
                
            else:
                return f"Error: Unknown action '{action}'. Available actions: load_instrument_or_effect, load_drum_kit"
            
    except Exception as e:
        error_msg = str(e)
        if "Browser is not available" in error_msg:
            logger.error(f"Browser is not available in Ableton: {error_msg}")
            return f"Error: The Ableton browser is not available. Make sure Ableton Live is fully loaded and try again."
        elif "Could not access Live application" in error_msg:
            logger.error(f"Could not access Live application: {error_msg}")
            return f"Error: Could not access the Ableton Live application. Make sure Ableton Live is running and the Remote Script is loaded."
        else:
            logger.error(f"Error in browser_loading: {error_msg}")
            return f"Error in browser_loading: {error_msg}"