# MascotClock

A pixel-type desktop clock for [Rainmeter](https://www.rainmeter.net/) with a sound-reactive equalizer and a **now-playing** card that shows what your PC is playing, from Spotify, YouTube or anything else, with its cover art.

<p align="center">
  <img src="docs/img/live.gif" alt="MascotClock running: 24-hour pixel clock, now-playing card with Spotify cover art, and a pixel equalizer reacting to the music" width="630">
</p>

It was designed for a vertical 1440×2560 monitor with a dark violet wallpaper, where it sits in the empty space between the character and the glowing circle. It works on any monitor and any wallpaper.

<p align="center">
  <img src="docs/img/vertical-monitor-small.png" alt="Full vertical monitor: the widget stack floating between the mascot's armor and the magic circle" width="360">
  &nbsp;&nbsp;
  <img src="docs/img/closeup.png" alt="Close-up of the clock, the now-playing card and the equalizer" width="480">
</p>

## What it does

| Part | What you see | Refresh |
|---|---|---|
| **Clock** | `20:28:02` in chunky pixel type, 24-hour, with the seconds in red and the full date underneath | 1 s |
| **Now playing** | Cover art, the source (`SPOTIFY`, `YOUTUBE`, `TWITCH`, `NETFLIX`, …), the title and the artist. When **two or three things play at once** (say Spotify plus a YouTube video), the card splits into side-by-side columns, each with its own cover. It dims when paused and hides when nothing plays | 0.5 s |
| **Visualizer** | 40 columns of pixel blocks reacting to the PC's sound output, mirrored with the bass in the middle, peaking in red | ~30 fps |

## Install

1. Install [Rainmeter 4.5+](https://www.rainmeter.net/) (or `winget install Rainmeter.Rainmeter`).
2. Download **`MascotClock_x.y.z.rmskin`** from the [latest release](../../releases/latest) and double-click it.
   On first load the clock centers itself on your main screen and loads the other two parts under it.
3. For the now-playing card, install [Python 3.10+](https://www.python.org/downloads/) and its Windows media bindings:
   ```powershell
   pip install -r "<your Skins folder>\MascotClock\@Resources\NowPlaying\requirements.txt"
   ```
   The Skins folder is usually `Documents\Rainmeter\Skins`. Rainmeter → Manage → *Open folder* shows yours.
   If `pythonw.exe` isn't on your PATH, put its full path in `@Resources\Settings.inc` (`PythonW=`).

The widgets are **locked** so a stray click can't move them. To rearrange them, right-click any of them, choose **Unlock widgets (to move them)**, drag them, then choose **Lock widgets**. Rainmeter remembers where you leave them.

## How it works

<p align="center">
  <img src="docs/architecture.svg" alt="Architecture: Windows system clock, audio output and media session feed three bridges (time measures, the AudioLevel FFT plugin, the nowplaying.py bridge) which drive Clock.ini, Visualizer.ini and NowPlaying.ini" width="100%">
</p>

The suite is three independent Rainmeter skins that share one `@Resources` folder. Each skin has its own update rate: the clock ticks once a second, while the visualizer redraws about 30 times a second without making the clock redraw too.

### Now playing: getting data out of Windows

Windows already knows what's playing. That data powers the media flyout that appears when you press a volume key: the **Global System Media Transport Controls** (GSMTC) session API. Rainmeter can't read WinRT APIs on its own, so a small bridge does it:

```mermaid
sequenceDiagram
    participant R as NowPlaying.ini
    participant P as nowplaying.py (pythonw, hidden)
    participant W as Windows media session
    R->>P: RunCommand on load (single instance via mutex)
    loop every 0.5 s
        P->>W: get every session
        W-->>P: app id, status, title, artist, thumbnail stream
        P->>P: new track? save its cover as thumb_<hash>.img
        P->>P: keep the playing ones (max 3), or one paused if nothing plays
        P->>R: if anything changed, atomically replace np.txt
        R->>R: WebParser (file://) → regex → 3 slots → 1 row or 2-3 columns
    end
    Note over P: exits on its own when Rainmeter closes
```

Details that matter:
- **Each track gets its own cover file** (`thumb_<hash>_<n>.img`), because Rainmeter caches images by path, and every cover meter re-reads its file name on each update. A new track's cover shows within about a second.
- **Covers are re-checked:** browsers often switch the title before the art, so for a new track's first ~8 seconds (then every ~5 s) the bridge re-reads the art and writes a new file whenever the bytes change. A wrong first cover corrects itself.
- **Covers of tracks that stopped are deleted**, but only after a tick where every session was read cleanly. One failing session doesn't drop the others.
- **`np.txt` always has 4 lines**: a count line, then 3 slots (empty ones are `|||||`), so the skin's regex never changes shape. The format lives in `npdata.py`, with tests.
- **Columns only when several things play:** one playing item, or a paused one, keeps the full-width row under the time.
- **`np.txt` is written to a temp file and then renamed over the old one**, so the skin never reads a half-written line. If Rainmeter has the file open at that moment, the rename is retried, and if it still fails the next tick tries again.
- **A cover that arrives late is retried** for about 10 seconds, because apps often publish the title before the art.
- **Source detection:** the session's app id names the program. Spotify and desktop apps report themselves. Browsers only say *which browser* is playing, so the bridge (`sites.py`) finds the browser window whose title contains the playing media's title (or its artist, which is the channel name on Twitch), e.g. `Lofi beats - YouTube - Google Chrome`, cuts the media title out, and reads the site from what's left. YouTube, YouTube Music, Twitch, SoundCloud, Spotify Web, Deezer, Apple Music and Kick are recognized that way. Netflix, Prime Video and Disney+ tabs don't show the show's name, so they're recognized when exactly one browser tab is such a player page. A window title only shows the active tab, so when the media plays in a background tab the label falls back to the browser name (`CHROME`, `EDGE`, `FIREFOX`) instead of guessing. Because the media title is cut out first, a video called "My YouTube setup" playing on Twitch still reads `TWITCH`, and titles under 3 characters never match.
- **Why Python and not PowerShell?** Windows PowerShell 5.1 can read the track title through WinRT, but it can't project the thumbnail stream's interfaces, so the cover always came back empty. The Python `winrt` bindings handle it cleanly.

### Visualizer: sound → pixel blocks

Rainmeter's built-in **AudioLevel** plugin captures the default output device and runs an FFT (2048 samples, 40 Hz to 14 kHz) into 20 bands. Each band drives two mirrored columns of 8 blocks: a block lights up when `band × 8 > row + 0.15` (the small margin keeps the bottom row from flickering when the sound is nearly silent). Blocks are fully transparent at rest, so nothing shows when the PC is silent. The lower rows are violet, the next ones lavender, and the top row red.

`Visualizer.ini` is about 1,000 lines of repeated shapes, so it's **generated**: edit `tools/gen_visualizer.py` and regenerate. `NowPlaying.ini` (3 identical slots) is generated the same way by `tools/gen_nowplaying.py`. CI fails if either drifts from its generator.

### Design decisions

- **The type comes from the art.** The wallpaper's strongest graphic element was a chunky pixel "2026". The clock uses the same idea: [Silkscreen](https://github.com/googlefonts/silkscreen), sized on its pixel grid so the edges stay crisp.
- **One accent color.** Everything is violet and lavender except the red of the mascot's eyes, which marks what changes: the seconds, the source label and the peak blocks.
- **No box.** The parts float on the wallpaper. Instead of a panel, a 1px shadow keeps the text readable on bright spots.
- Earlier versions (thin system font, gradient digits, a glowing oval, rounded bars) were dropped after a design review. The [first release notes](docs/release-notes/v1.0.0.md) list them.

## Configure

| Setting | Where |
|---|---|
| Python path for the bridge | `@Resources\Settings.inc` → `PythonW` (kept when you reinstall or upgrade) |
| Lock or unlock dragging | Right-click a widget → **Lock widgets** / **Unlock widgets**, or `@Resources\Settings.inc` → `Locked` (1 = locked, kept on upgrade) |
| Re-run first-time placement | `@Resources\Settings.inc` → `FirstRun=1`, then refresh the clock |
| Colors, font | `[Variables]` at the top of each `.ini` |
| Visualizer size, bands, blocks, colors | `tools/gen_visualizer.py` (then regenerate) |

## Project layout

```
Skins/MascotClock/
├── Clock.ini                  # clock + first-run bootstrap
├── NowPlaying/NowPlaying.ini  # GENERATED by tools/gen_nowplaying.py (3 session slots)
├── Visualizer/Visualizer.ini  # GENERATED by tools/gen_visualizer.py
└── @Resources/
    ├── Settings.inc           # shared settings
    ├── Lock.inc               # lock/unlock menu + Locked setting, shared by all skins
    ├── Fonts/                 # Silkscreen (SIL OFL 1.1)
    └── NowPlaying/            # nowplaying.py bridge, sites.py, npdata.py, blank.png, requirements.txt
tools/
├── gen_visualizer.py          # builds Visualizer.ini
├── gen_nowplaying.py          # builds NowPlaying.ini
├── test_sites.py              # tests for browser site detection
├── test_npdata.py             # tests for the np.txt format
└── build_rmskin.py            # builds dist/MascotClock_<ver>.rmskin
packaging/RMSKIN.ini           # installer manifest
.github/workflows/             # check (PRs) + release (tags)
```

## Build & release

```powershell
python tools/build_rmskin.py 1.0.0     # → dist/MascotClock_1.0.0.rmskin
```

An `.rmskin` is a zip followed by a 16-byte footer: the zip length as a little-endian uint64, then `\0RMSKIN\0`. Releases are automated. Pushing a tag like `v1.1.0` runs `.github/workflows/release.yml`, which builds the package and publishes a GitHub release with it attached, using `docs/release-notes/<tag>.md` as the notes.

## Contributing

`main` is protected: no direct pushes, and changes land only through pull requests that the maintainer reviews and merges. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Code under the [MIT License](LICENSE). The Silkscreen font is under the SIL Open Font License 1.1 (`Skins/MascotClock/@Resources/Fonts/OFL.txt`).
