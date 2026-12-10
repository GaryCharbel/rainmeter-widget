

---

### Which file do I download?

| File | For | Needs |
|---|---|---|
| `MascotClock_x.y.z.rmskin` | Most people: clock, now playing with buttons, visualizer | Rainmeter 4.5+ and Python 3.10+ (the card installs its own packages on first run) |
| `MascotClock_Standalone_x.y.z.rmskin` | Same as above, nothing else to install | Rainmeter 4.5+ only (Python is bundled, ~19 MB) |
| `MascotClock_Lite_x.y.z.rmskin` | Just the clock and the visualizer | Rainmeter 4.5+ only |

Double-click the file to install. Switching between them is just installing another one; your settings are kept.

`SHA256SUMS.txt` lists each file's SHA-256 hash. To verify a download in PowerShell:
`Get-FileHash .\MascotClock_x.y.z.rmskin -Algorithm SHA256` and compare it with the line for that file.
