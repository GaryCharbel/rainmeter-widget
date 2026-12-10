"""Tests for np.txt formatting and the cover tint. Run: python tools/test_npdata.py"""
import datetime, pathlib, re, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent
                       / "Skins" / "MascotClock" / "@Resources" / "NowPlaying"))
from npdata import DEFAULT_TINT, EMPTY, FIELDS, SLOTS, beat, build, clock, message, progress, thumb_name  # noqa: E402
from tint import tint_from_pixels  # noqa: E402

# the same pattern NowPlaying.ini uses. The skin's (?siU) = case-insensitive + DOTALL + ungreedy;
# Python has no global ungreedy flag, so this mirrors the other two.
ROW = r"(.*)\|" * FIELDS
SKIN_RE = re.compile(r"^(.*)\|(.*)\|(.*)\|(.*)\|\r?\n" + r"\r?\n".join([ROW] * SLOTS), re.S | re.I)
HEADER = 4


def e(status, source, title, artist="", thumb="", **kw):
    return dict(status=status, source=source, title=title, artist=artist, thumb=thumb, **kw)


def text_of(entries, **kw):
    return build(entries, **kw)[0]


class Build(unittest.TestCase):
    def test_idle(self):
        text = text_of([])
        self.assertTrue(text.startswith("0|"))
        self.assertEqual(len(text.splitlines()), SLOTS + 1)
        self.assertEqual(text.splitlines()[1], EMPTY)
        self.assertTrue(SKIN_RE.match(text))

    def test_only_playing_sessions_split(self):
        lines = text_of([e("paused", "SPOTIFY", "Song"), e("playing", "YOUTUBE", "Video"),
                         e("playing", "TWITCH", "Stream")]).splitlines()
        self.assertTrue(lines[0].startswith("2|"))
        self.assertTrue(lines[1].startswith("playing|YOUTUBE|Video|"))
        self.assertTrue(lines[2].startswith("playing|TWITCH|Stream|"))

    def test_one_playing_plus_paused_stays_single(self):
        lines = text_of([e("paused", "SPOTIFY", "Song"), e("playing", "YOUTUBE", "Video")]).splitlines()
        self.assertTrue(lines[0].startswith("1|"))
        self.assertTrue(lines[1].startswith("playing|YOUTUBE|Video|"))

    def test_nothing_playing_shows_one_paused(self):
        lines = text_of([e("paused", "SPOTIFY", "Song"), e("paused", "YOUTUBE", "Video")]).splitlines()
        self.assertTrue(lines[0].startswith("1|"))
        self.assertTrue(lines[1].startswith("paused|SPOTIFY|Song|"))

    def test_paused_from_card_keeps_its_column(self):
        # two were playing; the user paused YouTube from the card -> it stays, in place
        lines = text_of([e("paused", "YOUTUBE", "Video", pinned=True),
                         e("playing", "SPOTIFY", "Song")]).splitlines()
        self.assertTrue(lines[0].startswith("2|"))
        self.assertTrue(lines[1].startswith("paused|YOUTUBE|Video|"))
        self.assertTrue(lines[2].startswith("playing|SPOTIFY|Song|"))

    def test_caps_at_slots(self):
        text = text_of([e("playing", "X", f"t{i}") for i in range(5)])
        self.assertTrue(text.startswith(f"{SLOTS}|"))
        self.assertEqual(len(text.splitlines()), SLOTS + 1)

    def test_pipes_and_newlines_cannot_break_the_format(self):
        m = SKIN_RE.match(text_of([e("playing", "TWITCH", "a|b\nc", "d|e")]))
        self.assertIsNotNone(m)
        self.assertEqual(m.group(HEADER + 3), "a b c")
        self.assertEqual(m.group(HEADER + 4), "d e")

    def test_regex_groups_line_up(self):
        text = text_of([e("playing", "SPOTIFY", "S", "A", "thumb_1.img", pos=83, dur=225),
                        e("playing", "TWITCH", "T", "B", "")],
                       now_beat=123, tint=("1,2,3", "4,5,6"))
        g = SKIN_RE.match(text).groups()
        self.assertEqual(g[:HEADER], ("2", "123", "1,2,3", "4,5,6"))
        self.assertEqual(g[HEADER:HEADER + FIELDS],
                         ("playing", "SPOTIFY", "S", "A", "thumb_1.img", "83.0", "225", "1:23 / 3:45"))
        self.assertEqual(g[HEADER + FIELDS:HEADER + 2 * FIELDS],
                         ("playing", "TWITCH", "T", "B", "", "0", "0", ""))
        self.assertEqual(g[HEADER + 2 * FIELDS:], ("",) * FIELDS)

    def test_message_row(self):
        g = SKIN_RE.match(message("setup", "NOW PLAYING", "Setting up...", "One-time", 7)).groups()
        self.assertEqual(g[:2], ("1", "7"))
        self.assertEqual(g[HEADER:HEADER + 4], ("setup", "NOW PLAYING", "Setting up...", "One-time"))


class Progress(unittest.TestCase):
    def test_clock(self):
        self.assertEqual(clock(0), "0:00")
        self.assertEqual(clock(225), "3:45")
        self.assertEqual(clock(3725), "1:02:05")

    def test_clamped_and_no_timeline(self):
        self.assertEqual(progress(400, 225), ("225.0", 225, "3:45 / 3:45"))
        self.assertEqual(progress(-3, 225), ("0.0", 225, "0:00 / 3:45"))
        self.assertEqual(progress(12.34, 225)[0], "12.3")
        self.assertEqual(progress(50, 0), ("0", 0, ""))


class Heartbeat(unittest.TestCase):
    def test_matches_rainmeter_time_scale(self):
        # Rainmeter's Time measure value: seconds since 1601-01-01 (local)
        self.assertEqual(beat(datetime.datetime(1601, 1, 1, 0, 1, 0)), 60)
        self.assertEqual(beat(datetime.datetime(2026, 1, 1)) - beat(datetime.datetime(2025, 12, 31)), 86400)


class ThumbName(unittest.TestCase):
    def test_stable_and_distinct(self):
        a = thumb_name(("Spotify.exe", "Song", "Artist"))
        self.assertEqual(a, thumb_name(("Spotify.exe", "Song", "Artist")))
        self.assertNotEqual(a, thumb_name(("Spotify.exe", "Other", "Artist")))
        self.assertTrue(a.startswith("thumb") and a.endswith(".img"))

    def test_new_art_for_same_track_gets_new_name(self):
        key = ("Chrome", "Video", "Channel")
        self.assertNotEqual(thumb_name(key, 1), thumb_name(key, 2))


class Tint(unittest.TestCase):
    def test_grey_cover_gives_default(self):
        self.assertEqual(tint_from_pixels([(128, 128, 128)] * 500), DEFAULT_TINT)

    def test_small_vivid_area_beats_big_dull_area(self):
        pixels = [(110, 120, 130)] * 2000 + [(255, 90, 0)] * 200   # grey-blue sky, orange sun
        low, high = tint_from_pixels(pixels)
        r, g, b = map(int, low.split(","))
        self.assertGreater(r, g)
        self.assertGreater(g, b)            # orange-ish
        self.assertNotEqual(low, high)

    def test_stray_pixels_ignored(self):
        self.assertEqual(tint_from_pixels([(0, 0, 0)] * 900 + [(255, 0, 0)] * 5), DEFAULT_TINT)


if __name__ == "__main__":
    unittest.main(verbosity=1)
