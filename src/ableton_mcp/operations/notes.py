"""Share note operations while preserving Session and Arrangement wire names."""

import json
from dataclasses import dataclass

from ableton_mcp.domain.indices import ObjectIndex, lookup_index
from ableton_mcp.domain.musical_time import bars_to_beats
from ableton_mcp.domain.notes import Note, from_wire, pitch_range
from ableton_mcp.operations.context import Arguments, CommandClient, Operation, session_meter
from ableton_mcp.transport.protocol import encode_command


@dataclass(frozen=True, slots=True)
class Clip:
    track: ObjectIndex
    index: ObjectIndex
    arrangement: bool

    @classmethod
    def resolve(cls, arguments: Arguments) -> "Clip":
        arrangement = "clip_index" not in arguments
        source = arguments["params"] if arrangement else arguments
        index = source.get("clip_index")
        if index is None:
            raise ValueError("clip_index parameter is required")
        return cls(
            lookup_index(arguments["track_index"], "track_index"),
            lookup_index(index, "clip_index"),
            arrangement,
        )

    def address(self) -> dict[str, int]:
        return {"track_index": self.track, "clip_index": self.index}

    def __str__(self) -> str:
        if self.arrangement:
            return f"arrangement clip {self.index} on track {self.track}"
        return f"clip at track {self.track}, slot {self.index}"

    @property
    def remove_command(self) -> str:
        return "remove_arrangement_clip_notes" if self.arrangement else "remove_notes_extended"

    def clear(self, client: CommandClient) -> None:
        client.send_command(
            self.remove_command,
            {
                **self.address(),
                "from_time": 0.0,
                "time_span": 1e9,
                "from_pitch": 0,
                "pitch_span": 128,
            },
        )


def get_notes(client: CommandClient, arguments: Arguments) -> str:
    meter = session_meter(client)
    clip = Clip.resolve(arguments)
    command = "get_arrangement_clip_notes" if clip.arrangement else "get_notes"
    result = client.send_command(command, clip.address())
    result["notes"] = [from_wire(note, meter) for note in result.get("notes", [])]
    if clip.arrangement and "start_time" in result:
        result["start_time_bars"] = result["start_time"] / meter
    return json.dumps(result if clip.arrangement else {"notes": result["notes"]}, indent=2)


def _write(client: CommandClient, arguments: Arguments, *, replace: bool) -> str:
    meter = session_meter(client)
    clip = Clip.resolve(arguments)
    notes = arguments["params"].get("notes")
    if not isinstance(notes, list) or (not replace and not notes):
        raise ValueError("notes parameter is required")
    converted = [
        Note.parse(note, i).to_wire(meter, arrangement=clip.arrangement)
        for i, note in enumerate(notes)
    ]
    command = "add_notes_to_arrangement_clip" if clip.arrangement else "add_notes_to_clip"
    payload = {**clip.address(), "notes": converted}
    # Clear and add are separate edits. Reject known failures before deleting any notes.
    encode_command(command, payload, max_request_bytes=getattr(client, "max_request_bytes", None))
    if replace:
        clip.clear(client)
    if converted:
        client.send_command(command, payload)
    if replace:
        return f"Replaced notes in {clip} with {len(notes)} new notes"
    return f"Added {len(notes)} notes to {clip}"


def add_notes(client: CommandClient, arguments: Arguments) -> str:
    return _write(client, arguments, replace=False)


def replace_notes(client: CommandClient, arguments: Arguments) -> str:
    return _write(client, arguments, replace=True)


def clear_notes(client: CommandClient, arguments: Arguments) -> str:
    session_meter(client)
    clip = Clip.resolve(arguments)
    clip.clear(client)
    return f"Cleared all notes from {clip}"


def remove_notes(client: CommandClient, arguments: Arguments) -> str:
    meter = session_meter(client)
    clip = Clip.resolve(arguments)
    params = arguments["params"]
    start, length = params.get("from_time", 0.0), params.get("time_span", 1e9)
    pitch, span = pitch_range(params.get("from_pitch", 0), params.get("pitch_span", 128))
    # Resolve the public range before the mutation. Numeric strings are supported.
    start_beats = bars_to_beats(start, meter)
    length_beats = bars_to_beats(length, meter, duration=True)
    end = (
        float(start) + float(length)
        if isinstance(start, str) or isinstance(length, str)
        else start + length
    )
    client.send_command(
        clip.remove_command,
        {
            **clip.address(),
            "from_time": start_beats,
            "time_span": length_beats,
            "from_pitch": pitch,
            "pitch_span": span,
        },
    )
    if clip.arrangement:
        return f"Removed notes from {clip}"
    return f"Removed notes from {clip} (time bars: {start}-{end}, pitch: {pitch}-{pitch + span})"


ACTIONS: dict[str, Operation] = {
    "get_notes": get_notes,
    "add_notes": add_notes,
    "remove_notes": remove_notes,
    "clear_notes": clear_notes,
    "replace_notes": replace_notes,
}
