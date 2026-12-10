# MascotClock

[![Latest release](https://img.shields.io/github/v/release/GaryCharbel/rainmeter-widget?label=download&color=8F7BE0)](https://github.com/GaryCharbel/rainmeter-widget/releases/latest)
[![check](https://github.com/GaryCharbel/rainmeter-widget/actions/workflows/check.yml/badge.svg)](https://github.com/GaryCharbel/rainmeter-widget/actions/workflows/check.yml)
[![Rainmeter 4.5+](https://img.shields.io/badge/Rainmeter-4.5%2B-2A1B4D)](https://www.rainmeter.net/)
[![License: MIT](https://img.shields.io/badge/license-MIT-BBAAF5)](LICENSE)

A pixel-type desktop clock for [Rainmeter](https://www.rainmeter.net/) with a **now-playing** card that shows what your PC is playing (Spotify, YouTube, Twitch or anything else) with its cover, a progress bar and **play / pause / skip buttons**, plus a sound-reactive equalizer tinted by the album art.

<p align="center">
  <img src="docs/img/live.gif" alt="MascotClock running: 24-hour pixel clock with red seconds, a now-playing card with cover art, progress bar and previous / pause / next buttons, and a cover-tinted pixel equalizer reacting to the audio" width="660">
</p>

<p align="center"><b><a href="https://github.com/GaryCharbel/rainmeter-widget/releases/latest">⬇ Download the latest .rmskin</a></b> · double-click to install · <a href="#install">install guide</a></p>

It was designed for a vertical 1440×2560 monitor with a dark violet wallpaper, where it sits in the empty space between the character and the glowing circle. It works on any monitor and any wallpaper.

<p align="center">
  <img src="docs/img/vertical-monitor-small.png" alt="Full vertical monitor: the widget stack floating between the mascot's armor and the magic circle" width="360">
  &nbsp;&nbsp;
  <img src="docs/img/closeup.png" alt="Close-up: the pixel clock, a YouTube now-playing card with buttons and progress, and the cover-tinted equalizer" width="480">
</p>

<p align="center">
  <img src="docs/img/card-controls.png" alt="Two things playing at once: a Twitch stream and a Spotify track side by side, each with its cover, progress bar and previous / pause / next buttons" width="720">
  <br>
  <img src="docs/img/settings-panel.png" alt="The settings panel: pixel switches for lock, 24-hour clock, now playing, visualizer and cover tint, plus re-center and edit-file buttons, each with an ! info badge" width="300">
</p>

## What's new

- **v1.4.0**: automatic releases; Lite and Standalone packages; SHA-256 checksums. [Changelog](CHANGELOG.md).
- **v1.3.1**: fixes the 24-hour clock showing small, lavender digits in v1.3.0, and adds a regression test for it. [Notes](docs/release-notes/v1.3.1.md).
- **v1.3.0**: playback buttons, progress bar, cover-tinted visualizer, settings panel, 12-hour clock, one-click setup, stale-track hiding. [Full notes](docs/release-notes/v1.3.0.md).

All versions: [Releases](https://github.com/GaryCharbel/rainmeter-widget/releases).

## What it does

| Part | What you see | Refresh |
|---|---|---|
| **Clock** | `20:28:02` in chunky pixel type, 24-hour or 12-hour (`8:28:02 PM`), with the seconds in red and the full date underneath | 1 s |
| **Now playing** | Cover art, the source (`SPOTIFY`, `YOUTUBE`, `TWITCH`, `NETFLIX`, …), the title, the artist and a progress bar with the time. **Previous / play-pause / next buttons** on every card (clicking the cover toggles play, scrolling over it skips). When **two or three things play at once** (say Spotify plus a YouTube video), the card splits into side-by-side columns, each with its own cover and buttons. It dims when paused and hides when nothing plays | 0.1–0.5 s |
| **Visualizer** | 40 columns of pixel blocks reacting to the PC's sound output, mirrored with the bass in the middle, **tinted with the colour of the current cover**, peaking in red | ~30 fps |
| **Settings panel** | Switches for everything: lock, 12/24-hour, which widgets show, cover tint, re-center. Right-click any widget → **Settings...**, or double-click the clock | on demand |

## Install

1. Install [Rainmeter 4.5+](https://www.rainmeter.net/) (or `winget install Rainmeter.Rainmeter`).
2. From the [latest release](../../releases/latest), download **one** package and double-click it:

   | Package | What you get | You also need |
   |---|---|---|
   | `MascotClock_x.y.z.rmskin` | Everything: clock, now playing with buttons, visualizer | Python 3.10+ (step 3) |
   | `MascotClock_Standalone_x.y.z.rmskin` | Everything, with Python bundled (~19 MB) | Nothing else |
   | `MascotClock_Lite_x.y.z.rmskin` | Clock and visualizer only | Nothing else |

   On first load the clock centers itself on your main screen and loads the other parts under it. All three install to the same skin, so switching later is just installing another one; your settings are kept. Each release has a `SHA256SUMS.txt`; check a download with `Get-FileHash <file> -Algorithm SHA256`.
3. **Regular package only:** install [Python 3.10+](https://www.python.org/downloads/) (tick *Add python.exe to PATH*).
   That's all: on first run the card shows **"Setting up media support..."** and installs its own packages (about a minute).
   If `pythonw.exe` isn't on your PATH, open **Settings... → Edit settings file** and put its full path in `PythonW=`.
   If setup fails (no internet, blocked pip), the card says so and `@Resources\NowPlaying\bridge.log` has the error and the exact command to run by hand.

The widgets are **locked** so a stray click can't move them. To rearrange them, right-click any of them → **Unlock widgets (to move them)**, drag them, then **Lock widgets in place**. Rainmeter remembers where you leave them. Every other option is in the **settings panel** (right-click → **Settings...**, or double-click the clock).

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
        W-->>P: app id, status, title, artist, timeline, thumbnail stream
        P->>P: new track? save its cover as thumb_<hash>_<n>.img, pick its tint
        P->>P: keep the playing ones (max 3), or one paused if nothing plays
        P->>R: if anything changed (or every 2 s as a heartbeat), atomically replace np.txt
        R->>R: WebParser (file://) → regex → 3 slots → 1 row or 2-3 columns
    end
    R->>P: button click writes Do=slot action into cmd.ini (checked every 0.1 s)
    P->>W: play-pause, next or previous on that session
    Note over P: First run installs its own packages. Exits when Rainmeter closes.
```

Details that matter:
- **Each track gets its own cover file** (`thumb_<hash>_<n>.img`), because Rainmeter caches images by path, and every cover meter re-reads its file name on each update. A new track's cover shows within about a second.
- **Covers are re-checked:** browsers often switch the title before the art, so for a new track's first ~8 seconds (then every ~5 s) the bridge re-reads the art and writes a new file whenever the bytes change. A wrong first cover corrects itself.
- **Covers of tracks that stopped are deleted**, but only after a tick where every session was read cleanly. One failing session doesn't drop the others.
- **`np.txt` always has 4 lines**: a header (count, heartbeat, cover tint), then 3 slots (status, source, title, artist, cover, position, length, time text), so the skin's regex never changes shape. The format lives in `npdata.py`, with tests.
- **Heartbeat:** the header carries the bridge's clock in the same units as a Rainmeter Time measure. If it's more than 6 s old the bridge has stopped, so the card hides instead of showing a track that ended long ago.
- **Buttons:** Rainmeter's `!WriteKeyValue` only updates files that already exist, so the bridge keeps `cmd.ini` around and clears `Do=` after running each command. The icon and dimming swap in the skin the instant you click; the bridge's next reading confirms it. A track you pause from the card keeps its column for 60 s so you can resume it.
- **Smooth progress:** the bridge sends the position with tenths; between readings the skin advances the bar itself every 100 ms, and freezes it when paused.
- **First run:** if the bridge's packages are missing it installs `requirements.txt` with its own Python (`--user`, or into the active venv), keeping the card and heartbeat alive meanwhile.
- **Columns only when several things play:** one playing item, or a paused one, keeps the full-width row under the time (a track paused from the card counts as playing for a minute).
- **`np.txt` is written to a temp file and then renamed over the old one**, so the skin never reads a half-written line. If Rainmeter has the file open at that moment, the rename is retried, and if it still fails the next tick tries again.
- **Source detection:** the session's app id names the program. Spotify and desktop apps report themselves. Browsers only say *which browser* is playing, so the bridge (`sites.py`) finds the browser window whose title contains the playing media's title (or its artist, which is the channel name on Twitch), e.g. `Lofi beats - YouTube - Google Chrome`, cuts the media title out, and reads the site from what's left. YouTube, YouTube Music, Twitch, SoundCloud, Spotify Web, Deezer, Apple Music and Kick are recognized that way. Netflix, Prime Video and Disney+ tabs don't show the show's name, so they're recognized when exactly one browser tab is such a player page. A window title only shows the active tab, so when the media plays in a background tab the label falls back to the browser name (`CHROME`, `EDGE`, `FIREFOX`) instead of guessing. Because the media title is cut out first, a video called "My YouTube setup" playing on Twitch still reads `TWITCH`, and titles under 3 characters never match.
- **Why Python and not PowerShell?** Windows PowerShell 5.1 can read the track title through WinRT, but it can't project the thumbnail stream's interfaces, so the cover always came back empty. The Python `winrt` bindings handle it cleanly.

### Visualizer: sound → pixel blocks

Rainmeter's built-in **AudioLevel** plugin captures the default output device and runs an FFT (2048 samples, 40 Hz to 14 kHz) into 20 bands. Each band drives two mirrored columns of 8 blocks: a block lights up when `band × 8 > row + 0.15` (the small margin keeps the bottom row from flickering when the sound is nearly silent). Blocks are fully transparent at rest, so nothing shows when the PC is silent. The lower rows take the **cover's tint** and the next ones a lighter version of it (violet and lavender when nothing plays or the setting is off); the top row stays red. The tint (`tint.py`) buckets the cover's colours by hue and scores them by pixel count × saturation, so a small vivid sunset beats a big grey sky.

`Visualizer.ini` is about 1,000 lines of repeated shapes, so it's **generated**: edit `tools/gen_visualizer.py` and regenerate. `NowPlaying.ini` (3 identical slots) and `Settings.ini` (the panel) are generated the same way. The `[Rainmeter]`-section menu keys can't come from an include, so `tools/menu_keys.py` holds them once and CI checks every skin carries them. CI fails if anything drifts from its generator.

### Design decisions

- **The type comes from the art.** The wallpaper's strongest graphic element was a chunky pixel "2026". The clock uses the same idea: [Silkscreen](https://github.com/googlefonts/silkscreen), sized on its pixel grid so the edges stay crisp.
- **One accent color.** Everything is violet and lavender except the red of the mascot's eyes, which marks what changes: the seconds, the source label and the peak blocks.
- **No box.** The parts float on the wallpaper. Instead of a panel, a 1px shadow keeps the text readable on bright spots.
- Earlier versions (thin system font, gradient digits, a glowing oval, rounded bars) were dropped after a design review. The [first release notes](docs/release-notes/v1.0.0.md) list them.

## Configure

Open the **settings panel** (right-click any widget → **Settings...**, or double-click the clock). Each row's **!** explains it.

| Setting | Panel | File (`@Resources\Settings.inc`, kept on upgrade) |
|---|---|---|
| Lock widgets (no accidental moves) | switch (also in the right-click menu) | `Locked` |
| 24-hour / 12-hour clock | switch (also in the right-click menu) | `Clock24` |
| Show the now-playing card / the visualizer | switches | `ShowNowPlaying`, `ShowVisualizer` |
| Tint the visualizer from the cover | switch | `CoverTint` |
| Re-center the widgets | RESET | `FirstRun=1` |
| Python used by the bridge | Edit settings file | `PythonW` |
| Colours, font, sizes | – | `[Variables]` in each `.ini`, or the `tools/gen_*.py` generators |

## Troubleshooting

| Problem | Fix |
|---|---|
| **The pause / next buttons don't work for a browser tab** (YouTube, Twitch…) but do for Spotify | A browser extension is taking over the page's video player, so Windows' media commands reach a player that ignores them. Windows' own media pop-up (volume keys) won't work on that tab either. Known cause: **FastStream Video Player**. Remove or disable it, or other player-replacing extensions, and reload the tab. `@Resources\NowPlaying\bridge.log` records each command an app ignored. |
| **Every browser tab ignores pause**, even without such extensions | Chrome's media routing got stuck: restart Chrome completely (`chrome://restart`). |
| **The card says "Media setup failed"** | `@Resources\NowPlaying\bridge.log` has pip's error and the exact command to run by hand (usually no internet or a blocked pip). |
| **The now-playing card never appears** | Python isn't found: install Python 3.10+ with *Add to PATH*, or set its full path in **Settings... → Edit settings file** → `PythonW`. |
| **A browser source shows `CHROME` instead of the site** | The site is read from the window title, which only shows the active tab. Bring the playing tab to the front. |

## Project layout

```
Skins/MascotClock/
├── Clock.ini                  # clock (24h/12h) + first-run bootstrap
├── NowPlaying/NowPlaying.ini  # GENERATED (3 session slots, buttons, progress)
├── Visualizer/Visualizer.ini  # GENERATED (cover-tinted blocks)
├── Settings/Settings.ini      # GENERATED (the settings panel)
└── @Resources/
    ├── Settings.inc           # shared settings (written by the panel)
    ├── Menu.inc               # measures behind the right-click menu + lock
    ├── Package.inc            # edition facts, written per package by the build
    ├── Fonts/                 # Silkscreen (SIL OFL 1.1)
    └── NowPlaying/            # nowplaying.py bridge, sites.py, npdata.py, tint.py, blank.png, requirements.txt
tools/
├── gen_visualizer.py          # builds Visualizer.ini
├── gen_nowplaying.py          # builds NowPlaying.ini
├── gen_settings.py            # builds Settings.ini
├── menu_keys.py               # the shared [Rainmeter] menu block (+ CI check)
├── test_sites.py              # tests for browser site detection
├── test_npdata.py             # tests for the np.txt format, progress, heartbeat and tint
├── test_clock.py              # tests for the clock's 24h / 12h styling patterns
├── test_packages.py           # checks the built packages and SHA256SUMS.txt
├── build_rmskin.py            # builds the full, lite and standalone .rmskin + SHA256SUMS.txt
├── lock_standalone.py         # regenerates packaging/standalone-requirements.txt
├── ci_checks.sh               # the checks CI and both release workflows run
└── publish_release.sh         # attaches the packages to a release (safe to re-run)
packaging/RMSKIN.ini           # installer manifest
packaging/standalone-requirements.txt  # exact, hashed wheels bundled in the Standalone package
release-please-config.json     # release-please settings (+ .release-please-manifest.json, version.txt)
CHANGELOG.md                   # written by release-please
.github/workflows/             # check (PRs), release-please (main), release (manual tags)
.github/ISSUE_TEMPLATE/        # bug report + feature request forms
```

## Build & release

```powershell
python tools/build_rmskin.py 1.4.0              # dist/: full, Lite, Standalone .rmskin + SHA256SUMS.txt
python tools/build_rmskin.py 1.4.0 --only lite  # just one variant
python tools/test_packages.py                   # check what was built
```

An `.rmskin` is a zip followed by a 16-byte footer: the zip length as a little-endian uint64, then `\0RMSKIN\0`. Builds are **reproducible**: zip entries get a fixed timestamp (`SOURCE_DATE_EPOCH`), so the same sources give byte-identical packages and checksums.

The **Standalone** package bundles the [embeddable Python](https://docs.python.org/3/using/windows.html#the-embeddable-package) 3.13.17. The build pins the SHA-256 that python.org publishes for it and refuses any other file. It installs the bridge's packages from `packaging/standalone-requirements.txt`: exact versions plus SHA-256 hashes, installed with `--require-hashes` and regenerated by `python tools/lock_standalone.py`. Their licences are kept in `@Resources/Python/licenses/`. The assembled Python is cached in `.cache/` and rebuilt when the Python version, the lock file or the recipe changes.

What differs between the three packages lives in `@Resources/Package.inc` (edition, whether there's a now-playing card, which Python runs the bridge). The installer always replaces that file, while `Settings.inc` (your settings) is kept, so switching packages never leaves the old edition's values behind.

**Releases are automatic** ([release-please](https://github.com/googleapis/release-please)):

1. Every merge to `main` updates a standing **"chore(main): release x.y.z"** pull request with the next version and the `CHANGELOG.md` entry. Both are worked out from the commit messages: `fix:` → patch, `feat:` → minor, `feat!:` or `BREAKING CHANGE` → major.
2. Merging that pull request tags the version, creates the GitHub release, builds the three packages and the checksums, and attaches them with a "which file do I download?" section.

Nothing is tagged by hand. This needs the repo setting **Settings → Actions → General → "Allow GitHub Actions to create and approve pull requests"**, or release-please can't open its pull request. The release PR is opened by GitHub Actions, so the `check` workflow doesn't run on it (GitHub never lets one workflow's token start another). It only changes `CHANGELOG.md`, `version.txt` and the manifest, and the maintainer merges it with an admin override. Pushing a tag by hand still works as a fallback (`release.yml`). It's also the recovery path if a release's publish step fails: run it from the Actions tab with that tag, and it attaches the packages and adds the downloads section without duplicating it.

## Roadmap & feedback

- **Found a bug or want a feature?** Open an issue with the [bug report](https://github.com/GaryCharbel/rainmeter-widget/issues/new?template=bug_report.yml) or [feature request](https://github.com/GaryCharbel/rainmeter-widget/issues/new?template=feature_request.yml) form.
- **What's being worked on:** the [MascotClock project board](https://github.com/users/GaryCharbel/projects/1). Every pull request and issue is labelled (type + `area:` label), tied to a release milestone, and linked from its PR's *Development* panel.

## Contributing

`main` is protected: no direct pushes, and changes land only through pull requests that the maintainer reviews and merges. See [CONTRIBUTING.md](CONTRIBUTING.md).

Before opening a PR, run the same checks CI runs:

```powershell
python tools/test_sites.py; python tools/test_npdata.py; python tools/test_clock.py
python tools/menu_keys.py                      # every skin carries the shared menu block
python tools/build_rmskin.py 0.0.0-test        # the three packages build
python tools/test_packages.py                  # and check out
```

## License

Code under the [MIT License](LICENSE). The Silkscreen font is under the SIL Open Font License 1.1 (`Skins/MascotClock/@Resources/Fonts/OFL.txt`).
