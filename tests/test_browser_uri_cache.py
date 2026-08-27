import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[1]
BROWSER_PATH = ROOT / "AbletonMCP_Remote_Script" / "browser.py"


spec = importlib.util.spec_from_file_location("remote_script_browser", BROWSER_PATH)
browser_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(browser_module)
BrowserMixin = browser_module.BrowserMixin


class FakeBrowserItem:
    def __init__(self, name, uri=None, is_loadable=True, children=None):
        self.name = name
        self.uri = uri
        self.is_loadable = is_loadable
        self.children = children or []


class BrowserHarness(BrowserMixin):
    def __init__(self, browser):
        self.browser = browser
        self.find_calls = 0
        self.messages = []
        self._browser_uri_cache = {}

    def application(self):
        return SimpleNamespace(browser=self.browser)

    def log_message(self, message):
        self.messages.append(message)

    def _find_browser_item_by_uri(self, *args, **kwargs):
        self.find_calls += 1
        return super()._find_browser_item_by_uri(*args, **kwargs)


def test_resolve_browser_item_by_uri_reuses_cached_item():
    item = FakeBrowserItem("Kick", "query:Drums#Kick")
    browser = SimpleNamespace(children=[item])
    harness = BrowserHarness(browser)

    assert harness._resolve_browser_item_by_uri("query:Drums#Kick", require_loadable=True) is item
    first_lookup_calls = harness.find_calls

    assert harness._resolve_browser_item_by_uri("query:Drums#Kick", require_loadable=True) is item
    assert harness.find_calls == first_lookup_calls


def test_resolve_browser_item_by_uri_evicts_stale_cached_item():
    stale_item = FakeBrowserItem("Old Kick", "query:Drums#OldKick")
    fresh_item = FakeBrowserItem("Kick", "query:Drums#Kick")
    browser = SimpleNamespace(children=[fresh_item])
    harness = BrowserHarness(browser)
    harness._browser_uri_cache["query:Drums#Kick"] = stale_item

    assert harness._resolve_browser_item_by_uri("query:Drums#Kick", require_loadable=True) is fresh_item
    assert harness._browser_uri_cache["query:Drums#Kick"] is fresh_item


def test_resolve_browser_item_by_uri_rejects_non_loadable_items_when_required():
    item = FakeBrowserItem("Folder", "query:Drums#Folder", is_loadable=False)
    browser = SimpleNamespace(children=[item])
    harness = BrowserHarness(browser)

    with pytest.raises(ValueError, match="not loadable"):
        harness._resolve_browser_item_by_uri("query:Drums#Folder", require_loadable=True)

    assert "query:Drums#Folder" not in harness._browser_uri_cache
