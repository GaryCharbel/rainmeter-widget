"""Build dist/MascotClock_<version>.rmskin from Skins/MascotClock.

An .rmskin is a plain zip (RMSKIN.ini + Skins/...) followed by a 16-byte footer:
the zip length as a little-endian uint64 and the marker b"\\x00RMSKIN\\x00".
Rainmeter's SkinInstaller refuses files without that footer.

Usage: python tools/build_rmskin.py 1.0.0
"""
import io, pathlib, struct, sys, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIN = ROOT / "Skins" / "MascotClock"
IGNORE_NAMES = {"np.txt", "np.txt.tmp", "cmd.ini", "bridge.log"}
IGNORE_GLOBS = ("thumb*.img", "__pycache__", "*.pyc")


def ignored(p: pathlib.Path) -> bool:
    if p.name in IGNORE_NAMES:
        return True
    return any(p.match(g) or g in p.parts for g in IGNORE_GLOBS)


def main() -> None:
    version = (sys.argv[1] if len(sys.argv) > 1 else "0.0.0").removeprefix("v")
    rmskin_ini = (ROOT / "packaging" / "RMSKIN.ini").read_text(encoding="utf-8")
    rmskin_ini = rmskin_ini.replace("{{VERSION}}", version)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("RMSKIN.ini", rmskin_ini)
        for f in sorted(SKIN.rglob("*")):
            if f.is_file() and not ignored(f):
                z.write(f, "Skins/MascotClock/" + f.relative_to(SKIN).as_posix())
    data = buf.getvalue()

    out = ROOT / "dist" / f"MascotClock_{version}.rmskin"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(data + struct.pack("<Q", len(data)) + b"\x00RMSKIN\x00")
    print(out, f"{out.stat().st_size} bytes")


if __name__ == "__main__":
    main()
