"""Now-playing bridge for the MascotClock Rainmeter skin.

Reads every Windows media session (Spotify, YouTube/Twitch/... in a browser, etc.) and writes
np.txt (format in npdata.py: a count line + one line per session) plus a cover per track.
Started hidden (pythonw) by NowPlaying.ini; exits when Rainmeter closes; single instance.
Run with --once to print one reading.
"""
import asyncio, ctypes, hashlib, os, subprocess, sys, time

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
POLL = 0.5          # seconds between media-session reads
FRESH_TICKS = 16    # re-read a new track's art every tick for its first ~8 s
SLOW_EVERY = 10     # ...then every ~5 s, in case the art arrives late or changes

def label(app_id: str, title: str = "", artist: str = "") -> str:
    a = (app_id or "").lower()
    if "spotify" in a:
        return "SPOTIFY"
    browser = browser_for(app_id)
    if browser:
        exe, browser_label = browser
        try:
            site = find_site(title, browser_window_titles(exe), artist)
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


async def read_thumb(props):
    """Cover bytes, or None when the app has no art (yet)."""
    if not props.thumbnail:
        return None
    stream = await props.thumbnail.open_read_async()
    try:
        size = stream.size
        if not size:
            return None
        buf = Buffer(size)
        await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
        return bytes(buf)
    finally:
        stream.close()


def write(line: str):
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(line)
    for attempt in range(5):  # Rainmeter may have np.txt open for a moment
        try:
            os.replace(tmp, OUT)
            return
        except OSError:
            if attempt == 4:
                raise  # caller keeps last_text unchanged, so the next tick retries
            time.sleep(0.05)


def remove_stale_thumbs(keep):
    for f in os.listdir(DIR):
        if f.startswith("thumb") and f.endswith(".img") and f not in keep:
            try:
                os.remove(os.path.join(DIR, f))
            except OSError:
                pass  # Rainmeter may still have it open; try again next tick


async def refresh_cover(c, key, props):
    """Keep the cover file in step with the art the app is serving.

    Browsers often switch the title before the art, so a new track's first bytes can be the
    previous track's cover. Re-read the art for the first ~8 s, then every ~5 s, and write a
    new file (new name) whenever the bytes change.
    """
    c["ticks"] += 1
    if c["ticks"] > FRESH_TICKS and c["ticks"] % SLOW_EVERY:
        return
    data = await read_thumb(props)
    if not data:
        return
    digest = hashlib.sha1(data).hexdigest()
    if digest == c["digest"]:
        return
    name = thumb_name(key, c["version"] + 1)
    with open(os.path.join(DIR, name), "wb") as f:
        f.write(data)
    c.update(thumb=name, digest=digest, version=c["version"] + 1)


async def read_session(s, covers):
    st = s.get_playback_info().playback_status
    if st not in (Status.PLAYING, Status.PAUSED):
        return None
    p = await s.try_get_media_properties_async()
    if not (p and p.title):
        return None
    app = s.source_app_user_model_id
    key = (app, p.title, p.artist)
    c = covers.setdefault(key, {"thumb": "", "digest": "", "version": 0, "ticks": 0})
    try:
        await refresh_cover(c, key, p)
    except Exception:
        pass  # no art this tick; keep the last good cover
    return key, {"status": "playing" if st == Status.PLAYING else "paused",
                 "source": label(app, p.title, p.artist), "title": p.title,
                 "artist": p.artist, "thumb": c["thumb"]}


async def main():
    mgr = await Manager.request_async()
    covers = {}  # track key -> {"thumb", "digest", "version", "ticks"}
    ticks, last_text = 0, None
    while True:
        entries, seen, complete = [], set(), True
        try:
            sessions = list(mgr.get_sessions())
        except Exception:
            sessions, complete = [], False
        for s in sessions:
            try:  # one session failing (e.g. it just closed) must not drop the others
                got = await read_session(s, covers)
            except Exception:
                complete = False
                continue
            if got:
                seen.add(got[0])
                entries.append(got[1])
        if complete:  # only forget covers when every session was read this tick
            covers = {k: v for k, v in covers.items() if k in seen}
        text = build(entries)
        if text != last_text:  # only touch the file when something changed
            try:
                write(text)
                last_text = text
            except OSError:
                pass  # retried next tick
        if complete:
            remove_stale_thumbs({v["thumb"] for v in covers.values() if v["thumb"]})
        if ONCE:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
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
