"""Host proxies are ephemeral. Only validated equality can reuse a retained ID."""

import gc
from types import SimpleNamespace
from weakref import ref

import pytest

from AbletonMCP_Remote_Script.production_core import EditError, Identities, guard, token


class Proxy:
    __module__ = "Live.Track"
    comparisons = 0

    def __init__(self, key):
        self.key = key

    def __hash__(self):
        return self.key

    def __eq__(self, other):
        Proxy.comparisons += 1
        return self.key == other.key


class Unhashable(Proxy):
    __module__ = "_Live.Clip"
    __hash__ = None


class Colliding(Proxy):
    __module__ = "Live.Track"

    def __hash__(self):
        return 42


def test_unhashable_live_pointer_is_a_hint_not_proof_of_identity():
    book = Identities("test", object())
    first, alias, reused = Unhashable(1), Unhashable(1), Unhashable(2)
    first._live_ptr = alias._live_ptr = reused._live_ptr = 123
    original = book.token(first)
    assert book.token(alias) == original
    assert book.token(reused) != original


def test_unique_proxies_do_not_scan_retained_objects():
    book = Identities("test", object())
    Proxy.comparisons = 0
    ids = [book.token(Proxy(i)) for i in range(500)]
    assert Proxy.comparisons == 0
    assert ids == [book.token(Proxy(i)) for i in range(500)]
    assert Proxy.comparisons == 500
    assert len(book.objects) == 500


@pytest.mark.parametrize("proxy", [Colliding, Unhashable])
def test_hash_collision_and_unhashable_proxy_still_require_equality(proxy):
    surface = SimpleNamespace(_song=object(), _production_instance="test")
    a, b = token(surface, proxy(1)), token(surface, proxy(2))
    assert a != b and token(surface, proxy(1)) == a
    guard(surface, proxy(1), {"target_id": a}, "target_id")
    with pytest.raises(EditError, match="stale"):
        guard(surface, proxy(2), {"target_id": a}, "target_id")
    surface._song = object()
    assert token(surface, proxy(1)) != a


def test_eviction_releases_proxy_and_index_without_reusing_stale_ids():
    book = Identities("test", object())
    retained, evicted = Proxy(0), Proxy(1)
    kept_id, old_id = book.token(retained), book.token(evicted)
    old_proxy = ref(evicted)
    del evicted
    for i in range(2, 4096):
        book.token(Proxy(i))
    assert book.token(Proxy(0)) == kept_id
    book.token(Proxy(4096))
    gc.collect()
    assert old_proxy() is None and old_id not in book.objects
    assert book.token(Proxy(1)) != old_id
    assert len(book.objects) == len(book.keys) == len(book.buckets) == 4096
