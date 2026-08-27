import importlib.util
import pathlib
import sys
import types
import unittest


REMOTE_SCRIPT_DIR = pathlib.Path(__file__).resolve().parents[1] / "AbletonMCP_Remote_Script"
package = types.ModuleType("AbletonMCP_Remote_Script")
package.__path__ = [str(REMOTE_SCRIPT_DIR)]
sys.modules.setdefault("AbletonMCP_Remote_Script", package)

spec = importlib.util.spec_from_file_location(
    "AbletonMCP_Remote_Script.session",
    REMOTE_SCRIPT_DIR / "session.py",
)
session_module = importlib.util.module_from_spec(spec)
sys.modules["AbletonMCP_Remote_Script.session"] = session_module
assert spec and spec.loader
spec.loader.exec_module(session_module)
SessionMixin = session_module.SessionMixin


class FakeSong:
    name = "Saved Set"
    file_path = "/Users/marcellus/Music/Saved Set.als"
    tempo = 124
    signature_numerator = 4
    signature_denominator = 4
    is_playing = False
    current_song_time = 0
    loop_start = 0
    loop_length = 4
    loop = False
    tracks = ()
    return_tracks = ()
    scenes = ()


class FakeUnsavedSong:
    name = "Untitled"
    tempo = 124
    signature_numerator = 4
    signature_denominator = 4
    is_playing = False
    current_song_time = 0
    loop_start = 0
    loop_length = 4
    loop = False
    tracks = ()
    return_tracks = ()
    scenes = ()


class FakeScript(SessionMixin):
    def __init__(self, song):
        self._song = song
        self.messages = []

    def log_message(self, message):
        self.messages.append(message)


class SessionMetadataTest(unittest.TestCase):
    def test_session_info_includes_file_path(self):
        info = FakeScript(FakeSong())._get_session_info()

        self.assertEqual(info["name"], "Saved Set")
        self.assertEqual(info["file_path"], "/Users/marcellus/Music/Saved Set.als")

    def test_session_info_uses_empty_file_path_when_unavailable(self):
        info = FakeScript(FakeUnsavedSong())._get_session_info()

        self.assertEqual(info["file_path"], "")


if __name__ == "__main__":
    unittest.main()
