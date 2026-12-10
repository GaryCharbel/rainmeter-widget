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

# players whose tab title is just the site ("Netflix", "Prime Video: Show") with no media title in it
PAGE_IS_SITE = ("netflix", "prime video", "disney+")

MIN_NEEDLE = 3  # shorter media titles would match almost any window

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


def _site_in(seg: str):
    for key, lab in SITES:
        if key == "kick":
            if seg == "kick":                 # too common a word to match inside a segment
                return lab
        elif key in seg:
            return lab
    return None


def site_from_window_title(title: str, media: str = ""):
    """Site label from a browser window title, or None.

    The media's own title never counts: when `media` is given it is cut out of the window
    title first; otherwise the first segment (the page title) is skipped. So a video called
    "My YouTube setup" playing on Twitch still reads TWITCH.
    """
    t = normalize(title)
    m = normalize(media)
    if m and m in t:
        t = t.replace(m, " ", 1)
        segments = [x.strip() for x in _SEP.split(" " + t + " ")]
    else:
        segments = _SEP.split(t)[1:]
    for seg in reversed(segments):
        site = _site_in(seg)
        if site:
            return site
    return None


def page_is_site(title: str):
    """Label when the tab title itself is a player's name ("Netflix", "Prime Video: Show")."""
    page = _SEP.split(normalize(title))[0]
    for key in PAGE_IS_SITE:
        if page == key or page.startswith(key + ":"):
            return _site_in(key)
    return None


def find_site(media_title: str, window_titles, artist: str = ""):
    """Label for the site playing `media_title`, using the browser's window titles.

    1. a window containing the media title (then the artist, e.g. a Twitch channel name),
    2. else exactly one window whose tab is a player page like "Netflix",
    3. else None: the playing tab isn't visible, and the caller shows the browser name.
    """
    windows = list(window_titles)
    for needle in (media_title, artist):
        n = normalize(needle)
        if len(n) < MIN_NEEDLE:
            continue
        for t in windows:
            if n in normalize(t):
                site = site_from_window_title(t, needle)
                if site:
                    return site
    players = {page_is_site(t) for t in windows} - {None}
    if len(players) == 1:
        return players.pop()
    return None


_api = None


def _win32():
    """user32/kernel32 with full signatures, loaded once."""
    global _api
    if _api is None:
        import ctypes
        from ctypes import wintypes as w
        u = ctypes.WinDLL("user32", use_last_error=True)
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        proc = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        u.EnumWindows.argtypes, u.EnumWindows.restype = [proc, w.LPARAM], w.BOOL
        u.IsWindowVisible.argtypes, u.IsWindowVisible.restype = [w.HWND], w.BOOL
        u.GetWindowTextLengthW.argtypes, u.GetWindowTextLengthW.restype = [w.HWND], ctypes.c_int
        u.GetWindowTextW.argtypes, u.GetWindowTextW.restype = [w.HWND, w.LPWSTR, ctypes.c_int], ctypes.c_int
        u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
        u.GetWindowThreadProcessId.restype = w.DWORD
        k.OpenProcess.argtypes, k.OpenProcess.restype = [w.DWORD, w.BOOL, w.DWORD], w.HANDLE
        k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
        k.QueryFullProcessImageNameW.restype = w.BOOL
        k.CloseHandle.argtypes, k.CloseHandle.restype = [w.HANDLE], w.BOOL
        _api = (ctypes, w, u, k, proc)
    return _api


def browser_window_titles(exe: str):
    """Titles of visible top-level windows that belong to processes named `exe` (Windows only)."""
    ctypes, w, user32, kernel32, proc = _win32()
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    exe = exe.lower()
    names, titles = {}, []

    def exe_of(pid):
        if pid not in names:
            name = ""
            h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if h:
                try:
                    buf = ctypes.create_unicode_buffer(1024)
                    size = w.DWORD(1024)
                    if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                        name = buf.value.rsplit("\\", 1)[-1].lower()
                finally:
                    kernel32.CloseHandle(h)
            names[pid] = name
        return names[pid]

    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                pid = w.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if exe_of(pid.value) == exe:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    user32.GetWindowTextW(hwnd, buf, n + 1)
                    titles.append(buf.value)
        return True

    callback = proc(visit)  # keep a reference for the duration of EnumWindows
    user32.EnumWindows(callback, 0)
    return titles
