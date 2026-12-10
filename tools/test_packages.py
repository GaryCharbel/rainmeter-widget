"""Checks the built packages. Run after `python tools/build_rmskin.py <version>`:

    python tools/test_packages.py
"""
import hashlib, io, pathlib, struct, unittest, zipfile

DIST = pathlib.Path(__file__).resolve().parent.parent / "dist"
SKIN = "Skins/MascotClock/"
MAX_PATH_IN_PACKAGE = 120  # leaves room for long Skins folders under Windows' 260-char limit


def package(kind):
    prefix = {"full": "MascotClock_", "lite": "MascotClock_Lite_", "standalone": "MascotClock_Standalone_"}[kind]
    files = [p for p in DIST.glob(prefix + "*.rmskin")
             if kind != "full" or not (p.name.startswith("MascotClock_Lite_") or p.name.startswith("MascotClock_Standalone_"))]
    assert len(files) == 1, f"expected one {kind} package in dist/, found {[f.name for f in files]}"
    data = files[0].read_bytes()
    assert data[-8:] == b"\x00RMSKIN\x00", f"{files[0].name}: missing the RMSKIN footer"
    n = struct.unpack("<Q", data[-16:-8])[0]
    assert n == len(data) - 16, f"{files[0].name}: footer length doesn't match the zip"
    return files[0], zipfile.ZipFile(io.BytesIO(data[:n]))


def ini_vars(z, name):
    text = z.read(SKIN + "@Resources/" + name).decode("utf-8-sig")
    return dict(l.split("=", 1) for l in text.splitlines() if "=" in l and not l.lstrip().startswith(";"))


def package_vars(z):
    p = ini_vars(z, "Package.inc")
    return p["Edition"], p["HasNowPlaying"], p["PythonRun"]


class Packages(unittest.TestCase):
    def test_every_package_installs_the_same_skin(self):
        for kind in ("full", "lite", "standalone"):
            _, z = package(kind)
            names = z.namelist()
            self.assertIn("RMSKIN.ini", names)
            for need in ("Clock.ini", "Visualizer/Visualizer.ini", "Settings/Settings.ini", "@Resources/Menu.inc"):
                self.assertIn(SKIN + need, names, f"{kind} is missing {need}")
            self.assertFalse([x for x in names if any(j in x for j in ("np.txt", "cmd.ini", "bridge.log", "thumb_", "__pycache__"))],
                             f"{kind} contains runtime files")
            self.assertLessEqual(max(map(len, names)), MAX_PATH_IN_PACKAGE, f"{kind} has a path that is too long")

    def test_settings_inc_is_identical_in_every_edition(self):
        # Settings.inc is kept on upgrade (VariableFiles), so anything edition-specific must live
        # in Package.inc instead, or switching packages would keep the old edition's values
        raw = {k: package(k)[1].read(SKIN + "@Resources/Settings.inc") for k in ("full", "lite", "standalone")}
        self.assertEqual(len(set(raw.values())), 1, "Settings.inc differs between packages")
        self.assertEqual(ini_vars(package("full")[1], "Settings.inc")["PythonW"], "pythonw.exe")

    def test_full(self):
        _, z = package("full")
        names = z.namelist()
        self.assertIn(SKIN + "NowPlaying/NowPlaying.ini", names)
        self.assertIn(SKIN + "@Resources/NowPlaying/nowplaying.py", names)
        self.assertFalse([x for x in names if "/@Resources/Python/" in x])
        self.assertEqual(package_vars(z), ("full", "1", "#PythonW#"))

    def test_lite_has_no_now_playing(self):
        _, z = package("lite")
        names = z.namelist()
        self.assertFalse([x for x in names if "NowPlaying" in x or "/@Resources/Python/" in x])
        self.assertEqual(package_vars(z)[:2], ("lite", "0"))
        self.assertNotIn("np.txt", z.read(SKIN + "Visualizer/Visualizer.ini").decode("utf-8-sig"))
        panel = z.read(SKIN + "Settings/Settings.ini").decode("utf-8-sig")
        self.assertNotIn("ShowNowPlayingSwitch", panel)
        self.assertNotIn("CoverTintSwitch", panel)

    def test_standalone_bundles_python(self):
        _, z = package("standalone")
        names = z.namelist()
        py = SKIN + "@Resources/Python/"
        for need in ("pythonw.exe", "python.exe", "python313._pth"):
            self.assertIn(py + need, names)
        pth = z.read(py + "python313._pth").decode().split()
        self.assertIn("Lib\\site-packages", pth)
        self.assertIn("import", pth)
        for pkg in ("winrt/windows/media/control", "PIL/"):
            self.assertTrue(any(x.startswith(py + "Lib/site-packages/" + pkg) for x in names), f"{pkg} not bundled")
        lock = (DIST.parent / "packaging" / "standalone-requirements.txt").read_text(encoding="utf-8")
        locked = [l.split("==")[0].replace("-", "_") for l in lock.splitlines() if "==" in l]
        licences = [x.rsplit("/", 1)[1].lower() for x in names if x.startswith(py + "licenses/")]
        for pkg in locked:
            self.assertTrue(any(l.startswith(pkg + "-") for l in licences), f"no licence bundled for {pkg}")
        self.assertEqual(package_vars(z), ("standalone", "1", "#@#Python\\pythonw.exe"))

    def test_checksums_match(self):
        sums = (DIST / "SHA256SUMS.txt").read_text(encoding="utf-8").split("\n")
        listed = dict(reversed(l.split("  ", 1)) for l in sums if l.strip())
        built = {p.name for p in DIST.glob("*.rmskin")}
        self.assertEqual(set(listed), built)
        for name, digest in listed.items():
            self.assertEqual(hashlib.sha256((DIST / name).read_bytes()).hexdigest(), digest, name)


if __name__ == "__main__":
    unittest.main(verbosity=1)
