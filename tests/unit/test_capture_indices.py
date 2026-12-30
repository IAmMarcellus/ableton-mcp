"""Raw session capture requests cannot prepare the helper for a missing clip."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from AbletonMCP_Remote_Script.audio_capture import AudioCaptureMixin
from tests.helpers.live import complete


@pytest.mark.parametrize("clip_index", [-1, 1, False, -0.5, 0])
@pytest.mark.parametrize("stage", ["prepare", "start"])
def test_invalid_capture_target_is_rejected_before_preparation(tmp_path, clip_index, stage):
    slot = SimpleNamespace(has_clip=False, fire=Mock())
    track = SimpleNamespace(clip_slots=[slot])
    surface = AudioCaptureMixin()
    surface._song = SimpleNamespace(tracks=[track], master_track=track, tempo=120)
    surface._ensure_audio_capture_helper = Mock(return_value=(None, []))
    surface._send_audio_capture_helper_command = Mock()
    surface._find_audio_capture_devices = Mock(return_value=[])
    params = {
        "scope": "session_clip",
        "track_index": 0,
        "clip_index": clip_index,
        "duration_beats": 1.0,
        "capture_id": "test",
        "file_path": str(tmp_path / "test.wav"),
    }
    with pytest.raises((IndexError, TypeError, RuntimeError), match=r"[Cc]lip"):
        complete(getattr(surface, f"_{stage}_audio_capture")(params))
    surface._ensure_audio_capture_helper.assert_not_called()
    surface._send_audio_capture_helper_command.assert_not_called()
    slot.fire.assert_not_called()
