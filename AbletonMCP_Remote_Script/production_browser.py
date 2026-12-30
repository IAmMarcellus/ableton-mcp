"""Cooperative, budgeted browser name search, folder inspection and kit loading."""

import time
from typing import Any, Generator

from .browser import _BROWSER_ROOT_CATEGORIES, _BrowserSearchBudget
from .host import LIVE_API_ERRORS, Payload
from .production_core import EditError, Steps, bounded, index, label, optional, same, track_at


class SearchLimit(ValueError):
    """Traversal stopped before a complete answer was available."""


class Walk:
    def __init__(self, s: Any, p: Payload) -> None:
        self.browser = s.application().browser
        self.nodes = index(p.get("max_nodes", 1500), "max_nodes", 1501)
        self.depth = index(p.get("max_depth", 12), "max_depth", 13)
        self.limit = index(p.get("max_results", 20), "max_results", 101)
        if not self.nodes or not self.limit:
            raise ValueError("max_nodes and max_results must be positive")
        self.deadline = time.monotonic() + bounded(p.get("max_ms", 2500), "max_ms", 10, 5000) / 1000
        self.visited = 0
        self.tick = time.monotonic()
        self.reason: str | None = None
        self.unavailable: list[str] = []

    def touch(self) -> Generator[None, None, None]:
        if self.visited >= self.nodes:
            raise SearchLimit("node_limit")
        if self.visited and (self.visited % 32 == 0 or time.monotonic() - self.tick >= 0.005):
            yield None
            self.tick = time.monotonic()
        if time.monotonic() >= self.deadline:
            raise SearchLimit("time_limit")
        self.visited += 1

    def root(self, category: str) -> Any:
        if category not in _BROWSER_ROOT_CATEGORIES:
            raise ValueError("Unknown browser category")
        item = optional(self.browser, category)
        if item is None:
            self.unavailable.append(category)
        return item

    def resolve(self, path: str) -> Generator[None, None, Any]:
        parts = path.strip("/").split("/")
        if len(parts) > 13 or not all(parts):
            raise ValueError("Invalid browser path")
        item = self.root(parts[0].lower())
        if item is None:
            raise ValueError("Unavailable browser category")
        for part in parts[1:]:
            for child in optional(item, "children", ()) or ():
                yield from self.touch()
                if str(optional(child, "name", "")).casefold() == part.casefold():
                    item = child
                    break
            else:
                raise ValueError("Browser folder not found")
        return item

    def summary(self) -> Payload:
        return {
            "visited": self.visited,
            "reason": self.reason,
            "truncated": self.reason is not None,
            "unavailable_categories": self.unavailable,
        }

    def walk(
        self, item: Any, path: str, depth: int, *, query: str, output: list[Payload]
    ) -> Generator[None, None, None]:
        yield from self.touch()
        name = str(optional(item, "name", path.rsplit("/", 1)[-1]))[:256]
        children = optional(item, "children", ()) or ()
        current: Payload = {
            "name": name,
            "path": path,
            "uri": optional(item, "uri"),
            "is_loadable": bool(optional(item, "is_loadable", False)),
        }
        if query:
            if query in name.casefold():
                output.append(current)
                if len(output) >= self.limit:
                    raise SearchLimit("result_limit")
        elif children or not depth or optional(item, "is_folder", False):
            current["children"] = list[Payload]()
            output.append(current)
            output = current["children"]
        if depth >= self.depth:
            if children:
                self.reason = "depth_limit"
            return
        for child in children:
            child_path = path + "/" + str(optional(child, "name", ""))[:256]
            yield from self.walk(child, child_path, depth + 1, query=query, output=output)


def _browse(s: Any, p: Payload, query: str) -> Steps:
    walk = Walk(s, p)
    out: list[Payload] = []
    path = p.get("path")
    try:
        if path:
            item = yield from walk.resolve(label(path, "path"))
            yield from walk.walk(item, path, 0, query=query, output=out)
        else:
            roots = [p["category"]] if "category" in p else _BROWSER_ROOT_CATEGORIES
            for root in roots:
                item = walk.root(root)
                if item is not None:
                    yield from walk.walk(item, root, 0, query=query, output=out)
    except SearchLimit as exc:
        walk.reason = str(exc)
    return {**walk.summary(), ("results" if query else "folders"): out}


def search_browser(s: Any, p: Payload) -> Steps:
    q = label(p.get("query"), "query").strip().casefold()
    if not q:
        raise ValueError("Provide a nonempty query")
    return _browse(s, p, q)


def get_browser_folders(s: Any, p: Payload) -> Steps:
    return _browse(s, p, "")


def _first_kit(s: Any, path: str) -> Generator[None, None, Any]:
    walk = Walk(s, {})
    item = yield from walk.resolve(path)
    for child in optional(item, "children", ()) or ():
        yield from walk.touch()
        if optional(child, "is_loadable", False) and optional(child, "uri"):
            return child
    raise ValueError("No loadable kit at this path")


def load_drum_kit(s: Any, p: Payload) -> Steps:
    track, kind, i = track_at(s, p)
    if kind != "track" or not track.has_midi_input:
        raise ValueError("Select a regular MIDI track")
    rack = p.get("rack_uri")
    if not isinstance(rack, str) or not rack:
        raise ValueError("Provide a concrete rack_uri")
    kit = yield from _first_kit(s, label(p.get("kit_path"), "kit_path"))
    if not same(s._song.tracks[i], track):
        raise EditError("stale_target", "Target changed during kit lookup")
    uri = str(kit.uri)
    budget = _BrowserSearchBudget()
    rack_result = yield from s._load_browser_item(i, rack, budget=budget)
    if not rack_result.get("loaded"):
        raise ValueError("Rack failed to load")
    yield None
    try:
        if not same(s._song.tracks[i], track):
            raise ValueError("Target track moved")
        s._get_browser_uri_cache()[uri] = kit
        result = yield from s._load_browser_item(i, uri, budget=budget)
        if not result.get("loaded"):
            raise ValueError("Kit load failed")
    except LIVE_API_ERRORS as exc:
        s._evict_browser_uri_cache_entry(uri)
        raise EditError(
            "kit_load_failed", "Rack loaded but kit failed", rollback_complete=False
        ) from exc
    return {
        "track_index": i,
        "rack_uri": rack,
        "kit_uri": uri,
        "kit_name": str(kit.name),
        "loaded": True,
    }
