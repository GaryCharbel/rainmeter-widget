"""Now-playing bridge for the MascotClock Rainmeter skin.

Reads the Windows media session (Spotify, YouTube in a browser, etc.) and writes
np.txt as  status|SOURCE|title|artist|thumbfile|  plus the cover thumbnail.
Started hidden (pythonw) by NowPlaying.ini; exits when Rainmeter closes; single instance.
Run with --once to print one reading.
"""
import asyncio, ctypes, os, subprocess, sys

from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as Manager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
)
from winrt.windows.storage.streams import Buffer, InputStreamOptions

DIR = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(DIR, "np.txt")
ONCE = "--once" in sys.argv

BROWSERS = ("chrome", "msedge", "firefox", "opera", "brave", "vivaldi")


def label(app_id: str) -> str:
    a = (app_id or "").lower()
    if "spotify" in a:
        return "SPOTIFY"
    if any(b in a for b in BROWSERS):
        return "YOUTUBE"  # browsers don't expose the site; YouTube is the common case
    return (a.split("!")[0].split(".")[0] or "MEDIA").upper()


def clean(s) -> str:
    return " ".join(str(s or "").replace("|", " ").split())


def rainmeter_running() -> bool:
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Rainmeter.exe", "/NH"],
                       capture_output=True, text=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return "Rainmeter.exe" in r.stdout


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
    os.replace(tmp, OUT)


async def main():
    mgr = await Manager.request_async()
    last_key, slot, thumb = None, 0, ""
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
                        slot = 1 - slot
                        path = os.path.join(DIR, f"thumb{slot}.img")
                        try:
                            thumb = f"thumb{slot}.img" if await save_thumb(p, path) else ""
                        except Exception:
                            thumb = ""
                        last_key = key
                    status = "playing" if playing else "paused"
                    line = f"{status}|{label(s.source_app_user_model_id)}|{clean(p.title)}|{clean(p.artist)}|{thumb}|"
        except Exception:
            pass
        write(line)
        if ONCE:
            print(line)
            return
        ticks += 1
        if ticks % 10 == 0 and not rainmeter_running():
            return
        await asyncio.sleep(1.0)


if __name__ == "__main__":
    if not ONCE:
        # single instance
        ctypes.windll.kernel32.CreateMutexW(None, False, "MascotClockNowPlaying")
        if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            sys.exit(0)
    asyncio.run(main())
