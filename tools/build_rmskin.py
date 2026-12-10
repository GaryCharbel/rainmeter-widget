"""Build the MascotClock .rmskin packages and their checksums.

    python tools/build_rmskin.py 1.4.0                 # all three packages + SHA256SUMS.txt
    python tools/build_rmskin.py 1.4.0 --only lite     # one variant (full | lite | standalone)

Variants (all install to Skins/MascotClock, so switching between them is an upgrade):
  full        clock + now playing + visualizer. Now playing needs Python 3.10+ (it installs
              its own packages on first run).
  lite        clock + visualizer only. No Python, no bridge; the visualizer keeps its default
              colours and the settings panel has no now-playing switches.
  standalone  full, plus a private embeddable Python 3.13 with the bridge's packages already
              installed (@Resources/Python), so now playing works with nothing else to install.

What differs between variants lives in @Resources/Package.inc, which this script writes per
package. The installer always replaces it, while Settings.inc (the user's settings, listed in
RMSKIN.ini's VariableFiles) is kept on upgrade. So Settings.inc is identical in every package.

An .rmskin is a plain zip (RMSKIN.ini + Skins/...) followed by a 16-byte footer: the zip length
as a little-endian uint64 and the marker b"\\x00RMSKIN\\x00". Rainmeter's installer refuses files
without that footer. Zip entries get a fixed timestamp (SOURCE_DATE_EPOCH, else 2020-01-01), so
the same sources give byte-identical packages and checksums.
"""
import argparse, hashlib, io, os, pathlib, shutil, struct, subprocess, sys, tempfile, time
import urllib.request, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIN = ROOT / "Skins" / "MascotClock"
DIST = ROOT / "dist"
CACHE = ROOT / ".cache"
LOCK = ROOT / "packaging" / "standalone-requirements.txt"
IGNORE_NAMES = {"np.txt", "np.txt.tmp", "cmd.ini", "cmd.ini.tmp", "bridge.log", "pip.log"}
IGNORE_GLOBS = ("thumb*.img", "__pycache__", "*.pyc")
VARIANTS = ("full", "lite", "standalone")
SUFFIX = {"full": "", "lite": "_Lite", "standalone": "_Standalone"}

# Python bundled in the standalone package. The SHA-256 is the one python.org publishes for this
# file (python.org downloads API, release "Python 3.13.17"); the build refuses anything else.
PY_VERSION = "3.13.17"
PY_URL = f"https://www.python.org/ftp/python/{PY_VERSION}/python-{PY_VERSION}-embed-amd64.zip"
PY_SHA256 = "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"
PY_TAG = "313"
RECIPE = "2"  # bump when the way the bundled Python is assembled changes (invalidates .cache)

PACKAGE_INC = {
    "full": ("full", "1", "#PythonW#"),
    "lite": ("lite", "0", ""),
    "standalone": ("standalone", "1", "#@#Python\\pythonw.exe"),
}


def ignored(p: pathlib.Path) -> bool:
    if p.name in IGNORE_NAMES:
        return True
    return any(p.match(g) or g in p.parts for g in IGNORE_GLOBS)


def package_inc(variant: str) -> bytes:
    """@Resources/Package.inc for a variant (the repo copy is the full one)."""
    edition, has_np, python_run = PACKAGE_INC[variant]
    text = (SKIN / "@Resources" / "Package.inc").read_text(encoding="utf-8-sig")
    out = []
    for line in text.splitlines():
        key = line.split("=", 1)[0].strip()
        if key == "Edition":
            line = f"Edition={edition}"
        elif key == "HasNowPlaying":
            line = f"HasNowPlaying={has_np}"
        elif key == "PythonRun":
            line = f"PythonRun={python_run}"
        out.append(line)
    return ("\n".join(out) + "\n").encode("utf-8")


def generated(script: str, *flags: str) -> bytes:
    """Run a tools/gen_*.py generator into a temp file and return its bytes."""
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "out.ini"
        subprocess.run([sys.executable, str(ROOT / "tools" / script), str(out), *flags],
                       check=True, stdout=subprocess.DEVNULL)
        return out.read_bytes()


def embedded_python() -> pathlib.Path:
    """The embeddable Python with the locked wheels installed, built once into .cache/ and
    rebuilt whenever the Python version, the lock file or this recipe changes."""
    key = hashlib.sha256(f"{PY_VERSION}|{PY_SHA256}|{RECIPE}|".encode() + LOCK.read_bytes()).hexdigest()
    target = CACHE / f"python-{PY_VERSION}-mascotclock"
    stamp = target / ".complete"
    if stamp.exists() and stamp.read_text() == key:
        return target
    CACHE.mkdir(exist_ok=True)
    zip_path = CACHE / f"python-{PY_VERSION}-embed-amd64.zip"
    if not zip_path.exists():
        print("downloading", PY_URL)
        urllib.request.urlretrieve(PY_URL, zip_path)
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    if digest != PY_SHA256:
        zip_path.unlink()
        sys.exit(f"Python download failed verification: sha256 {digest} != {PY_SHA256}")
    if target.exists():
        shutil.rmtree(target)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(target)
    # the embeddable Python ignores site-packages unless its ._pth file lists it
    pth = target / f"python{PY_TAG}._pth"
    lines = [l for l in pth.read_text(encoding="utf-8").splitlines() if l.strip() != "#import site"]
    pth.write_text("\n".join(lines + ["Lib\\site-packages", "import site", ""]), encoding="utf-8")
    site = target / "Lib" / "site-packages"
    site.mkdir(parents=True)
    # exact, hash-checked Windows wheels (packaging/standalone-requirements.txt), so the build is the
    # same on any OS and pip refuses anything that doesn't match the lock
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                    "--no-deps", "--require-hashes", "--only-binary=:all:", "--platform", "win_amd64",
                    "--implementation", "cp", "--python-version", PY_VERSION.rsplit(".", 1)[0],
                    "--target", str(site), "-r", str(LOCK)], check=True)
    for junk in site.rglob("__pycache__"):
        shutil.rmtree(junk)
    # Install metadata (*.dist-info) isn't needed at runtime and has the longest paths in the
    # package (e.g. "winrt_windows_foundation_collections-4!10.0.28000.2957.dist-info/licenses/
    # LICENSE"), which can pass Windows' 260-character limit under a long Skins path. Keep every
    # licence file in a short licenses/ folder (named after its package and path, so files with
    # the same name can't overwrite each other), then drop the metadata.
    licenses = target / "licenses"
    licenses.mkdir()
    for info in sorted(site.glob("*.dist-info")):
        pkg = info.name.split("-")[0]
        found = 0
        for lic in sorted(p for p in info.rglob("*") if p.is_file() and (
                "licen" in p.name.lower() or "copying" in p.name.lower() or "licenses" in p.parts)):
            name = pkg + "-" + "-".join(lic.relative_to(info).parts)
            if (licenses / name).exists():
                sys.exit(f"licence file name collision: {name}")
            shutil.copyfile(lic, licenses / name)
            found += 1
        if not found:
            sys.exit(f"{pkg}: no licence file found in {info.name}")
        shutil.rmtree(info)
    stamp.write_text(key)
    return target


def files_for(variant: str):
    """(path inside the zip, bytes or source path) for every file of a variant."""
    lite = variant == "lite"
    for f in sorted(SKIN.rglob("*")):
        if not f.is_file() or ignored(f):
            continue
        rel = f.relative_to(SKIN).as_posix()
        if lite and (rel.startswith("NowPlaying/") or rel.startswith("@Resources/NowPlaying/")):
            continue
        arc = "Skins/MascotClock/" + rel
        if rel == "@Resources/Package.inc":
            yield arc, package_inc(variant)
        elif lite and rel == "Settings/Settings.ini":
            yield arc, generated("gen_settings.py", "--lite")
        elif lite and rel == "Visualizer/Visualizer.ini":
            yield arc, generated("gen_visualizer.py", "--lite")
        else:
            yield arc, f
    if variant == "standalone":
        py = embedded_python()
        for f in sorted(py.rglob("*")):
            if f.is_file() and f.name != ".complete":
                yield "Skins/MascotClock/@Resources/Python/" + f.relative_to(py).as_posix(), f


def zip_time():
    epoch = int(os.environ.get("SOURCE_DATE_EPOCH", "1577836800"))  # default 2020-01-01
    return time.gmtime(max(epoch, 315532800))[:6]                   # zip can't go before 1980


def build(variant: str, version: str) -> pathlib.Path:
    rmskin_ini = (ROOT / "packaging" / "RMSKIN.ini").read_text(encoding="utf-8")
    rmskin_ini = rmskin_ini.replace("{{VERSION}}", version)
    stamp = zip_time()
    entries = [("RMSKIN.ini", rmskin_ini.encode("utf-8"))] + list(files_for(variant))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for arc, src in entries:
            info = zipfile.ZipInfo(arc, date_time=stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, src if isinstance(src, bytes) else src.read_bytes())
    data = buf.getvalue()
    out = DIST / f"MascotClock{SUFFIX[variant]}_{version}.rmskin"
    DIST.mkdir(exist_ok=True)
    out.write_bytes(data + struct.pack("<Q", len(data)) + b"\x00RMSKIN\x00")
    print(f"{out.name}: {out.stat().st_size:,} bytes")
    return out


def checksums(paths) -> pathlib.Path:
    out = DIST / "SHA256SUMS.txt"
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}" for p in sorted(paths)]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{out.name}: {len(lines)} files")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the MascotClock .rmskin packages.")
    ap.add_argument("version", nargs="?", default="0.0.0", help="e.g. 1.4.0 or v1.4.0")
    ap.add_argument("--only", choices=VARIANTS, help="build just one variant (no checksums file)")
    args = ap.parse_args()
    version = args.version.removeprefix("v")
    variants = [args.only] if args.only else list(VARIANTS)
    DIST.mkdir(exist_ok=True)
    # old packages and checksums in dist/ would be mistaken for this build
    for old in DIST.glob("*.rmskin"):
        if args.only is None or old.name.startswith(f"MascotClock{SUFFIX[args.only]}_") and (
                args.only != "full" or not old.name.startswith(("MascotClock_Lite_", "MascotClock_Standalone_"))):
            old.unlink()
    (DIST / "SHA256SUMS.txt").unlink(missing_ok=True)
    built = [build(v, version) for v in variants]
    if args.only is None:
        checksums(built)


if __name__ == "__main__":
    main()
