"""Pure helpers that turn media sessions into np.txt (no Windows APIs, so they're testable anywhere).

np.txt layout, always exactly SLOTS + 1 lines so the skin's regex never changes:

    <count>|
    status|SOURCE|title|artist|thumbfile|      <- slot 1 (only playing sessions; a lone paused one if none play)
    status|SOURCE|title|artist|thumbfile|      <- slot 2, or "|||||" when empty
    status|SOURCE|title|artist|thumbfile|      <- slot 3, or "|||||" when empty
"""
import hashlib

SLOTS = 3
EMPTY = "|||||"


def clean(s) -> str:
    """One line, no field separators."""
    return " ".join(str(s or "").replace("|", " ").split())


def thumb_name(key, version: int = 0) -> str:
    """Per-track cover file name. A new track, or new art for the same track (version), gets a
    new name, which busts Rainmeter's image cache."""
    digest = hashlib.sha1("\x1f".join(map(str, key)).encode("utf-8")).hexdigest()[:10]
    return f"thumb_{digest}_{version}.img"


def order(entries):
    """What to show: every session that is actually playing (max SLOTS), so the card only
    splits into columns when several things play at once. When nothing plays, the first
    paused session is shown alone, dimmed."""
    playing = [e for e in entries if e["status"] == "playing"]
    if playing:
        return playing[:SLOTS]
    return [e for e in entries if e["status"] != "playing"][:1]


def build(entries) -> str:
    """entries: dicts with status, source, title, artist, thumb."""
    shown = order(entries)
    lines = [f"{len(shown)}|"]
    for e in shown:
        lines.append("|".join([e["status"], clean(e["source"]), clean(e["title"]),
                               clean(e["artist"]), e.get("thumb") or ""]) + "|")
    lines += [EMPTY] * (SLOTS - len(shown))
    return "\n".join(lines) + "\n"
