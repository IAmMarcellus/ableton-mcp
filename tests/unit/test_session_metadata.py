import unittest

from AbletonMCP_Remote_Script.session import SessionMixin


class FakeSong:
    name = "Saved Set"
    file_path = "/example/Saved Set.als"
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
        self.assertEqual(info["file_path"], "/example/Saved Set.als")

    def test_session_info_uses_empty_file_path_when_unavailable(self):
        info = FakeScript(FakeUnsavedSong())._get_session_info()

        self.assertEqual(info["file_path"], "")


if __name__ == "__main__":
    unittest.main()
