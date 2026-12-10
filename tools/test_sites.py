"""Tests for the browser site detection. Run: python tools/test_sites.py"""
import pathlib, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent
                       / "Skins" / "MascotClock" / "@Resources" / "NowPlaying"))
from sites import browser_for, find_site, site_from_window_title  # noqa: E402

ZWSP = "​"


class SiteFromWindowTitle(unittest.TestCase):
    def test_youtube_chrome(self):
        self.assertEqual(site_from_window_title("Lofi beats - YouTube - Google Chrome"), "YOUTUBE")

    def test_youtube_with_unread_count(self):
        self.assertEqual(site_from_window_title("(3) Lofi beats - YouTube - Google Chrome"), "YOUTUBE")

    def test_youtube_music_beats_youtube(self):
        self.assertEqual(site_from_window_title("Song - YouTube Music - Google Chrome"), "YOUTUBE MUSIC")

    def test_edge_profile_and_more_pages(self):
        t = f"Clip - YouTube and 4 more pages - Personal - Microsoft{ZWSP} Edge"
        self.assertEqual(site_from_window_title(t), "YOUTUBE")

    def test_firefox_em_dash(self):
        self.assertEqual(site_from_window_title("streamer - Twitch — Mozilla Firefox"), "TWITCH")

    def test_soundcloud_pipe(self):
        t = "Stream Track by Artist | Listen online for free on SoundCloud - Google Chrome"
        self.assertEqual(site_from_window_title(t), "SOUNDCLOUD")

    def test_netflix(self):
        self.assertEqual(site_from_window_title("Show S1E2 - Netflix - Google Chrome"), "NETFLIX")

    def test_page_title_word_is_ignored(self):
        # the video is ABOUT YouTube but plays on Twitch
        self.assertEqual(site_from_window_title("My YouTube setup - Twitch - Google Chrome"), "TWITCH")

    def test_unknown_site(self):
        self.assertIsNone(site_from_window_title("Some blog post - Google Chrome"))

    def test_kick_only_whole_segment(self):
        self.assertEqual(site_from_window_title("streamer - Kick - Google Chrome"), "KICK")
        self.assertIsNone(site_from_window_title("Kickboxing tips - Some site - Google Chrome"))


class FindSite(unittest.TestCase):
    windows = [
        "Inbox - Gmail - Google Chrome",
        "The Most TOXIC Trio.. - YouTube - Google Chrome",
    ]

    def test_matches_the_window_showing_the_media(self):
        self.assertEqual(find_site("The Most TOXIC Trio..", self.windows), "YOUTUBE")

    def test_case_and_spacing_insensitive(self):
        self.assertEqual(find_site("the most  toxic trio..", self.windows), "YOUTUBE")

    def test_background_tab_gives_none(self):
        self.assertIsNone(find_site("Some other video", self.windows))

    def test_empty_title(self):
        self.assertIsNone(find_site("", self.windows))


class BrowserFor(unittest.TestCase):
    def test_ids(self):
        self.assertEqual(browser_for("Chrome"), ("chrome.exe", "CHROME"))
        self.assertEqual(browser_for("MSEdge"), ("msedge.exe", "EDGE"))
        self.assertEqual(browser_for("308046B0AF4A39CB"), ("firefox.exe", "FIREFOX"))
        self.assertIsNone(browser_for("Spotify.exe"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
