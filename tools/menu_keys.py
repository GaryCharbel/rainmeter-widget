"""[Rainmeter]-section keys every MascotClock skin needs: its group and its right-click menu.

Rainmeter does not apply these when they come from an @Include, so they are written into each
skin directly (the generators import MENU_KEYS; Clock.ini carries the same block and CI checks
it). The measures that set the menu titles live in @Resources/Menu.inc.
"""

MENU_KEYS = r"""; --- shared: group + right-click menu (tools/menu_keys.py) ---
Group=MascotClock
ContextTitle=#MenuLockTitle#
ContextAction=[!WriteKeyValue Variables Locked #MenuLockNext# "#@#Settings.inc"][!RefreshGroup MascotClock]
ContextTitle2=#MenuClockTitle#
ContextAction2=[!WriteKeyValue Variables Clock24 #MenuClockNext# "#@#Settings.inc"][!RefreshGroup MascotClock]
ContextTitle3=Settings...
ContextAction3=[!ActivateConfig "MascotClock\Settings" "Settings.ini"][!Move (#CURRENTCONFIGX#+#CURRENTCONFIGWIDTH#/2-220) (#CURRENTCONFIGY#) "MascotClock\Settings"]
; --- end shared ---
"""

if __name__ == "__main__":
    # check mode for CI: every skin must carry the block verbatim
    import pathlib, sys
    root = pathlib.Path(__file__).resolve().parent.parent / "Skins" / "MascotClock"
    bad = [str(p) for p in (root / "Clock.ini", root / "NowPlaying" / "NowPlaying.ini",
                            root / "Visualizer" / "Visualizer.ini")
           if MENU_KEYS.strip() not in p.read_text(encoding="utf-8-sig").replace("\r\n", "\n")]
    if bad:
        sys.exit("missing or outdated shared menu block in: " + ", ".join(bad))
    print("menu block present in all skins")
