"""Build the MascotClock .rmskin packages and their checksums.

    python tools/build_rmskin.py 1.4.0                 # all three packages + SHA256SUMS.txt
    python tools/build_rmskin.py 1.4.0 --only full     # one variant (full | lite | standalone)

Variants (all install to Skins/MascotClock, so switching between them is an upgrade):
  full        clock + now playing + visualizer. Now playing needs Python 3.10+ (it installs
              its own packages on first run).
  lite        clock + visualizer only. No Python, no bridge; the visualizer keeps its default
              colours and the settings panel has no now-playing switches.
  standalone  full, plus a private embeddable Python 3.13 with the bridge's packages already
              installed (@Resources/Python), so now playing works with nothing else to install.

An .rmskin is a plain zip (RMSKIN.ini + Skins/...) followed by a 16-byte footer: the zip length
as a little-endian uint64 and the marker b"\\x00RMSKIN\\x00". Rainmeter's installer refuses files
without that footer.
"""
import hashlib, io, pathlib, shutil, struct, subprocess, sys, tempfile, urllib.request, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIN = ROOT / "Skins" / "MascotClock"
DIST = ROOT / "dist"
CACHE = ROOT / ".cache"
IGNORE_NAMES = {"np.txt", "np.txt.tmp", "cmd.ini", "cmd.ini.tmp", "bridge.log", "pip.log"}
IGNORE_GLOBS = ("thumb*.img", "__pycache__", "*.pyc")
VARIANTS = ("full", "lite", "standalone")

# Python bundled in the standalone package. The SHA-256 is the one python.org publishes for this
# file (python.org downloads API, release "Python 3.13.17"); the build refuses anything else.
PY_VERSION = "3.13.17"
PY_URL = f"https://www.python.org/ftp/python/{PY_VERSION}/python-{PY_VERSION}-embed-amd64.zip"
PY_SHA256 = "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"
PY_TAG = "313"


def ignored(p: pathlib.Path) -> bool:
    if p.name in IGNORE_NAMES:
        return True
    return any(p.match(g) or g in p.parts for g in IGNORE_GLOBS)


def set_var(text: str, key: str, value: str) -> str:
    """Change `key=...` in Settings.inc text (keeps line endings and comments)."""
    lines = text.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.split("=", 1)[0].strip() == key:
            end = "\r\n" if line.endswith("\r\n") else "\n"
            lines[i] = f"{key}={value}{end}"
            return "".join(lines)
    raise KeyError(f"{key} not found in Settings.inc")


def generated(script: str, *flags: str) -> bytes:
    """Run a tools/gen_*.py generator into a temp file and return its bytes."""
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "out.ini"
        subprocess.run([sys.executable, str(ROOT / "tools" / script), str(out), *flags],
                       check=True, stdout=subprocess.DEVNULL)
        return out.read_bytes()


def embedded_python() -> pathlib.Path:
    """The embeddable Python with the bridge's packages installed, built once into .cache/."""
    target = CACHE / f"python-{PY_VERSION}-mascotclock"
    if (target / "pythonw.exe").exists() and (target / ".complete").exists():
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
    # Windows wheels only, for this exact Python, so the build works the same on any OS
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                    "--only-binary=:all:", "--platform", "win_amd64", "--implementation", "cp",
                    "--python-version", PY_VERSION.rsplit(".", 1)[0], "--target", str(site),
                    "-r", str(SKIN / "@Resources" / "NowPlaying" / "requirements.txt")], check=True)
    for junk in site.rglob("__pycache__"):
        shutil.rmtree(junk)
    # Install metadata (*.dist-info) isn't needed at runtime and has the longest paths in the
    # package (e.g. "winrt_windows_foundation_collections-4!10.0.28000.2957.dist-info/licenses/
    # LICENSE"), which can pass Windows' 260-character limit under a long Skins path. Keep each
    # package's licence files in a short licenses/ folder, then drop the metadata.
    licenses = target / "licenses"
    licenses.mkdir()
    for info in site.glob("*.dist-info"):
        name = info.name.split("-")[0]
        for lic in [p for p in info.rglob("*") if p.is_file() and
                    ("licen" in p.name.lower() or "copying" in p.name.lower() or
                     p.parent.name == "licenses")]:
            shutil.copyfile(lic, licenses / f"{name}-{lic.name}")
        shutil.rmtree(info)
    (target / ".complete").write_text(PY_VERSION)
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
        if rel == "@Resources/Settings.inc":
            text = f.read_text(encoding="utf-8-sig")
            if lite:
                text = set_var(set_var(text, "ShowNowPlaying", "0"), "CoverTint", "0")
            if variant == "standalone":
                text = set_var(text, "PythonW", "#@#Python\\pythonw.exe")
            yield arc, text.encode("utf-8")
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


def build(variant: str, version: str) -> pathlib.Path:
    rmskin_ini = (ROOT / "packaging" / "RMSKIN.ini").read_text(encoding="utf-8")
    rmskin_ini = rmskin_ini.replace("{{VERSION}}", version)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("RMSKIN.ini", rmskin_ini)
        for arc, src in files_for(variant):
            if isinstance(src, bytes):
                z.writestr(arc, src)
            else:
                z.write(src, arc)
    data = buf.getvalue()
    suffix = {"full": "", "lite": "_Lite", "standalone": "_Standalone"}[variant]
    out = DIST / f"MascotClock{suffix}_{version}.rmskin"
    DIST.mkdir(exist_ok=True)
    out.write_bytes(data + struct.pack("<Q", len(data)) + b"\x00RMSKIN\x00")
    print(f"{out.name}: {out.stat().st_size:,} bytes")
    return out


def checksums(paths) -> pathlib.Path:
    out = DIST / "SHA256SUMS.txt"
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}" for p in paths]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{out.name}: {len(lines)} files")
    return out


def main() -> None:
    args = list(sys.argv[1:])
    only = None
    if "--only" in args:
        i = args.index("--only")
        only = args[i + 1]
        del args[i:i + 2]
        if only not in VARIANTS:
            sys.exit(f"--only must be one of {', '.join(VARIANTS)}")
    version = (args[0] if args else "0.0.0").removeprefix("v")
    built = [build(v, version) for v in VARIANTS if only in (None, v)]
    if only is None:
        checksums(built)


if __name__ == "__main__":
    main()
