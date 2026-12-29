"""Live object lookup never uses Python's negative indexing convention."""

from typing import NewType

ObjectIndex = NewType("ObjectIndex", int)


def lookup_index(value: object, field: str) -> ObjectIndex:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return ObjectIndex(value)
