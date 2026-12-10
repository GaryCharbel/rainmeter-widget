"""Pure helpers that turn media sessions into np.txt (no Windows APIs, so they're testable anywhere).

np.txt layout, always exactly SLOTS + 1 lines so the skins' regexes never change:

    count|beat|tintLow|tintHigh|
    status|SOURCE|title|artist|thumbfile|pos|dur|time|     <- slot 1
    status|SOURCE|title|artist|thumbfile|pos|dur|time|     <- slot 2, or EMPTY
    status|SOURCE|title|artist|thumbfile|pos|dur|time|     <- slot 3, or EMPTY

beat      heartbeat: local seconds since 1601-01-01, the scale of a Rainmeter Time measure's
          value, so the skin can hide the card when the bridge has stopped
tint*     "R,G,B" taken from slot 1's cover, used by the visualizer (default violet)
pos/dur   seconds into the track (one decimal, so the skin can glide the bar) / track length
          in whole seconds (dur 0 = no timeline, e.g. a live stream)
time      "1:23 / 3:45", or "" without a timeline
"""
import datetime
import hashlib

SLOTS = 3
FIELDS = 8
EMPTY = "|" * FIELDS
DEFAULT_TINT = ("143,123,224", "187,170,245")  # violet, lavender
_EPOCH_1601 = datetime.datetime(1601, 1, 1)


def clean(s) -> str:
    """One line, no field separators."""
    return " ".join(str(s or "").replace("|", " ").split())


def beat(now=None) -> int:
    """Local time as whole seconds since 1601-01-01, the scale of a Rainmeter Time measure."""
    now = now or datetime.datetime.now()
    return int((now - _EPOCH_1601).total_seconds())


def clock(seconds) -> str:
    """3725 -> "1:02:05", 225 -> "3:45"."""
    s = max(0, int(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def progress(pos, dur):
    """(pos "12.3", dur, time text); no timeline -> ("0", 0, "")."""
    if not dur or dur <= 0:
        return "0", 0, ""
    pos = min(max(0.0, float(pos)), float(int(dur)))
    return f"{pos:.1f}", int(dur), f"{clock(pos)} / {clock(dur)}"


def thumb_name(key, version: int = 0) -> str:
    """Per-track cover file name. A new track, or new art for the same track (version), gets a
    new name, which busts Rainmeter's image cache."""
    digest = hashlib.sha1("\x1f".join(map(str, key)).encode("utf-8")).hexdigest()[:10]
    return f"thumb_{digest}_{version}.img"


def order(entries):
    """What to show.

    Every session that is playing, plus any the user paused from the card a moment ago
    ("pinned", so its column doesn't vanish and it can be resumed), in session order, max
    SLOTS. The card only splits into columns when several of those exist. When none do,
    the first paused session is shown alone, dimmed.
    """
    active = [e for e in entries if e["status"] == "playing" or e.get("pinned")]
    if active:
        return active[:SLOTS]
    return [e for e in entries if e["status"] != "playing"][:1]


def _line(e) -> str:
    pos, dur, text = progress(e.get("pos", 0), e.get("dur", 0))
    return "|".join([e["status"], clean(e["source"]), clean(e["title"]), clean(e["artist"]),
                     e.get("thumb") or "", str(pos), str(dur), text]) + "|"


def build(entries, now_beat: int = 0, tint=DEFAULT_TINT):
    """(np.txt text, shown entries). entries: dicts with status, source, title, artist, thumb,
    and optionally pos, dur, pinned, key."""
    shown = order(entries)
    lines = [f"{len(shown)}|{now_beat}|{tint[0]}|{tint[1]}|"] + [_line(e) for e in shown]
    lines += [EMPTY] * (SLOTS - len(shown))
    return "\n".join(lines) + "\n", shown


def message(status: str, source: str, title: str, artist: str, now_beat: int = 0) -> str:
    """A one-row card used for setup progress and errors (status "setup" or "error")."""
    text, _ = build([{"status": status, "source": source, "title": title, "artist": artist,
                      "thumb": "", "pinned": True}], now_beat)
    return text
