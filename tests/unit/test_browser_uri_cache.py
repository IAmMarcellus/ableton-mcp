from types import SimpleNamespace

import pytest

from AbletonMCP_Remote_Script import browser as browser_module
from AbletonMCP_Remote_Script.browser import BrowserMixin
from tests.helpers.live import complete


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

    assert (
        complete(harness._resolve_browser_item_by_uri("query:Drums#Kick", require_loadable=True))
        is item
    )
    first_lookup_calls = harness.find_calls

    assert (
        complete(harness._resolve_browser_item_by_uri("query:Drums#Kick", require_loadable=True))
        is item
    )
    assert harness.find_calls == first_lookup_calls


def test_resolve_browser_item_by_uri_evicts_stale_cached_item():
    stale_item = FakeBrowserItem("Old Kick", "query:Drums#OldKick")
    fresh_item = FakeBrowserItem("Kick", "query:Drums#Kick")
    browser = SimpleNamespace(children=[fresh_item])
    harness = BrowserHarness(browser)
    harness._browser_uri_cache["query:Drums#Kick"] = stale_item

    assert (
        complete(harness._resolve_browser_item_by_uri("query:Drums#Kick", require_loadable=True))
        is fresh_item
    )
    assert harness._browser_uri_cache["query:Drums#Kick"] is fresh_item


def test_resolve_browser_item_by_uri_rejects_non_loadable_items_when_required():
    item = FakeBrowserItem("Folder", "query:Drums#Folder", is_loadable=False)
    browser = SimpleNamespace(children=[item])
    harness = BrowserHarness(browser)

    with pytest.raises(ValueError, match="not loadable"):
        complete(harness._resolve_browser_item_by_uri("query:Drums#Folder", require_loadable=True))

    assert "query:Drums#Folder" not in harness._browser_uri_cache


def _deep_tree(depth, breadth, uri_prefix="query:Drums#Filler"):
    """A tree with no matching URI, so any search of it is exhaustive."""

    def build(level):
        if level == 0:
            return []
        return [
            FakeBrowserItem(
                f"{uri_prefix}-{level}-{index}",
                f"{uri_prefix}:{level}:{index}",
                children=build(level - 1),
            )
            for index in range(breadth)
        ]

    return SimpleNamespace(children=build(depth))


def test_a_search_that_matches_nothing_is_cut_off_rather_than_walking_forever(monkeypatch):
    """The 2026-08-29 freeze.

    `query:Audio Effects#Delay` is a search expression, not any item's `uri`, so the walk
    matched nothing and visited the whole tree -- on Live's main thread, which froze the UI
    for more than ten minutes. The client's socket timeout could not stop it: by then the
    work was inside Live. The search has to bound itself.

    The ceiling is patched down rather than the tree built up: the real 200k-node budget is
    sized for Live's actual browser, and a fixture big enough to exhaust it would cost more
    to build than the behaviour is worth proving.
    """
    monkeypatch.setattr(browser_module, "BROWSER_SEARCH_MAX_NODES", 40)
    harness = BrowserHarness(_deep_tree(depth=4, breadth=6))

    with pytest.raises(ValueError, match="was stopped after its budget"):
        complete(
            harness._resolve_browser_item_by_uri("query:Audio Effects#Delay", require_loadable=True)
        )


def test_the_wall_clock_stops_a_search_even_when_nodes_remain(monkeypatch):
    """Both halves of the budget matter.

    Node count is a proxy for cost and a bad one -- each visit crosses into Live, where a
    cold folder can cost orders of magnitude more than a warm one. The deadline is what
    actually bounds how long the UI is frozen.
    """
    monkeypatch.setattr(browser_module, "BROWSER_SEARCH_MAX_SECONDS", 0.0)
    harness = BrowserHarness(_deep_tree(depth=3, breadth=3))

    with pytest.raises(ValueError, match="was stopped after its budget"):
        complete(harness._resolve_browser_item_by_uri("query:Audio Effects#Delay"))


def test_the_node_budget_is_what_stops_it_and_it_stops_promptly():
    budget = browser_module._BrowserSearchBudget(max_nodes=25)
    harness = BrowserHarness(_deep_tree(depth=5, breadth=5))

    assert (
        complete(
            harness._find_browser_item_by_uri(
                harness.browser, "query:Nothing#Matches", budget=budget
            )
        )
        is None
    )
    assert budget.exhausted
    # Bounded by the budget, not merely by the tree running out: a 5x5 tree holds far more
    # nodes than 25, so an unbounded walk would have visited all of them.
    assert harness.find_calls <= 30


def test_an_ordinary_miss_still_reports_not_found_not_a_budget_stop():
    """The two must stay distinguishable.

    "Not found" tells the caller to try a different URI; "stopped after its budget" tells it
    the search itself was cut off. Collapsing them is what makes a caller re-send the same
    request and queue a second freeze behind the first.
    """
    harness = BrowserHarness(
        SimpleNamespace(children=[FakeBrowserItem("Kick", "query:Drums#Kick")])
    )

    with pytest.raises(ValueError, match="not found"):
        complete(harness._resolve_browser_item_by_uri("query:Drums#Missing"))


def test_the_named_category_is_searched_before_the_others():
    """`audio_effects` is fourth in the declared order.

    Without the hint an audio-effect lookup walks `instruments`, `sounds` and `drums` in
    full first -- three unrelated trees, paid for on Live's main thread, before the search
    reaches the one the URI actually names.
    """
    assert (
        browser_module._ordered_root_categories("query:Audio%20Effects#Delay")[0] == "audio_effects"
    )
    assert browser_module._ordered_root_categories("query:Sounds#Bass:FileId_1")[0] == "sounds"
    # Every root still gets searched, just in a better order.
    assert sorted(browser_module._ordered_root_categories("query:Audio Effects#Delay")) == sorted(
        browser_module._BROWSER_ROOT_CATEGORIES
    )
    # A URI naming nothing recognisable, and a non-query URI, both keep the plain order --
    # so no existing lookup changes behaviour.
    assert (
        browser_module._ordered_root_categories("query:Nonsense#X")
        == browser_module._BROWSER_ROOT_CATEGORIES
    )
    assert (
        browser_module._ordered_root_categories("userfolder:Foo")
        == browser_module._BROWSER_ROOT_CATEGORIES
    )


def test_a_hit_short_circuits_and_leaves_the_budget_unspent():
    """The bound must not cost anything on the path that already worked."""
    item = FakeBrowserItem("Kick", "query:Drums#Kick")
    harness = BrowserHarness(SimpleNamespace(children=[item]))
    budget = browser_module._BrowserSearchBudget()

    assert (
        complete(
            harness._find_browser_item_by_uri(harness.browser, "query:Drums#Kick", budget=budget)
        )
        is item
    )
    assert not budget.exhausted
