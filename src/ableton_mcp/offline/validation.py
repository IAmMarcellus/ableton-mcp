"""Shared validation at the JSON boundary of the disconnected tools."""

from typing import Any

Params = dict[str, Any]


def number(value: object, name: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not low <= value <= high:
        raise ValueError(f"{name} must be a finite number in [{low}, {high}]")
    return float(value)


def integer(value: object, name: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{name} must be an integer in [{low}, {high}]")
    return value


def text(value: object, name: str, limit: int = 1024) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{name} must be a nonempty string of at most {limit} characters")
    return value


def fields(value: object, name: str, allowed: str = "") -> Params:
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be an object")
    if allowed and value.keys() - set(allowed.split()):
        raise ValueError(f"Unknown field in {name}. Supported fields: {allowed}")
    return value
