"""Now-playing bridge for the MascotClock Rainmeter skin.

Reads the Windows media session (Spotify, YouTube/Twitch/... in a browser, etc.) and writes
np.txt as  status|SOURCE|title|artist|thumbfile|  plus the cover thumbnail.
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

DIR = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(DIR, "np.txt")
ONCE = "--once" in sys.argv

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


def clean(s) -> str:
    return " ".join(str(s or "").replace("|", " ").split())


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
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(line)
    for _ in range(5):  # Rainmeter may have np.txt open for a moment
        try:
            os.replace(tmp, OUT)
            return
        except OSError:
            time.sleep(0.05)


async def main():
    mgr = await Manager.request_async()
    last_key, slot, thumb, tries = None, 0, "", 0
    ticks = 0
    while True:
        line = "idle|||||"
        try:
            sessions = list(mgr.get_sessions())
            playing = [s for s in sessions
                       if s.get_playback_info().playback_status == Status.PLAYING]
            s = playing[0] if playing else mgr.get_current_session()
            if s:
                p = await s.try_get_media_properties_async()
                if p and p.title:
                    key = (s.source_app_user_model_id, p.title, p.artist)
                    if key != last_key:
                        thumb, tries, last_key = "", 0, key
                    # apps often publish the title before the art: retry for ~10 s
                    if not thumb and tries < 10:
                        tries += 1
                        nxt = 1 - slot
                        try:
                            if await save_thumb(p, os.path.join(DIR, f"thumb{nxt}.img")):
                                slot, thumb = nxt, f"thumb{nxt}.img"
                        except Exception:
                            pass
                    status = "playing" if playing else "paused"
                    line = f"{status}|{label(s.source_app_user_model_id, p.title)}|{clean(p.title)}|{clean(p.artist)}|{thumb}|"
        except Exception:
            pass
        try:
            write(line)
        except OSError:
            pass
        if ONCE:
            print(line)
            return
        ticks += 1
        if ticks % 10 == 0 and not rainmeter_running():
            return
        await asyncio.sleep(1.0)


if __name__ == "__main__":
    if not ONCE:
        # single instance: keep the handle alive for the life of the process
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        _mutex = kernel32.CreateMutexW(None, False, "MascotClockNowPlaying")
        if not _mutex or ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            sys.exit(0)
    asyncio.run(main())
