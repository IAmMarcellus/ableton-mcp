# Browser-related functionality for AbletonMCP Remote Script
import time
import traceback
from typing import Callable, Dict, Generator, Iterator, List, Optional, Sequence
from urllib.parse import unquote

from .host import LIVE_API_ERRORS, LiveHost, LiveObject, Payload
from .production_core import Steps, same

# The roots Live exposes on `Application.browser`, in the order an exhaustive walk visits them.
_BROWSER_ROOT_CATEGORIES = [
    "instruments",
    "sounds",
    "drums",
    "audio_effects",
    "midi_effects",
    "plugins",
    "user_library",
    "user_folders",
    "packs",
    "max_for_live",
    "clips",
    "samples",
    "current_project",
]

# The category segment of a `query:` URI, mapped onto the browser attribute holding it.
_URI_CATEGORY_HINTS = {
    "instruments": "instruments",
    "sounds": "sounds",
    "drums": "drums",
    "audio effects": "audio_effects",
    "midi effects": "midi_effects",
    "plugins": "plugins",
    "user library": "user_library",
    "user folders": "user_folders",
    "packs": "packs",
    "max for live": "max_for_live",
    "clips": "clips",
    "samples": "samples",
    "current project": "current_project",
}

# Ceilings for one URI lookup. Sized against measured behaviour: a legitimate deep hit
# (`query:Plugins#VST:Local:Serum`) took 6.6s, so 15s leaves headroom, and both sit far
# enough inside the MCP socket budget (60s) that an exhausted search returns a real error
# instead of surfacing as a timeout the caller cannot interpret.
BROWSER_SEARCH_MAX_SECONDS = 15.0
BROWSER_SEARCH_MAX_NODES = 200000
# Helper preparation has a 10-second scheduling deadline. Leave time for
# loading, track selection and the response, including any MIDI URI fallback.
HELPER_SEARCH_MAX_SECONDS = 7.0


class BrowserSearchExhausted(ValueError):
    """A bounded walk stopped before the requested item could be ruled out."""


class _BrowserSearchBudget(object):
    """Wall clock and node ceiling for one browser URI lookup.

    Live runs Remote Script code on its **main thread**, so an unbounded tree walk does not
    merely take a long time -- it freezes the entire Live UI for as long as it runs, and the
    client's own socket timeout cannot stop it, because by then the work is inside Live and
    nothing can cancel it.

    Observed 2026-08-29: `query:Audio Effects#Delay` is a search expression, not any item's
    `uri`, so `_find_browser_item_by_uri` matched nothing and visited the whole tree to
    `max_depth`. Live sat at ~180% CPU with its main thread parked inside a timer callback,
    unusable for more than ten minutes across two attempts, long after the caller had given
    up at 30s and re-sent the same request.
    """

    def __init__(
        self, max_seconds: Optional[float] = None, max_nodes: Optional[int] = None
    ) -> None:
        if max_seconds is None:
            max_seconds = BROWSER_SEARCH_MAX_SECONDS
        if max_nodes is None:
            max_nodes = BROWSER_SEARCH_MAX_NODES
        self.max_seconds = max_seconds
        self.max_nodes = max_nodes
        self.tick = time.monotonic()
        self.deadline = self.tick + max_seconds
        self.slice_nodes = 0
        self.nodes_remaining = max_nodes
        self.exhausted = False

    def expired(self) -> bool:
        if not self.exhausted and time.monotonic() >= self.deadline:
            self.exhausted = True
        return self.exhausted

    def spend(self) -> bool:
        """Charge one visited node. Returns False once the budget is gone."""
        if self.nodes_remaining <= 0 or self.expired():
            self.exhausted = True
            return False
        self.nodes_remaining -= 1
        return True

    def checkpoint(self) -> Generator[None, None, bool]:
        if self.slice_nodes >= 512 or time.monotonic() - self.tick >= 0.008:
            yield None
            self.tick = time.monotonic()
            self.slice_nodes = 0
        self.slice_nodes += 1
        return self.spend()


def _uri_category_hint(uri: str) -> Optional[str]:
    """The browser root a `query:Category#...` URI names, or None if it names nothing known.

    Pure string work -- no Live API call -- so a miss costs nothing.
    """
    if not uri:
        return None
    prefix = "query:"
    if not uri.startswith(prefix):
        return None
    category = uri[len(prefix) :].split("#", 1)[0]
    category = unquote(category)
    return _URI_CATEGORY_HINTS.get(category.strip().lower())


def _ordered_root_categories(uri: str) -> List[str]:
    """Root categories to search, the one the URI names first.

    `audio_effects` is fourth in the declared order, so looking one up used to walk
    `instruments`, `sounds` and `drums` in full first -- three unrelated trees, paid for on
    Live's main thread, before the search reached the right one. Falls back to the plain
    order whenever the URI names nothing recognisable, which leaves every non-`query:` URI
    behaving exactly as it did.
    """
    hinted = _uri_category_hint(uri)
    if hinted is None:
        return _BROWSER_ROOT_CATEGORIES
    return [hinted] + [name for name in _BROWSER_ROOT_CATEGORIES if name != hinted]


_ROOT_NAMES = {
    "instruments": "Instruments",
    "sounds": "Sounds",
    "drums": "Drums",
    "audio_effects": "Audio Effects",
    "midi_effects": "MIDI Effects",
}


def _describe_item(item: LiveObject) -> Payload:
    return {
        "name": getattr(item, "name", "Unknown"),
        "is_folder": bool(getattr(item, "children", None)),
        "is_device": getattr(item, "is_device", False),
        "is_loadable": getattr(item, "is_loadable", False),
        "uri": getattr(item, "uri", None),
    }


def _path_child(
    item: LiveObject, part: str, budget: _BrowserSearchBudget
) -> Generator[None, None, LiveObject]:
    available: list[str] = []
    for child in getattr(item, "children", None) or ():
        if not (yield from budget.checkpoint()):
            raise BrowserSearchExhausted("Browser path exceeded its search budget")
        name = str(getattr(child, "name", ""))
        if name.lower() == part.lower():
            return child
        if len(available) < 8:
            available.append(name[:128])
    raise ValueError(f"Path part '{part}' not found. Available items: {', '.join(available)}")


def _search_children(item: LiveObject, categories: Sequence[str]) -> Iterator[LiveObject]:
    for child in getattr(item, "children", None) or ():
        yield child
    # Try the category the URI names first. Avoid materializing these expensive
    # Live collections until the previous candidate has been checked.
    for category in categories:
        if hasattr(item, category):
            yield getattr(item, category)


def _search_browser(
    root: LiveObject,
    matches: Callable[[LiveObject], bool],
    *,
    categories: Sequence[str],
    budget: _BrowserSearchBudget,
    max_depth: int,
    log: Callable[[str], None],
) -> Generator[None, None, LiveObject]:
    """Walk lazily, charging each Live proxy before accessing its properties."""

    def visit(item: LiveObject, remaining: int) -> Generator[None, None, LiveObject]:
        if remaining < 0 or not (yield from budget.checkpoint()):
            return None
        try:
            if matches(item):
                return item
            if not remaining:
                return None
            for child in _search_children(item, categories):
                result = yield from visit(child, remaining - 1)
                if result is not None or budget.exhausted:
                    return result
        except LIVE_API_ERRORS as exc:
            log("Error searching browser item: " + str(exc))
        return None

    result = yield from visit(root, max_depth)
    # A single blocking Live property read can outlast the deadline.
    return None if budget.expired() else result


def helper_search_budget() -> _BrowserSearchBudget:
    return _BrowserSearchBudget(max_seconds=HELPER_SEARCH_MAX_SECONDS)


def find_helper_item(
    root: LiveObject,
    matches_name: Callable[[str], bool],
    *,
    category: str,
    budget: _BrowserSearchBudget,
    log: Callable[[str], None],
) -> Generator[None, None, LiveObject]:
    def matches(item: LiveObject) -> bool:
        return matches_name(getattr(item, "name", "")) and bool(getattr(item, "is_loadable", False))

    result = yield from _search_browser(
        root,
        matches,
        categories=(category, "places", "user_library", "packs"),
        budget=budget,
        max_depth=12,
        log=log,
    )
    if budget.exhausted:
        raise BrowserSearchExhausted("Max helper browser search exceeded its time or node budget")
    return result


class BrowserMixin(LiveHost):
    """Browse and load devices using Live's application browser."""

    def get_browser_tree(self, category_type: str = "all") -> Steps:
        """List standard categories first, then optional roots exposed by Live."""
        browser = self._get_live_browser()
        attrs = [name for name in dir(browser) if not name.startswith("_")]
        budget = helper_search_budget()
        truncated = len(attrs) > 128
        attrs = attrs[:128]
        roots = list(_ROOT_NAMES) + [name for name in attrs if name not in _ROOT_NAMES]
        categories = []
        for name in roots:
            if not (yield from budget.checkpoint()):
                truncated = True
                break
            if category_type not in ("all", name):
                continue
            try:
                item = getattr(browser, name, None)
                if not item:
                    continue
                if (
                    name not in _ROOT_NAMES
                    and not hasattr(item, "children")
                    and not hasattr(item, "name")
                ):
                    continue
                category = _describe_item(item)
                category["name"] = _ROOT_NAMES.get(name, name.capitalize())
                children: List[Payload] = []
                category["children"] = children
                categories.append(category)
            except LIVE_API_ERRORS as error:
                self.log_message("Error processing {0}: {1}".format(name, error))
        return {
            "type": category_type,
            "categories": categories,
            "available_categories": attrs,
            "truncated": truncated or budget.expired(),
        }

    def get_browser_items_at_path(
        self, path: str, *, budget: Optional[_BrowserSearchBudget] = None
    ) -> Steps:
        """Resolve category/folder components case-insensitively."""
        browser = self._get_live_browser()
        attrs = [name for name in dir(browser) if not name.startswith("_")]
        attrs = attrs[:128]
        if not isinstance(path, str) or len(path) > 4096 or path.count("/") > 12:
            raise ValueError("Browser path exceeds the supported length or depth")
        budget = budget or helper_search_budget()
        root, *parts = path.split("/")
        # Preserve direct lookup of standard roots even when dir() omits them.
        names = {name: name for name in _ROOT_NAMES}
        names.update({name.lower(): name for name in attrs})
        item = getattr(browser, names.get(root.lower(), ""), None)
        if item is None:
            raise ValueError(
                "Unknown or unavailable category: {0}. Available categories: {1}".format(
                    root.lower(), ", ".join(attrs)
                )
            )
        for part in parts:
            item = yield from _path_child(item, part, budget)
        result = _describe_item(item)
        result["path"] = path
        children: list[Payload] = []
        result.update(items=children, truncated=False)
        for child in getattr(item, "children", None) or ():
            if len(children) >= 512 or not (yield from budget.checkpoint()):
                result["truncated"] = True
                break
            children.append(_describe_item(child))
        result["truncated"] |= budget.expired()
        return result

    def _get_browser_item(self, uri: Optional[str], path: Optional[str]) -> Steps:
        """Get a browser item by URI or path"""
        try:
            budget = helper_search_budget()
            # If URI is provided, try to find by URI first
            if uri:
                try:
                    item = yield from self._resolve_browser_item_by_uri(uri, budget=budget)
                    return {
                        "name": item.name if hasattr(item, "name") else "Unknown",
                        "uri": item.uri if hasattr(item, "uri") else None,
                        "is_loadable": hasattr(item, "is_loadable") and item.is_loadable,
                        "is_device": hasattr(item, "is_device") and item.is_device,
                    }
                except BrowserSearchExhausted:
                    raise
                except ValueError:
                    if not path:
                        raise

            # If path is provided, navigate to the item
            if path:
                result = yield from self.get_browser_items_at_path(path, budget=budget)
                return result

            raise ValueError("Either uri or path must be provided")

        except Exception as e:
            self.log_message("Error getting browser item: {0}".format(str(e)))
            self.log_message(traceback.format_exc())
            raise

    def _load_browser_item(
        self, track_index: int, item_uri: str, *, budget: Optional[_BrowserSearchBudget] = None
    ) -> Steps:
        """Load a browser item onto a track by its URI"""
        try:
            self.log_message(
                "DEBUG: Starting _load_browser_item with track_index={0}, item_uri={1}".format(
                    track_index, item_uri
                )
            )

            # Get the track
            from .utils import get_track_by_index

            track = get_track_by_index(self._song, track_index)
            self.log_message("DEBUG: Got track: {0}".format(track.name))

            browser = self._get_live_browser()

            self.log_message("DEBUG: Browser is available")

            # Find the browser item by URI
            self.log_message("DEBUG: Searching for browser item with URI: {0}".format(item_uri))
            item = yield from self._resolve_browser_item_by_uri(
                item_uri, require_loadable=True, budget=budget
            )
            if not same(track, get_track_by_index(self._song, track_index)):
                raise ValueError("Target moved during browser lookup")

            self.log_message(
                "DEBUG: Found browser item: {0} (loadable: {1})".format(
                    item.name if hasattr(item, "name") else "Unknown",
                    item.is_loadable if hasattr(item, "is_loadable") else "Unknown",
                )
            )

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
                "item_name": item.name if hasattr(item, "name") else "Unknown",
                "item_uri": item_uri,
                "devices_before": devices_before,
                "devices_after": devices_after,
                "new_devices": new_devices,
            }

        except Exception as e:
            self._evict_browser_uri_cache_entry(item_uri)
            self.log_message("Error loading browser item: {0}".format(str(e)))
            self.log_message(traceback.format_exc())
            raise

    def _get_live_browser(self) -> LiveObject:
        app = self.application()
        if not app:
            raise RuntimeError("Could not access Live application")
        if not hasattr(app, "browser") or app.browser is None:
            raise RuntimeError("Browser is not available in the Live application")
        return app.browser

    def _get_browser_uri_cache(self) -> Dict[str, LiveObject]:
        if not hasattr(self, "_browser_uri_cache") or self._browser_uri_cache is None:
            self._browser_uri_cache = {}
        return self._browser_uri_cache

    def _cached_browser_item_is_valid(
        self, item: LiveObject, uri: str, require_loadable: bool = False
    ) -> bool:
        try:
            if not item or not hasattr(item, "uri") or item.uri != uri:
                return False
            if require_loadable and hasattr(item, "is_loadable") and not item.is_loadable:
                return False
            return True
        except LIVE_API_ERRORS:
            return False

    def _resolve_browser_item_by_uri(
        self,
        uri: str,
        require_loadable: bool = False,
        max_depth: int = 10,
        *,
        budget: Optional[_BrowserSearchBudget] = None,
    ) -> Generator[None, None, LiveObject]:
        if not uri:
            raise ValueError("browser URI is required")

        browser = self._get_live_browser()
        cache = self._get_browser_uri_cache()
        cached_item = cache.get(uri)
        if cached_item is not None:
            if self._cached_browser_item_is_valid(cached_item, uri, require_loadable):
                if budget is not None and budget.expired():
                    raise BrowserSearchExhausted("Browser search exceeded its time budget")
                return cached_item
            self._evict_browser_uri_cache_entry(uri)

        if budget is None:
            budget = _BrowserSearchBudget()
        item = yield from self._find_browser_item_by_uri(
            browser, uri, max_depth=max_depth, budget=budget
        )
        if not item:
            if budget.exhausted:
                # Distinguished from a plain miss on purpose. "Not found" invites the caller
                # to try a different URI; this one has to say the search itself was cut off,
                # or the caller re-sends the same request and queues a second freeze behind
                # the first -- exactly what happened on 2026-08-29.
                raise BrowserSearchExhausted(
                    "Browser search for URI '{0}' was stopped after its budget "
                    "({1:.0f}s / {2} items) without finding a match. Live runs this search on "
                    "its main thread, so it is cut off rather than left to freeze the UI. This "
                    "usually means the URI is a search expression rather than a real item URI: "
                    "use browser_navigation get_items_at_path to locate the item, then load the "
                    "exact uri that listing reports.".format(
                        uri, budget.max_seconds, budget.max_nodes
                    )
                )
            raise ValueError("Browser item with URI '{0}' not found".format(uri))
        if require_loadable and hasattr(item, "is_loadable") and not item.is_loadable:
            raise ValueError("Browser item with URI '{0}' is not loadable".format(uri))

        if len(cache) >= 1024:
            cache.pop(next(iter(cache)))
        cache[uri] = item
        return item

    def _evict_browser_uri_cache_entry(self, uri: str) -> None:
        if not uri:
            return
        cache = self._get_browser_uri_cache()
        cache.pop(uri, None)

    def _find_browser_item_by_uri(
        self,
        browser_or_item: LiveObject,
        uri: str,
        max_depth: int = 10,
        current_depth: int = 0,
        budget: Optional[_BrowserSearchBudget] = None,
    ) -> Generator[None, None, LiveObject]:
        """Find a browser item by its URI.

        Depth-first. A hit returns immediately; a miss visits every node within `max_depth`,
        which is the case `budget` exists to bound -- see `_BrowserSearchBudget`. Callers that
        need to tell "no such item" apart from "search cut short" pass their own budget and
        read `budget.exhausted` afterwards.
        """
        return _search_browser(
            browser_or_item,
            lambda item: getattr(item, "uri", None) == uri,
            categories=_ordered_root_categories(uri),
            budget=budget or _BrowserSearchBudget(),
            max_depth=max_depth - current_depth,
            log=self.log_message,
        )
