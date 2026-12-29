"""The Live API boundary used by command mixins.

Live provides dynamic extension objects for songs, tracks, clips, and devices.
Their attributes vary by Live version and device kind. Keep that dynamism here,
and give command arguments and serialized results ordinary Python types.
"""

from typing import TYPE_CHECKING, Any, Callable, Dict

LiveObject = Any
Payload = Dict[str, Any]

# Optional features can be absent, reject a particular argument or refer to
# Live objects invalidated by another edit. Do not hide unrelated coding errors
# when falling back to another version of an API.
LIVE_API_ERRORS = (AttributeError, ReferenceError, RuntimeError, TypeError, ValueError, IndexError)


class LiveHost:
    """State and cross-mixin methods supplied by the assembled control surface."""

    _song: LiveObject

    if TYPE_CHECKING:

        def log_message(self, message: str) -> None: ...
        def application(self) -> LiveObject: ...


class BrowserClient(LiveHost):
    """Commands that use the browser mixin at runtime."""

    if TYPE_CHECKING:

        def _load_browser_item(self, track_index: int, item_uri: str) -> Payload: ...
        def _resolve_browser_item_by_uri(
            self, uri: str, require_loadable: bool = False, max_depth: int = 10
        ) -> LiveObject: ...
        def _evict_browser_uri_cache_entry(self, uri: str) -> None: ...


class DeviceClient(LiveHost):
    """Commands that inspect devices through the device mixin."""

    if TYPE_CHECKING:

        def _get_device_type(self, device: LiveObject) -> str: ...


if TYPE_CHECKING:

    class ControlSurface:
        """Only the portions of _Framework.ControlSurface used by our adapter."""

        def __init__(self, c_instance: object) -> None: ...
        def song(self) -> LiveObject: ...
        def application(self) -> LiveObject: ...
        def disconnect(self) -> None: ...
        def show_message(self, message: str) -> None: ...
        def log_message(self, message: str) -> None: ...
        def schedule_message(self, delay: int, callback: Callable[[], None]) -> None: ...
