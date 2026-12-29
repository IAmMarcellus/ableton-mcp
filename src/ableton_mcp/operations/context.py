"""The only part of a connection an operation can use."""

from collections.abc import Callable
from typing import Any, Protocol, TypeAlias

from ableton_mcp.domain.musical_time import beats_per_bar

Arguments: TypeAlias = dict[str, Any]


class CommandClient(Protocol):
    def send_command(
        self,
        command_type: str,
        params: dict[str, Any] | None = None,
        max_total_seconds: float = 30.0,
    ) -> dict[str, Any]: ...


Operation: TypeAlias = Callable[[CommandClient, Arguments], str]


def session_meter(ableton: CommandClient) -> float:
    return beats_per_bar(ableton.send_command("get_session_info", {}))
