#!/usr/bin/env python3
"""
MIDI Note Management Test Script for Ableton MCP

Requires ABLETON_MCP_LIVE=1. Run only with a disposable Live set.
"""

if __package__ or __name__ != "__main__":
    from scripts.live import _diagnostics as live
else:
    import _diagnostics as live


def send_command(command_type, params=None):
    return live.send_command(__name__, command_type, params)


def main():
    print("🎹 Testing MIDI Note Management...")

    # 1. Create a MIDI track
    print("\n1. Creating MIDI track...")
    resp = send_command("create_midi_track", {"index": -1})
    if not resp or resp.get("status") != "success":
        print(f"❌ Failed to create MIDI track: {resp}")
        return

    track_index = resp["result"]["index"]
    print(f"✅ Created MIDI track at index {track_index}")

    # 2. Create a clip
    print("\n2. Creating MIDI clip...")
    clip_index = 0
    resp = send_command(
        "create_clip", {"track_index": track_index, "clip_index": clip_index, "length": 4.0}
    )
    if not resp or resp.get("status") != "success":
        print(f"❌ Failed to create clip: {resp}")
        return
    print(f"✅ Created 4-beat MIDI clip in slot {clip_index}")

    # 3. Add notes
    print("\n3. Adding notes...")
    notes = [
        {"pitch": 60, "time": 0.0, "duration": 1.0, "velocity": 100},
        {"pitch": 64, "time": 1.0, "duration": 1.0, "velocity": 110},
        {"pitch": 67, "time": 2.0, "duration": 1.0, "velocity": 120},
        {"pitch": 72, "time": 3.0, "duration": 1.0, "velocity": 127},
    ]
    resp = send_command(
        "add_notes_to_clip", {"track_index": track_index, "clip_index": clip_index, "notes": notes}
    )
    if not resp or resp.get("status") != "success":
        print(f"❌ Failed to add notes: {resp}")
        return
    print(f"✅ Added {resp['result']['note_count']} notes to clip")

    # 4. Get notes
    print("\n4. Getting notes...")
    resp = send_command("get_notes", {"track_index": track_index, "clip_index": clip_index})
    if not resp or resp.get("status") != "success":
        print(f"❌ Failed to get notes: {resp}")
        return

    received_notes = resp["result"]["notes"]
    print(f"✅ Retrieved {len(received_notes)} notes")
    for i, note in enumerate(received_notes):
        print(
            f"   Note {i}: Pitch={note['pitch']}, Time={note['time']}, Duration={note['duration']}"
        )

    if len(received_notes) != len(notes):
        print(f"⚠️ Warning: Expected {len(notes)} notes, but got {len(received_notes)}")

    # 5. Remove notes
    print("\n5. Removing notes (pitch 64)...")
    resp = send_command(
        "remove_notes_extended",
        {
            "track_index": track_index,
            "clip_index": clip_index,
            "from_time": 0.0,
            "time_span": 4.0,
            "from_pitch": 64,
            "pitch_span": 1,
        },
    )
    if not resp or resp.get("status") != "success":
        print(f"❌ Failed to remove notes: {resp}")
        return
    print("✅ Removed notes in specified range")

    # 6. Verify removal
    print("\n6. Verifying removal...")
    resp = send_command("get_notes", {"track_index": track_index, "clip_index": clip_index})
    remaining_notes = resp["result"]["notes"]
    print(f"✅ Remaining notes: {len(remaining_notes)}")
    for i, note in enumerate(remaining_notes):
        print(f"   Note {i}: Pitch={note['pitch']}, Time={note['time']}")

    if any(n["pitch"] == 64 for n in remaining_notes):
        print("❌ Note with pitch 64 was NOT removed")
    else:
        print("✅ Note with pitch 64 was successfully removed")

    print("\n🎉 Note management test completed!")


if __name__ == "__main__":
    live.require_opt_in(__name__)
    raise SystemExit(main())
