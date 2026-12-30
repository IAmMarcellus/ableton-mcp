#!/usr/bin/env python3
"""
Arrangement View MIDI Note Management Test Script for Ableton MCP

Requires ABLETON_MCP_LIVE=1. Run only with a disposable Live set.
"""

if __package__ or __name__ != "__main__":
    from scripts.live import _diagnostics as live
else:
    import _diagnostics as live


def send_command(command_type, params=None):
    return live.send_command(__name__, command_type, params)


def main():
    print("🎹 Testing Arrangement View MIDI Note Management...")

    # 1. Create a MIDI track
    print("\n1. Creating MIDI track...")
    resp = send_command("create_midi_track", {"index": -1})
    if not resp or resp.get("status") != "success":
        print(f"❌ Failed to create MIDI track: {resp}")
        return

    track_index = resp["result"]["index"]
    print(f"✅ Created MIDI track at index {track_index}")

    # 2. Create an arrangement clip
    print("\n2. Creating arrangement MIDI clip...")
    # start_time and length in beats (4.0 beats = 1 bar)
    resp = send_command(
        "create_arrangement_midi_clip",
        {"track_index": track_index, "start_time": 4.0, "length": 4.0},
    )
    if not resp or resp.get("status") != "success":
        print(f"❌ Failed to create arrangement clip: {resp}")
        return
    print(f"✅ Created arrangement MIDI clip on track {track_index} at beat 4.0")

    # 3. List arrangement clips to get index
    print("\n3. Listing arrangement clips...")
    resp = send_command("get_arrangement_clips", {"track_index": track_index})
    if not resp or resp.get("status") != "success":
        print(f"❌ Failed to list arrangement clips: {resp}")
        return

    clips = resp["result"]["arrangement_clips"]
    if not clips:
        print("❌ No arrangement clips found on track")
        return

    # Find the clip we just created (should be the last one or only one)
    clip_index = len(clips) - 1
    print(f"✅ Found {len(clips)} clips. Using clip at index {clip_index}")

    # 4. Add notes to arrangement clip
    print("\n4. Adding notes to arrangement clip...")
    notes = [
        {"pitch": 60, "time": 0.0, "duration": 1.0, "velocity": 100},
        {"pitch": 62, "time": 1.0, "duration": 1.0, "velocity": 110},
        {"pitch": 64, "time": 2.0, "duration": 1.0, "velocity": 120},
    ]
    resp = send_command(
        "add_notes_to_arrangement_clip",
        {"track_index": track_index, "clip_index": clip_index, "notes": notes},
    )
    if not resp or resp.get("status") != "success":
        print(f"❌ Failed to add notes to arrangement clip: {resp}")
        return
    print(f"✅ Added {resp['result']['note_count']} notes to arrangement clip")

    # 5. Get notes from arrangement clip
    print("\n5. Getting notes from arrangement clip...")
    resp = send_command(
        "get_arrangement_clip_notes", {"track_index": track_index, "clip_index": clip_index}
    )
    if not resp or resp.get("status") != "success":
        print(f"❌ Failed to get arrangement clip notes: {resp}")
        return

    received_notes = resp["result"]["notes"]
    print(f"✅ Retrieved {len(received_notes)} notes from arrangement clip")
    for i, note in enumerate(received_notes):
        print(
            f"   Note {i}: Pitch={note['pitch']}, Time={note['time']}, Duration={note['duration']}"
        )

    # 6. Remove notes from arrangement clip
    print("\n6. Removing notes from arrangement clip (pitch 62)...")
    resp = send_command(
        "remove_arrangement_clip_notes",
        {
            "track_index": track_index,
            "clip_index": clip_index,
            "from_time": 0.0,
            "time_span": 4.0,
            "from_pitch": 62,
            "pitch_span": 1,
        },
    )
    if not resp or resp.get("status") != "success":
        print(f"❌ Failed to remove arrangement clip notes: {resp}")
        return
    print("✅ Removed notes in specified range")

    # 7. Verify removal
    print("\n7. Verifying removal from arrangement clip...")
    resp = send_command(
        "get_arrangement_clip_notes", {"track_index": track_index, "clip_index": clip_index}
    )
    remaining_notes = resp["result"]["notes"]
    print(f"✅ Remaining notes: {len(remaining_notes)}")

    if any(n["pitch"] == 62 for n in remaining_notes):
        print("❌ Note with pitch 62 was NOT removed from arrangement clip")
    else:
        print("✅ Note with pitch 62 was successfully removed from arrangement clip")

    print("\n🎉 Arrangement view note management test completed!")


if __name__ == "__main__":
    live.require_opt_in(__name__)
    raise SystemExit(main())
