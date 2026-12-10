"""Tests for np.txt formatting. Run: python tools/test_npdata.py"""
import pathlib, re, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent
                       / "Skins" / "MascotClock" / "@Resources" / "NowPlaying"))
from npdata import SLOTS, build, thumb_name  # noqa: E402

# the same pattern NowPlaying.ini uses. The skin's (?siU) = case-insensitive + DOTALL + ungreedy;
# Python has no global ungreedy flag, so this mirrors the other two.
ROW = r"(.*)\|(.*)\|(.*)\|(.*)\|(.*)\|"
SKIN_RE = re.compile(r"^(.*)\|\r?\n" + r"\r?\n".join([ROW] * SLOTS), re.S | re.I)


def e(status, source, title, artist="", thumb=""):
    return dict(status=status, source=source, title=title, artist=artist, thumb=thumb)


class Build(unittest.TestCase):
    def test_idle(self):
        text = build([])
        self.assertEqual(text.splitlines()[0], "0|")
        self.assertEqual(len(text.splitlines()), SLOTS + 1)
        self.assertTrue(SKIN_RE.match(text))

    def test_only_playing_sessions_split(self):
        text = build([e("paused", "SPOTIFY", "Song"), e("playing", "YOUTUBE", "Video"),
                      e("playing", "TWITCH", "Stream")])
        lines = text.splitlines()
        self.assertEqual(lines[0], "2|")
        self.assertTrue(lines[1].startswith("playing|YOUTUBE|Video|"))
        self.assertTrue(lines[2].startswith("playing|TWITCH|Stream|"))

    def test_one_playing_plus_paused_stays_single(self):
        text = build([e("paused", "SPOTIFY", "Song"), e("playing", "YOUTUBE", "Video")])
        lines = text.splitlines()
        self.assertEqual(lines[0], "1|")
        self.assertTrue(lines[1].startswith("playing|YOUTUBE|Video|"))

    def test_nothing_playing_shows_one_paused(self):
        text = build([e("paused", "SPOTIFY", "Song"), e("paused", "YOUTUBE", "Video")])
        lines = text.splitlines()
        self.assertEqual(lines[0], "1|")
        self.assertTrue(lines[1].startswith("paused|SPOTIFY|Song|"))

    def test_caps_at_slots(self):
        text = build([e("playing", "X", f"t{i}") for i in range(5)])
        self.assertEqual(text.splitlines()[0], f"{SLOTS}|")
        self.assertEqual(len(text.splitlines()), SLOTS + 1)

    def test_pipes_and_newlines_cannot_break_the_format(self):
        text = build([e("playing", "TWITCH", "a|b\nc", "d|e")])
        m = SKIN_RE.match(text)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(4), "a b c")
        self.assertEqual(m.group(5), "d e")

    def test_regex_groups_line_up(self):
        text = build([e("playing", "SPOTIFY", "S", "A", "thumb_1.img"),
                      e("playing", "TWITCH", "T", "B", "")])
        g = SKIN_RE.match(text).groups()
        self.assertEqual(g[0], "2")
        self.assertEqual(g[1:6], ("playing", "SPOTIFY", "S", "A", "thumb_1.img"))
        self.assertEqual(g[6:11], ("playing", "TWITCH", "T", "B", ""))
        self.assertEqual(g[11:16], ("", "", "", "", ""))


class ThumbName(unittest.TestCase):
    def test_stable_and_distinct(self):
        a = thumb_name(("Spotify.exe", "Song", "Artist"))
        self.assertEqual(a, thumb_name(("Spotify.exe", "Song", "Artist")))
        self.assertNotEqual(a, thumb_name(("Spotify.exe", "Other", "Artist")))
        self.assertTrue(a.startswith("thumb") and a.endswith(".img"))

    def test_new_art_for_same_track_gets_new_name(self):
        key = ("Chrome", "Video", "Channel")
        self.assertNotEqual(thumb_name(key, 1), thumb_name(key, 2))


if __name__ == "__main__":
    unittest.main(verbosity=1)
