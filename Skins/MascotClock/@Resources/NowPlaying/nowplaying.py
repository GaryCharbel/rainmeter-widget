"""Now-playing bridge for the MascotClock Rainmeter skin.

Reads every Windows media session (Spotify, YouTube/Twitch/... in a browser, etc.) and writes
np.txt (format in npdata.py: a count line + one line per session) plus a cover per track.
Started hidden (pythonw) by NowPlaying.ini; exits when Rainmeter closes; single instance.
Run with --once to print one reading.
"""
import asyncio, ctypes, os, subprocess, sys, time

from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as Manager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
)
from winrt.windows.storage.streams import Buffer, InputStreamOptions

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sites import browser_for, browser_window_titles, find_site  # noqa: E402
from npdata import build, thumb_name  # noqa: E402

DIR = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(DIR, "np.txt")
ONCE = "--once" in sys.argv
POLL = 0.5  # seconds between media-session reads

def label(app_id: str, title: str = "") -> str:
    a = (app_id or "").lower()
    if "spotify" in a:
        return "SPOTIFY"
    browser = browser_for(app_id)
    if browser:
        exe, browser_label = browser
        try:
            site = find_site(title, browser_window_titles(exe))
        except Exception:
            site = None
        # the site is only readable when the playing tab is the visible one
        return site or browser_label
    app = a.split("!")[0].split("_")[0]      # "microsoft.zunemusic_8wek..." -> "microsoft.zunemusic"
    if app.endswith(".exe"):
        app = app[:-4]                         # "vlc.exe" -> "vlc"
    name = app.split(".")[-1]                  # "microsoft.zunemusic" -> "zunemusic"
    if name.startswith("zune"):
        return "MEDIA PLAYER"
    return (name or "MEDIA").upper()


def rainmeter_running() -> bool:
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Rainmeter.exe", "/NH"],
                           capture_output=True, text=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return "Rainmeter.exe" in r.stdout
    except Exception:
        return True  # can't tell -> keep running


async def save_thumb(props, path) -> bool:
    if not props.thumbnail:
        return False
    stream = await props.thumbnail.open_read_async()
    size = stream.size
    if not size:
        return False
    buf = Buffer(size)
    await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
    with open(path, "wb") as f:
        f.write(bytes(buf))
    return True


def write(line: str):
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(line)
    for _ in range(5):  # Rainmeter may have np.txt open for a moment
        try:
            os.replace(tmp, OUT)
            return
        except OSError:
            time.sleep(0.05)


def remove_stale_thumbs(keep):
    for f in os.listdir(DIR):
        if f.startswith("thumb") and f.endswith(".img") and f not in keep:
            try:
                os.remove(os.path.join(DIR, f))
            except OSError:
                pass  # Rainmeter may still have it open; try again next tick


async def main():
    mgr = await Manager.request_async()
    covers = {}  # track key -> {"thumb": file name or "", "tries": n}
    ticks, last_text = 0, None
    while True:
        entries = []
        try:
            for s in mgr.get_sessions():
                st = s.get_playback_info().playback_status
                if st not in (Status.PLAYING, Status.PAUSED):
                    continue
                p = await s.try_get_media_properties_async()
                if not (p and p.title):
                    continue
                app = s.source_app_user_model_id
                key = (app, p.title, p.artist)
                c = covers.setdefault(key, {"thumb": "", "tries": 0})
                # apps often publish the title before the art: retry for ~10 s
                if not c["thumb"] and c["tries"] < 20:
                    c["tries"] += 1
                    name = thumb_name(key)
                    try:
                        if await save_thumb(p, os.path.join(DIR, name)):
                            c["thumb"] = name
                    except Exception:
                        pass
                entries.append({"status": "playing" if st == Status.PLAYING else "paused",
                                "source": label(app, p.title), "title": p.title,
                                "artist": p.artist, "thumb": c["thumb"]})
        except Exception:
            pass
        text = build(entries)
        live = {k for k in covers if any(e["title"] == k[1] and e["artist"] == k[2] for e in entries)}
        covers = {k: v for k, v in covers.items() if k in live}
        if text != last_text:  # only touch the file when something changed
            try:
                write(text)
                last_text = text
            except OSError:
                pass
        remove_stale_thumbs({v["thumb"] for v in covers.values() if v["thumb"]})
        if ONCE:
            print(text, end="")
            return
        ticks += 1
        if ticks % 20 == 0 and not rainmeter_running():
            return
        await asyncio.sleep(POLL)


if __name__ == "__main__":
    if not ONCE:
        # single instance: keep the handle alive for the life of the process
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        _mutex = kernel32.CreateMutexW(None, False, "MascotClockNowPlaying")
        if not _mutex or ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            sys.exit(0)
    asyncio.run(main())
