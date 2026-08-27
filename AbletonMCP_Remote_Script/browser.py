# Browser-related functionality for AbletonMCP Remote Script
import traceback


class BrowserMixin:
    """Mixin class containing browser-related methods for AbletonMCP"""
    
    def get_browser_tree(self, category_type="all"):
        """
        Get a simplified tree of browser categories.
        
        Args:
            category_type: Type of categories to get ('all', 'instruments', 'sounds', etc.)
            
        Returns:
            Dictionary with the browser tree structure
        """
        try:
            # Access the application's browser instance instead of creating a new one
            app = self.application()
            if not app:
                raise RuntimeError("Could not access Live application")
                
            # Check if browser is available
            if not hasattr(app, 'browser') or app.browser is None:
                raise RuntimeError("Browser is not available in the Live application")
            
            # Log available browser attributes to help diagnose issues
            browser_attrs = [attr for attr in dir(app.browser) if not attr.startswith('_')]
            self.log_message("Available browser attributes: {0}".format(browser_attrs))
            
            result = {
                "type": category_type,
                "categories": [],
                "available_categories": browser_attrs
            }
            
            # Helper function to process a browser item and its children
            def process_item(item, depth=0):
                if not item:
                    return None
                
                result = {
                    "name": item.name if hasattr(item, 'name') else "Unknown",
                    "is_folder": hasattr(item, 'children') and bool(item.children),
                    "is_device": hasattr(item, 'is_device') and item.is_device,
                    "is_loadable": hasattr(item, 'is_loadable') and item.is_loadable,
                    "uri": item.uri if hasattr(item, 'uri') else None,
                    "children": []
                }
                
                return result
            
            # Process based on category type and available attributes
            if (category_type == "all" or category_type == "instruments") and hasattr(app.browser, 'instruments'):
                try:
                    instruments = process_item(app.browser.instruments)
                    if instruments:
                        instruments["name"] = "Instruments"  # Ensure consistent naming
                        result["categories"].append(instruments)
                except Exception as e:
                    self.log_message("Error processing instruments: {0}".format(str(e)))
            
            if (category_type == "all" or category_type == "sounds") and hasattr(app.browser, 'sounds'):
                try:
                    sounds = process_item(app.browser.sounds)
                    if sounds:
                        sounds["name"] = "Sounds"  # Ensure consistent naming
                        result["categories"].append(sounds)
                except Exception as e:
                    self.log_message("Error processing sounds: {0}".format(str(e)))
            
            if (category_type == "all" or category_type == "drums") and hasattr(app.browser, 'drums'):
                try:
                    drums = process_item(app.browser.drums)
                    if drums:
                        drums["name"] = "Drums"  # Ensure consistent naming
                        result["categories"].append(drums)
                except Exception as e:
                    self.log_message("Error processing drums: {0}".format(str(e)))
            
            if (category_type == "all" or category_type == "audio_effects") and hasattr(app.browser, 'audio_effects'):
                try:
                    audio_effects = process_item(app.browser.audio_effects)
                    if audio_effects:
                        audio_effects["name"] = "Audio Effects"  # Ensure consistent naming
                        result["categories"].append(audio_effects)
                except Exception as e:
                    self.log_message("Error processing audio_effects: {0}".format(str(e)))
            
            if (category_type == "all" or category_type == "midi_effects") and hasattr(app.browser, 'midi_effects'):
                try:
                    midi_effects = process_item(app.browser.midi_effects)
                    if midi_effects:
                        midi_effects["name"] = "MIDI Effects"
                        result["categories"].append(midi_effects)
                except Exception as e:
                    self.log_message("Error processing midi_effects: {0}".format(str(e)))
            
            # Try to process other potentially available categories
            for attr in browser_attrs:
                if attr not in ['instruments', 'sounds', 'drums', 'audio_effects', 'midi_effects'] and \
                   (category_type == "all" or category_type == attr):
                    try:
                        item = getattr(app.browser, attr)
                        if hasattr(item, 'children') or hasattr(item, 'name'):
                            category = process_item(item)
                            if category:
                                category["name"] = attr.capitalize()
                                result["categories"].append(category)
                    except Exception as e:
                        self.log_message("Error processing {0}: {1}".format(attr, str(e)))
            
            self.log_message("Browser tree generated for {0} with {1} root categories".format(
                category_type, len(result['categories'])))
            return result
            
        except Exception as e:
            self.log_message("Error getting browser tree: {0}".format(str(e)))
            self.log_message(traceback.format_exc())
            raise
    
    def get_browser_items_at_path(self, path):
        """
        Get browser items at a specific path.
        
        Args:
            path: Path in the format "category/folder/subfolder"
                 where category is one of: instruments, sounds, drums, audio_effects, midi_effects
                 or any other available browser category
                 
        Returns:
            Dictionary with items at the specified path
        """
        try:
            # Access the application's browser instance instead of creating a new one
            app = self.application()
            if not app:
                raise RuntimeError("Could not access Live application")
                
            # Check if browser is available
            if not hasattr(app, 'browser') or app.browser is None:
                raise RuntimeError("Browser is not available in the Live application")
            
            # Log available browser attributes to help diagnose issues
            browser_attrs = [attr for attr in dir(app.browser) if not attr.startswith('_')]
            self.log_message("Available browser attributes: {0}".format(browser_attrs))
                
            # Parse the path
            path_parts = path.split("/")
            if not path_parts:
                raise ValueError("Invalid path")
            
            # Determine the root category
            root_category = path_parts[0].lower()
            current_item = None
            
            # Check standard categories first
            if root_category == "instruments" and hasattr(app.browser, 'instruments'):
                current_item = app.browser.instruments
            elif root_category == "sounds" and hasattr(app.browser, 'sounds'):
                current_item = app.browser.sounds
            elif root_category == "drums" and hasattr(app.browser, 'drums'):
                current_item = app.browser.drums
            elif root_category == "audio_effects" and hasattr(app.browser, 'audio_effects'):
                current_item = app.browser.audio_effects
            elif root_category == "midi_effects" and hasattr(app.browser, 'midi_effects'):
                current_item = app.browser.midi_effects
            else:
                # Try to find the category in other browser attributes
                for attr in browser_attrs:
                    if attr.lower() == root_category:
                        current_item = getattr(app.browser, attr)
                        break
                
                if current_item is None:
                    raise ValueError("Unknown or unavailable category: {0}. Available categories: {1}".format(
                        root_category, ", ".join(browser_attrs)))
            
            # Navigate through the path
            for i, part in enumerate(path_parts[1:], 1):
                if not hasattr(current_item, 'children') or not current_item.children:
                    raise ValueError("Path part '{0}' not found - no children at this level".format(part))
                
                # Find the matching child
                found = False
                for child in current_item.children:
                    if hasattr(child, 'name') and child.name.lower() == part.lower():
                        current_item = child
                        found = True
                        break
                
                if not found:
                    available_children = [child.name for child in current_item.children if hasattr(child, 'name')]
                    raise ValueError("Path part '{0}' not found. Available items: {1}".format(
                        part, ", ".join(available_children)))
            
            # Get items at the current path
            items = []
            if hasattr(current_item, 'children') and current_item.children:
                for child in current_item.children:
                    item_info = {
                        "name": child.name if hasattr(child, 'name') else "Unknown",
                        "is_folder": hasattr(child, 'children') and bool(child.children),
                        "is_device": hasattr(child, 'is_device') and child.is_device,
                        "is_loadable": hasattr(child, 'is_loadable') and child.is_loadable,
                        "uri": child.uri if hasattr(child, 'uri') else None
                    }
                    items.append(item_info)
            
            result = {
                "path": path,
                "name": current_item.name if hasattr(current_item, 'name') else "Unknown",
                "uri": current_item.uri if hasattr(current_item, 'uri') else None,
                "is_folder": hasattr(current_item, 'children') and bool(current_item.children),
                "is_device": hasattr(current_item, 'is_device') and current_item.is_device,
                "is_loadable": hasattr(current_item, 'is_loadable') and current_item.is_loadable,
                "items": items
            }
            
            self.log_message("Retrieved {0} items at path: {1}".format(len(items), path))
            return result
            
        except Exception as e:
            self.log_message("Error getting browser items at path: {0}".format(str(e)))
            self.log_message(traceback.format_exc())
            raise
    
    def _get_browser_item(self, uri, path):
        """Get a browser item by URI or path"""
        try:
            # If URI is provided, try to find by URI first
            if uri:
                try:
                    item = self._resolve_browser_item_by_uri(uri)
                    return {
                        "name": item.name if hasattr(item, 'name') else "Unknown",
                        "uri": item.uri if hasattr(item, 'uri') else None,
                        "is_loadable": hasattr(item, 'is_loadable') and item.is_loadable,
                        "is_device": hasattr(item, 'is_device') and item.is_device
                    }
                except ValueError:
                    if not path:
                        raise
            
            # If path is provided, navigate to the item
            if path:
                result = self.get_browser_items_at_path(path)
                return result
            
            raise ValueError("Either uri or path must be provided")
            
        except Exception as e:
            self.log_message("Error getting browser item: {0}".format(str(e)))
            self.log_message(traceback.format_exc())
            raise
    
    def _load_browser_item(self, track_index, item_uri):
        """Load a browser item onto a track by its URI"""
        try:
            self.log_message("DEBUG: Starting _load_browser_item with track_index={0}, item_uri={1}".format(track_index, item_uri))
            
            # Get the track
            from .utils import get_track_by_index
            track = get_track_by_index(self._song, track_index)
            self.log_message("DEBUG: Got track: {0}".format(track.name))
            
            browser = self._get_live_browser()
            
            self.log_message("DEBUG: Browser is available")
            
            # Find the browser item by URI
            self.log_message("DEBUG: Searching for browser item with URI: {0}".format(item_uri))
            item = self._resolve_browser_item_by_uri(item_uri, require_loadable=True)
            
            self.log_message("DEBUG: Found browser item: {0} (loadable: {1})".format(
                item.name if hasattr(item, 'name') else "Unknown",
                item.is_loadable if hasattr(item, 'is_loadable') else "Unknown"
            ))
            
            # Get device names before loading
            devices_before = [device.name for device in track.devices]
            self.log_message("DEBUG: Devices before loading: {0}".format(devices_before))
            
            # CRITICAL FIX: Select the target track before loading the device
            # This ensures the browser loads the device onto the correct track
            self.log_message("DEBUG: Selecting target track before loading...")
            self._song.view.selected_track = track
            self.log_message("DEBUG: Track selected: {0}".format(track.name))
            
            # Load the item onto the track
            self.log_message("DEBUG: Attempting to load item onto track...")
            browser.load_item(item)
            self.log_message("DEBUG: load_item() call completed")
            
            # Get device names after loading
            devices_after = [device.name for device in track.devices]
            self.log_message("DEBUG: Devices after loading: {0}".format(devices_after))
            
            # Determine what was loaded
            new_devices = [device for device in devices_after if device not in devices_before]
            self.log_message("DEBUG: New devices detected: {0}".format(new_devices))
            
            return {
                "loaded": True,
                "item_name": item.name if hasattr(item, 'name') else "Unknown",
                "item_uri": item_uri,
                "devices_before": devices_before,
                "devices_after": devices_after,
                "new_devices": new_devices
            }
            
        except Exception as e:
            self._evict_browser_uri_cache_entry(item_uri)
            self.log_message("Error loading browser item: {0}".format(str(e)))
            self.log_message(traceback.format_exc())
            raise

    def _get_live_browser(self):
        app = self.application()
        if not app:
            raise RuntimeError("Could not access Live application")
        if not hasattr(app, 'browser') or app.browser is None:
            raise RuntimeError("Browser is not available in the Live application")
        return app.browser

    def _get_browser_uri_cache(self):
        if not hasattr(self, "_browser_uri_cache") or self._browser_uri_cache is None:
            self._browser_uri_cache = {}
        return self._browser_uri_cache

    def _cached_browser_item_is_valid(self, item, uri, require_loadable=False):
        try:
            if not item or not hasattr(item, 'uri') or item.uri != uri:
                return False
            if require_loadable and hasattr(item, 'is_loadable') and not item.is_loadable:
                return False
            return True
        except Exception:
            return False

    def _resolve_browser_item_by_uri(self, uri, require_loadable=False, max_depth=10):
        if not uri:
            raise ValueError("browser URI is required")

        browser = self._get_live_browser()
        cache = self._get_browser_uri_cache()
        cached_item = cache.get(uri)
        if cached_item is not None:
            if self._cached_browser_item_is_valid(cached_item, uri, require_loadable):
                return cached_item
            self._evict_browser_uri_cache_entry(uri)

        item = self._find_browser_item_by_uri(browser, uri, max_depth=max_depth)
        if not item:
            raise ValueError("Browser item with URI '{0}' not found".format(uri))
        if require_loadable and hasattr(item, "is_loadable") and not item.is_loadable:
            raise ValueError("Browser item with URI '{0}' is not loadable".format(uri))

        cache[uri] = item
        return item

    def _evict_browser_uri_cache_entry(self, uri):
        if not uri:
            return
        cache = self._get_browser_uri_cache()
        cache.pop(uri, None)
    
    def _find_browser_item_by_uri(self, browser_or_item, uri, max_depth=10, current_depth=0):
        """Find a browser item by its URI"""
        try:
            if current_depth > max_depth:
                return None
            
            # Check if this item has the URI we're looking for
            if hasattr(browser_or_item, 'uri') and browser_or_item.uri == uri:
                return browser_or_item
            
            # If this item has children, search them recursively
            if hasattr(browser_or_item, 'children') and browser_or_item.children:
                for child in browser_or_item.children:
                    result = self._find_browser_item_by_uri(child, uri, max_depth, current_depth + 1)
                    if result:
                        return result
            
            # If this is the browser root, check the categories Live exposes.
            root_categories = [
                'instruments',
                'sounds',
                'drums',
                'audio_effects',
                'midi_effects',
                'plugins',
                'user_library',
                'user_folders',
                'packs',
                'max_for_live',
                'clips',
                'samples',
                'current_project',
            ]
            for category in root_categories:
                if hasattr(browser_or_item, category):
                    result = self._find_browser_item_by_uri(
                        getattr(browser_or_item, category),
                        uri,
                        max_depth,
                        current_depth + 1
                    )
                    if result:
                        return result
            
            return None
            
        except Exception as e:
            self.log_message("Error finding browser item by URI: {0}".format(str(e)))
            return None
