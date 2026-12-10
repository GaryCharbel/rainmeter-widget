"""Work out which website a browser is playing media from.

Windows' media session tells us *which browser* is playing and the media title,
but not the site. Browser window titles do carry it ("Song - YouTube - Google Chrome"),
so we find the window showing the playing media and read the site from its title.

Everything here except `browser_window_titles` is pure, so it can be tested anywhere.
"""
import re

# media-session app id (lowercased) fragment -> (process exe, fallback label)
BROWSERS = {
    "chrome": ("chrome.exe", "CHROME"),
    "msedge": ("msedge.exe", "EDGE"),
    "308046b0af4a39cb": ("firefox.exe", "FIREFOX"),  # Firefox's registered app id
    "firefox": ("firefox.exe", "FIREFOX"),
    "opera": ("opera.exe", "OPERA"),
    "brave": ("brave.exe", "BRAVE"),
    "vivaldi": ("vivaldi.exe", "VIVALDI"),
}

# site keyword (matched inside a title segment, lowercased) -> label. Order matters.
SITES = (
    ("youtube music", "YOUTUBE MUSIC"),
    ("youtube", "YOUTUBE"),
    ("twitch", "TWITCH"),
    ("netflix", "NETFLIX"),
    ("soundcloud", "SOUNDCLOUD"),
    ("spotify", "SPOTIFY"),
    ("deezer", "DEEZER"),
    ("apple music", "APPLE MUSIC"),
    ("prime video", "PRIME VIDEO"),
    ("disney+", "DISNEY+"),
    ("kick", "KICK"),
)

_SEP = re.compile(r"\s[-|–—·]\s")              # " - ", " | ", " – ", " — ", " · "
_INVISIBLE = re.compile(r"[​-‏⁠﻿]")        # Edge hides a zero-width space in its name
_MORE_PAGES = re.compile(r"\s+and \d+ more (?:pages?|tabs?)", re.I)
_NOTIF = re.compile(r"^\(\d+\)\s*")                            # "(3) Video title" unread-count prefix


def browser_for(app_id: str):
    """(exe, fallback label) when the media-session app id is a browser, else None."""
    a = (app_id or "").lower()
    for frag, info in BROWSERS.items():
        if frag in a:
            return info
    return None


def normalize(s: str) -> str:
    s = _INVISIBLE.sub("", s or "")
    s = _MORE_PAGES.sub("", s)
    s = _NOTIF.sub("", s.strip())
    return " ".join(s.split()).casefold()


def site_from_window_title(title: str):
    """Site label from a browser window title, or None.

    The first segment is the page/media title itself, so it is never used: a video
    called "My YouTube setup" playing on Twitch must not read as YouTube.
    """
    segments = _SEP.split(normalize(title))
    for seg in reversed(segments[1:]):
        for key, lab in SITES:
            if key == "kick":
                if seg == "kick":                 # too common a word to match inside a segment
                    return lab
            elif key in seg:
                return lab
    return None


def find_site(media_title: str, window_titles):
    """Label for the site playing `media_title`, using the browser's window titles.

    Only the active tab of each window is in its title, so this returns None when the
    playing tab isn't the visible one; the caller then falls back to the browser name.
    """
    needle = normalize(media_title)[:60]
    if not needle:
        return None
    for t in window_titles:
        if needle in normalize(t):
            site = site_from_window_title(t)
            if site:
                return site
    return None


def browser_window_titles(exe: str):
    """Titles of visible top-level windows that belong to processes named `exe` (Windows only)."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    exe = exe.lower()
    names, titles = {}, []

    def exe_of(pid):
        if pid not in names:
            name = ""
            h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if h:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(1024)
                if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                    name = buf.value.rsplit("\\", 1)[-1].lower()
                kernel32.CloseHandle(h)
            names[pid] = name
        return names[pid]

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if exe_of(pid.value) == exe:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    user32.GetWindowTextW(hwnd, buf, n + 1)
                    titles.append(buf.value)
        return True

    user32.EnumWindows(visit, 0)
    return titles
