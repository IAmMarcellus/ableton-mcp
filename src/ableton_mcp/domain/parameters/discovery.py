"""Parameter grouping and matching, independent of Live and tool serialization."""

from collections.abc import Mapping, Sequence
from typing import TypeAlias

from ableton_mcp.domain.parameters.schemas import (
    DEVICE_SUGGESTIONS,
    DEVICE_TYPE_KEYWORDS,
    EFFECTS_KEYWORDS,
    ESSENTIAL_KEYWORDS,
    FILTER_KEYWORDS,
    MODULATION_KEYWORDS,
    PARAMETER_CATEGORIES,
    PARAMETER_SUGGESTIONS_STRUCTURE,
)

Parameter: TypeAlias = Mapping[str, object]
Suggestions: TypeAlias = dict[str, list[dict[str, object]]]

_CATEGORY_KEYWORDS = {
    "essential": ESSENTIAL_KEYWORDS,
    "modulation": MODULATION_KEYWORDS,
    "effects": EFFECTS_KEYWORDS,
    "filters": FILTER_KEYWORDS,
}
_GENERAL_TERMS = ("dry/wet", "mix", "amount", "level", "gain", "frequency", "volume", "rate")
_PURPOSES = {
    "dry/wet": "blend between original and processed signal",
    "mix": "blend between original and processed signal",
    "room size": "size of the reverb space",
    "decay time": "how long the reverb lasts",
    "time": "delay time or rate of modulation",
    "feedback": "amount of signal fed back into the delay",
    "frequency": "cutoff frequency of the filter",
    "resonance": "emphasis at the cutoff frequency",
    "ratio": "amount of compression applied",
    "threshold": "level where compression starts",
    "attack": "how quickly the effect responds",
    "release": "how quickly the effect stops",
    "gain": "boost or cut in volume/frequency",
    "amount": "intensity of the effect",
}


def matching(parameters: Sequence[Parameter], term: str) -> list[Parameter]:
    return [param for param in parameters if term.lower() in str(param["name"]).lower()]


def categorize(parameters: Sequence[Parameter]) -> dict[str, list[Parameter]]:
    # Build fresh lists on each call so no data is shared between sessions.
    categories: dict[str, list[Parameter]] = {name: [] for name in PARAMETER_CATEGORIES}
    for parameter in parameters:
        name = str(parameter["name"]).lower()
        for category, keywords in _CATEGORY_KEYWORDS.items():
            if any(word in name for word in keywords):
                categories[category].append(parameter)
                break
        else:
            categories["other"].append(parameter)
    return categories


def device_type(name: str, device_class: str) -> str:
    for kind, keywords in DEVICE_TYPE_KEYWORDS.items():
        if any(word in name.lower() or word in device_class.lower() for word in keywords):
            return kind
    return "unknown"


def suggestions(kind: str, parameters: Sequence[Parameter]) -> Suggestions:
    result: Suggestions = {key: [] for key in PARAMETER_SUGGESTIONS_STRUCTURE}
    for category, names in DEVICE_SUGGESTIONS.get(kind, {}).items():
        for term in names:
            candidates = matching(parameters, term)
            if candidates:
                purpose = _PURPOSES.get(term, "controls an aspect of the effect")
                result[category].append(
                    {"parameter": candidates[0], "purpose": f"Controls {term} - {purpose}"}
                )
    if not any(result.values()):
        for parameter in parameters:
            for term in _GENERAL_TERMS:
                if term in str(parameter["name"]).lower():
                    result.setdefault("essential", []).append(
                        {"parameter": parameter, "purpose": f"Controls {term}"}
                    )
                    break
    return result
