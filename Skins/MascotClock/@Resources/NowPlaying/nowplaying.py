"""Now-playing bridge for the MascotClock Rainmeter skin.

Reads every Windows media session (Spotify, YouTube/Twitch/... in a browser, etc.) and writes
np.txt (format in npdata.py) plus a cover per track. It also runs playback commands the skin
drops into cmd.ini (click a cover = play/pause, scroll = next/previous).

Started hidden (pythonw) by NowPlaying.ini; exits when Rainmeter closes; single instance.
On first run it installs its own Python packages (requirements.txt) and shows progress on the
card. Run with --once to print one reading.
"""
import asyncio, ctypes, datetime, hashlib, importlib, os, site, subprocess, sys, time

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)
from npdata import DEFAULT_TINT, beat, build, message, thumb_name  # noqa: E402

OUT = os.path.join(DIR, "np.txt")
CMD = os.path.join(DIR, "cmd.ini")
LOG = os.path.join(DIR, "bridge.log")
REQ = os.path.join(DIR, "requirements.txt")
ONCE = "--once" in sys.argv
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

TICK = 0.1          # command check interval (s)
POLL = 0.5          # media-session read interval (s)
HEARTBEAT = 2.0     # rewrite np.txt at least this often so the skin knows we're alive
PIN_SECONDS = 60    # a track paused from the card stays visible this long
PIN_GRACE = 3       # ...and its pin isn't dropped by the app still saying "playing" this soon
FRESH_TICKS = 16    # re-read a new track's art every poll for its first ~8 s
SLOW_EVERY = 10     # ...then every ~5 s, in case the art arrives late or changes


def log(msg: str):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}\n")
    except OSError:
        pass


def write(text: str):
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    for attempt in range(5):  # Rainmeter may have np.txt open for a moment
        try:
            os.replace(tmp, OUT)
            return
        except OSError:
            if attempt == 4:
                raise  # caller keeps its last state, so the next tick retries
            time.sleep(0.05)


def say(status, title, artist):
    """Show a setup/error message on the card (heartbeat included)."""
    try:
        write(message(status, "NOW PLAYING", title, artist, beat()))
    except OSError:
        pass


# --------------------------------------------------------------------------- first-run setup

def _deps_ok() -> bool:
    try:
        importlib.invalidate_caches()
        import winrt.windows.media.control  # noqa: F401
        import winrt.windows.storage.streams  # noqa: F401
        import PIL  # noqa: F401
        return True
    except ImportError:
        return False


def ensure_dependencies() -> bool:
    """Install requirements.txt with this Python if anything is missing.

    Keeps the card informed (and the heartbeat alive) while pip runs. On failure the card
    says so and points at bridge.log, which has pip's output and the manual command.
    """
    if _deps_ok():
        return True
    exe = sys.executable
    console = os.path.join(os.path.dirname(exe), "python.exe")
    if os.path.basename(exe).lower() == "pythonw.exe" and os.path.exists(console):
        exe = console  # pip behaves better under the console interpreter (still windowless)
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    cmd = [exe, "-m", "pip", "install", "--disable-pip-version-check", "-r", REQ]
    if not in_venv:
        cmd.append("--user")
    log("missing packages, running: " + " ".join(cmd))
    pip_log = os.path.join(DIR, "pip.log")
    try:
        # pip's output goes to a file: an unread pipe fills up (~4 KB) and would freeze pip
        with open(pip_log, "w", encoding="utf-8") as out_file:
            proc = subprocess.Popen(cmd, stdout=out_file, stderr=subprocess.STDOUT,
                                    creationflags=NO_WINDOW)
            started = time.time()
            while proc.poll() is None:
                say("setup", "Setting up media support...", "One-time install, about a minute")
                if time.time() - started > 600:
                    proc.kill()
                    log("pip timed out after 10 minutes")
                    return False
                time.sleep(1)
    except OSError as e:
        log(f"could not start pip: {e}")
        return False
    try:
        out = open(pip_log, encoding="utf-8", errors="replace").read()
        os.remove(pip_log)
    except OSError:
        out = ""
    log(f"pip exited {proc.returncode}\n{out}")
    if proc.returncode != 0:
        return False
    if not in_venv:
        site.addsitedir(site.getusersitepackages())  # a fresh --user site isn't on sys.path yet
    return _deps_ok()


def hold_error() -> bool:
    """Keep the error on the card (with a heartbeat) and retry setup every 5 minutes, in case
    the failure was temporary (no internet). True once setup succeeds; False when Rainmeter closes."""
    log("setup failed; fix: " + f'"{sys.executable}" -m pip install -r "{REQ}"')
    next_retry, watch = time.time() + 300, RainmeterWatch()
    while True:
        say("error", "Media setup failed - see bridge.log", "@Resources\\NowPlaying\\bridge.log")
        if watch.gone():
            return False
        if time.time() >= next_retry:
            if ensure_dependencies():
                return True
            next_retry = time.time() + 300
        time.sleep(HEARTBEAT)


def rainmeter_running() -> bool:
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Rainmeter.exe", "/NH"],
                           capture_output=True, text=True, creationflags=NO_WINDOW)
        return "Rainmeter.exe" in r.stdout
    except Exception:
        return True  # can't tell -> keep running


class RainmeterWatch:
    """Tells the bridge when Rainmeter has closed.

    Rainmeter starts the bridge (RunCommand), so the parent process is Rainmeter: hold a handle to
    it and notice its exit within one tick. That matters for the Standalone package, whose
    pythonw.exe and DLLs are locked while the bridge runs, so an installer replacing the skin
    must find them free right after Rainmeter closes. Started any other way (by hand), fall back to
    checking for Rainmeter every 10 s.
    """

    def __init__(self):
        self.handle, self.next_check = None, 0.0
        try:
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.OpenProcess.restype = ctypes.c_void_p
            k32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
            k32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_wchar_p,
                                                      ctypes.POINTER(ctypes.c_ulong)]
            k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            SYNCHRONIZE, QUERY_LIMITED = 0x00100000, 0x1000
            h = k32.OpenProcess(SYNCHRONIZE | QUERY_LIMITED, False, os.getppid())
            if h:
                buf, size = ctypes.create_unicode_buffer(1024), ctypes.c_ulong(1024)
                if (k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
                        and buf.value.lower().endswith("\\rainmeter.exe")):
                    self.handle, self.k32 = h, k32
        except Exception:
            self.handle = None

    def gone(self) -> bool:
        if self.handle:
            return self.k32.WaitForSingleObject(self.handle, 0) == 0  # WAIT_OBJECT_0: it exited
        if time.time() < self.next_check:
            return False
        self.next_check = time.time() + 10
        return not rainmeter_running()


# --------------------------------------------------------------------------- media sessions

def label(app_id: str, title: str = "", artist: str = "") -> str:
    from sites import browser_for, browser_window_titles, find_site
    a = (app_id or "").lower()
    if "spotify" in a:
        return "SPOTIFY"
    browser = browser_for(app_id)
    if browser:
        exe, browser_label = browser
        try:
            site_label = find_site(title, browser_window_titles(exe), artist)
        except Exception:
            site_label = None
        # the site is only readable when the playing tab is the visible one
        return site_label or browser_label
    app = a.split("!")[0].split("_")[0]      # "microsoft.zunemusic_8wek..." -> "microsoft.zunemusic"
    if app.endswith(".exe"):
        app = app[:-4]                         # "vlc.exe" -> "vlc"
    name = app.split(".")[-1]                  # "microsoft.zunemusic" -> "zunemusic"
    if name.startswith("zune"):
        return "MEDIA PLAYER"
    return (name or "MEDIA").upper()


EMPTY_COMMAND = "[Command]\r\nDo=\r\n"


_TASKS = set()


def reset_commands():
    """(Re)create cmd.ini with no pending command, atomically (temp file + rename) so Rainmeter
    never sees it empty. UTF-16 with BOM, which Rainmeter keeps when it writes into the file."""
    tmp = CMD + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-16", newline="") as f:
            f.write(EMPTY_COMMAND)
        os.replace(tmp, CMD)
    except OSError:
        pass


def clear_command(seen: bytes):
    """Clear Do= only if cmd.ini still holds the command just read. If Rainmeter wrote a new one
    meanwhile (fast scrolling), leave it for the next tick instead of losing it."""
    try:
        if open(CMD, "rb").read() == seen:
            reset_commands()
    except OSError:
        reset_commands()


def parse_command(raw: bytes) -> str:
    """The Do= value from cmd.ini bytes (UTF-16 or UTF-8), or ""."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or (len(raw) > 1 and raw[1:2] == b"\x00"):
        text = raw.decode("utf-16", "replace")
    else:
        text = raw.decode("utf-8", "replace")
    for line in text.splitlines():
        if line.strip().lower().startswith("do="):
            return line.split("=", 1)[1].strip().strip('"')
    return ""


RETIRE_AFTER = 5.0  # an unused cover is deleted only after this long: the skin reads np.txt every
                    # 300 ms and may still be drawing the previous track's cover for a moment
_unused_since = {}


def remove_stale_thumbs(keep):
    now = time.time()
    for f in os.listdir(DIR):
        if not (f.startswith("thumb") and f.endswith(".img")):
            continue
        if f in keep:
            _unused_since.pop(f, None)
            continue
        if now - _unused_since.setdefault(f, now) < RETIRE_AFTER:
            continue
        try:
            os.remove(os.path.join(DIR, f))
            _unused_since.pop(f, None)
        except OSError:
            pass  # Rainmeter may still have it open; try again next poll


class Bridge:
    def __init__(self, mgr, Status, Buffer, InputStreamOptions):
        self.mgr, self.Status = mgr, Status
        self.Buffer, self.ISO = Buffer, InputStreamOptions
        self.covers = {}      # track key -> {"thumb", "digest", "version", "ticks", "tint"}
        self.pinned = {}      # track key -> time it was paused from the card
        self.shown = []       # keys in slot order, as last written
        self.last_text, self.last_write = None, 0.0

    async def read_thumb(self, props):
        """Cover bytes, or None when the app has no art (yet)."""
        if not props.thumbnail:
            return None
        stream = await props.thumbnail.open_read_async()
        try:
            size = stream.size
            if not size:
                return None
            buf = self.Buffer(size)
            await stream.read_async(buf, size, self.ISO.READ_AHEAD)
            return bytes(buf)
        finally:
            stream.close()

    async def refresh_cover(self, c, key, props):
        """Keep the cover file in step with the art the app is serving.

        Browsers often switch the title before the art, so a new track's first bytes can be
        the previous track's cover. Re-read the art for the first ~8 s, then every ~5 s, and
        write a new file (new name) whenever the bytes change.
        """
        from tint import tint_from_image_bytes
        c["ticks"] += 1
        if c["ticks"] > FRESH_TICKS and c["ticks"] % SLOW_EVERY:
            return
        data = await self.read_thumb(props)
        if not data:
            return
        digest = hashlib.sha1(data).hexdigest()
        if digest == c["digest"]:
            return
        name = thumb_name(key, c["version"] + 1)
        with open(os.path.join(DIR, name), "wb") as f:
            f.write(data)
        c.update(thumb=name, digest=digest, version=c["version"] + 1,
                 tint=tint_from_image_bytes(data))

    def timeline(self, s, playing):
        """(pos, dur) in seconds, advanced to now while playing; (0, 0) without a timeline."""
        try:
            tl = s.get_timeline_properties()
            dur = (tl.end_time - tl.start_time).total_seconds()
            pos = (tl.position - tl.start_time).total_seconds()
            updated = tl.last_updated_time
            if playing and updated and updated.year > 2000:
                if updated.tzinfo is None:  # some binding versions hand back a naive UTC time
                    updated = updated.replace(tzinfo=datetime.timezone.utc)
                now = datetime.datetime.now(datetime.timezone.utc)
                pos += max(0.0, (now - updated).total_seconds())
            return pos, dur
        except Exception as e:
            if not getattr(self, "_timeline_logged", False):
                self._timeline_logged = True
                log(f"no timeline for a session (progress bar hidden): {e!r}")
            return 0, 0

    async def read_session(self, s):
        st = s.get_playback_info().playback_status
        if st not in (self.Status.PLAYING, self.Status.PAUSED):
            return None
        p = await s.try_get_media_properties_async()
        if not (p and p.title):
            return None
        app = s.source_app_user_model_id
        key = (app, p.title, p.artist)
        c = self.covers.setdefault(key, {"thumb": "", "digest": "", "version": 0, "ticks": 0,
                                         "tint": DEFAULT_TINT})
        try:
            await self.refresh_cover(c, key, p)
        except Exception:
            pass  # no art this poll; keep the last good cover
        playing = st == self.Status.PLAYING
        # apps keep reporting "playing" for a moment after a pause, so a fresh pin survives that;
        # once the track really plays again, the pin is dropped
        if playing and time.time() - self.pinned.get(key, 0) > PIN_GRACE:
            self.pinned.pop(key, None)
        pos, dur = self.timeline(s, playing)
        pinned = not playing and time.time() - self.pinned.get(key, 0) < PIN_SECONDS
        return key, {"key": key, "status": "playing" if playing else "paused",
                     "source": label(app, p.title, p.artist), "title": p.title,
                     "artist": p.artist, "thumb": c["thumb"], "pos": pos, "dur": dur,
                     "pinned": pinned}

    async def poll(self):
        entries, seen, complete = [], set(), True
        try:
            sessions = list(self.mgr.get_sessions())
        except Exception:
            sessions, complete = [], False
        for s in sessions:
            try:  # one session failing (e.g. it just closed) must not drop the others
                got = await self.read_session(s)
            except Exception:
                complete = False
                continue
            if got:
                seen.add(got[0])
                entries.append(got[1])
        if complete:  # only forget covers when every session was read this poll
            self.covers = {k: v for k, v in self.covers.items() if k in seen}
            self.pinned = {k: t for k, t in self.pinned.items() if k in seen}
        shown_now = [e for e in entries if e["status"] == "playing" or e["pinned"]] or entries[:1]
        tint = self.covers.get(shown_now[0]["key"], {}).get("tint", DEFAULT_TINT) if shown_now else DEFAULT_TINT
        text, shown = build(entries, beat(), tint)
        stale = time.time() - self.last_write >= HEARTBEAT
        if not ONCE and (text != self.last_text or stale):  # --once only prints; never races the live file
            try:
                write(text)
                self.last_text, self.last_write = text, time.time()
                self.shown = [e["key"] for e in shown]
            except OSError:
                pass  # retried next poll
        if complete:
            remove_stale_thumbs({v["thumb"] for v in self.covers.values() if v["thumb"]})
        return text

    async def verify(self, s, key, action, before, ok):
        """Log when an app accepts a command but doesn't act on it (seen with YouTube in Chrome
        when an extension takes over its media controls). The card re-syncs on its own."""
        await asyncio.sleep(2)
        try:
            p = await s.try_get_media_properties_async()
            after = (s.get_playback_info().playback_status, p.title)
        except Exception:
            return
        changed = after[0] != before[0] if action == "toggle" else after[1] != before[1]
        if not changed:
            self.pinned.pop(key, None)  # nothing was paused, so don't hold a column for it
            log(f"{key[0]} {'accepted' if ok else 'refused'} '{action}' for {key[1]!r} but nothing "
                "changed. The app (or a browser extension controlling its media keys) ignored it; "
                "Windows' own media flyout will behave the same.")

    async def command(self) -> bool:
        """Run a command the skin wrote into cmd.ini ("Do=<slot> <toggle|next|previous>").

        Rainmeter's !WriteKeyValue only updates files that already exist, so the bridge keeps
        cmd.ini around (see reset_commands) and clears Do= after running a command.
        """
        try:
            raw = open(CMD, "rb").read()
        except OSError:
            reset_commands()
            return False
        do = parse_command(raw)
        if not do:
            return False
        clear_command(raw)
        try:
            return await self.run_command(do)
        except Exception as e:  # never let one bad command end the bridge
            log(f"command {do!r} failed: {e!r}")
            return False

    async def run_command(self, do: str) -> bool:
        parts = do.split()
        if len(parts) != 2 or not parts[0].isdigit():
            return False
        slot, action = int(parts[0]), parts[1].lower()
        if action not in ("toggle", "next", "previous") or not 1 <= slot <= len(self.shown):
            return False
        key = self.shown[slot - 1]
        for s in list(self.mgr.get_sessions()):
            try:
                p = await s.try_get_media_properties_async()
                if (s.source_app_user_model_id, p.title, p.artist) != key:
                    continue
                before = (s.get_playback_info().playback_status, p.title)
            except Exception:
                continue  # a session that just closed must not hide the one we want
            if action == "toggle":
                if before[0] == self.Status.PLAYING:
                    self.pinned[key] = time.time()  # keep its column so it can be resumed
                ok = await s.try_toggle_play_pause_async()
            elif action == "next":
                ok = await s.try_skip_next_async()
            else:
                ok = await s.try_skip_previous_async()
            task = asyncio.ensure_future(self.verify(s, key, action, before, ok))
            _TASKS.add(task)  # the loop only holds tasks weakly; keep it until it's done
            task.add_done_callback(_TASKS.discard)
            return True
        return False


async def run():
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
    )
    from winrt.windows.storage.streams import Buffer, InputStreamOptions
    b = Bridge(await Manager.request_async(), Status, Buffer, InputStreamOptions)
    if not ONCE:
        reset_commands()  # drop anything left from a previous run; the file must exist
    text = await b.poll()
    if ONCE:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        print(text, end="")
        return
    next_poll, watch = time.time() + POLL, RainmeterWatch()
    while True:
        if watch.gone():  # checked every tick: exit right after Rainmeter closes
            return
        if await b.command():
            await asyncio.sleep(0.15)  # let the app apply it, then show the new state now
            next_poll = 0
        if time.time() >= next_poll:
            await b.poll()
            next_poll = time.time() + POLL
        await asyncio.sleep(TICK)


if __name__ == "__main__":
    if not ONCE:
        # single instance: keep the handle alive for the life of the process
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        _mutex = kernel32.CreateMutexW(None, False, "MascotClockNowPlaying")
        if not _mutex or ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            sys.exit(0)
    if not ensure_dependencies():
        if ONCE:
            sys.exit("missing packages; see bridge.log")
        if not hold_error():  # retries setup every 5 minutes while the error is shown
            sys.exit(1)
    try:
        asyncio.run(run())
    except Exception as e:
        log(f"bridge crashed: {e!r}")
        raise
