"""Check code, target platform and application assets before archiving a local preview."""

import plistlib
import re
import subprocess
import sys
from pathlib import Path


def run(*args):
    return subprocess.check_output(args, text=True)


def audit(bundle):
    root = Path(bundle).resolve(strict=True)
    resources = root / "Contents/Resources"
    info = plistlib.loads((root / "Contents/Info.plist").read_bytes())
    target = tuple(int(n) for n in info["LSMinimumSystemVersion"].split("."))
    for path in (
        "Runtime/PFEngine",
        "Runtime/_internal/privacyfidelity/web/index.html",
        "Runtime/_internal/playwright/driver/node",
        "Runtime/_internal/certifi/cacert.pem",
        "Browsers/chromium_headless_shell-1208/chrome-headless-shell-mac-arm64/chrome-headless-shell",
        "Browsers/ffmpeg-1011/ffmpeg-mac",
        "Licenses/PrivacyFidelity.txt",
        "PrivacyFidelity.icns",
    ):
        if not (resources / path).is_file():
            raise ValueError(path)

    run("codesign", "--verify", "--deep", "--strict", str(root))
    native = []
    versions = set()
    files = 0
    for path in sorted(root.rglob("*")):
        if not path.resolve(strict=True).is_relative_to(root):
            raise ValueError("External symlink: " + str(path))
        if not path.is_file():
            continue
        files += 1
        if path.name in {".env", ".DS_Store", ".private", ".git"} or path.suffix in {".har", ".log", ".sqlite", ".key"}:
            raise ValueError(path)
        with path.open("rb") as f:
            magic = f.read(4)
        if magic not in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
            continue
        native.append(path)
        if "arm64" not in run("lipo", "-archs", path).split():
            raise ValueError(path)
        run("codesign", "--verify", "--strict", path)
        dylib_id = run("otool", "-arch", "arm64", "-D", path).splitlines()[1:] if path.suffix == ".dylib" else []
        for line in run("otool", "-arch", "arm64", "-L", path).splitlines()[1:]:
            dep = line.strip().split(" (compatibility", 1)[0]
            if dep in dylib_id:
                continue
            if not dep.startswith(("/System/Library/", "/usr/lib/", "@rpath/", "@loader_path/", "@executable_path/")):
                raise ValueError((path, dep))
        load = run("otool", "-arch", "arm64", "-l", path)
        for version in re.findall(r"\bminos (\d+)\.(\d+)", load):
            v = tuple(map(int, version))
            if v > target:
                raise ValueError((path, version))
            versions.add(v)
    if len(native) < 10:
        raise ValueError("Unexpected native code count")
    print(f"PASS App signature, required resources and {files} bundle files.")
    print(f"PASS {len(native)} Mach-O files include arm64, verify locally and have no third-party absolute library paths.")
    print(f"Maximum recorded minimum macOS target {max(versions)[0]}.{max(versions)[1]}.")
    print("Ad hoc build. No Developer ID or notarization check is implied.")


if __name__ == "__main__":
    audit(sys.argv[1])
