"""Build a tester-only ZIP from the bundled UI, excluding git and local state."""

import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
NAME = "PrivacyFidelity-" + VERSION


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    destination = output / (NAME + ".zip")
    if destination.exists() or destination.with_suffix(".zip.sha256").exists():
        raise SystemExit("Choose an unused output folder.")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / NAME
        root.mkdir()
        # Build from a fresh allowlisted tree to avoid stale wheel assets.
        clean = Path(tmp) / "source"
        clean.mkdir()
        for f in ("LICENSE", "pyproject.toml"):
            shutil.copy2(ROOT / f, clean / f)
        package = Path("packages/core/privacyfidelity")
        for f in (ROOT / package).rglob("*"):
            if f.is_file() and f.suffix in (".py", ".html", ".js", ".css", ".swift", ".txt"):
                path = clean / f.relative_to(ROOT)
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, path)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "wheel",
                "--no-deps",
                "--disable-pip-version-check",
                "--no-cache-dir",
                "--wheel-dir",
                str(root),
                str(clean),
            ],
            check=True,
        )
        wheel = root / f"privacyfidelity-{VERSION}-py3-none-any.whl"
        with ZipFile(wheel) as z:
            expected = {f.relative_to(clean / "packages/core").as_posix(): f
                        for f in (clean / package).rglob("*") if f.is_file() and f.suffix != ".pyc"}
            packaged = {name for name in z.namelist() if name.startswith("privacyfidelity/")}
            if packaged != expected.keys() or any(
                z.read(name) != path.read_bytes() for name, path in expected.items()
            ):
                raise ValueError("The wheel does not match the candidate source files")
            if z.testzip() or not all(
                name in z.namelist()
                for name in (
                    "privacyfidelity/web/index.html",
                    "privacyfidelity/web/assets/review-center.html",
                    "privacyfidelity/web/assets/review-center.js",
                    "privacyfidelity/web/assets/review-center.css",
                    "privacyfidelity/evaluation/review.js",
                    "privacyfidelity/fixtures/Panel.swift",
                    "privacyfidelity/fixtures/gpc.html",
                )
            ):
                raise ValueError("Missing application assets")
        for name in (
            "install.py",
            "Start PrivacyFidelity.command",
            "Start PrivacyFidelity.cmd",
            "LICENSE",
        ):
            shutil.copy2(ROOT / name, root / name)
        credits = (ROOT / "CONTRIBUTIONS.md").read_text(encoding="utf-8")
        (root / "CONTRIBUTIONS.md").write_text(
            credits.replace(" See [release checks](docs/RELEASE_VALIDATION.md).", ""),
            encoding="utf-8",
        )
        (root / "Start PrivacyFidelity.command").chmod(0o755)
        shutil.copy2(ROOT / "apps/web/public/assets/Vue-LICENSE.txt", root / "Vue-LICENSE.txt")
        shutil.copy2(ROOT / "docs/START_HERE.md", root / "README.md")
        for name in (
            "BROWSER_AGENT.md",
            "JUNIPER_FULL_POLICY.md",
            "DESKTOP_PROBE.md",
            "STUDIO_REVIEWER.md",
        ):
            text = (
                (ROOT / "docs" / name)
                .read_text(encoding="utf-8")
                .replace("../README.md#run-the-ui", "README.md#start-the-app")
                .replace("../README.md#hosted-ai-with-openai", "README.md#hosted-ai-with-openai")
                .replace(
                    "Install the normal development environment or run "
                    "`.venv/bin/python -m pip install -e '.[desktop]'`.",
                    "From the extracted folder, run `python3 install.py --desktop --check`.",
                )
                .replace(
                    ".venv/bin/privacyfidelity",
                    f'"$HOME/.privacyfidelity/environments/{VERSION}'
                    + ("-desktop" if name == "DESKTOP_PROBE.md" else "")
                    + '/bin/privacyfidelity"',
                )
            )
            (root / name).write_text(text, encoding="utf-8")
        files = [wheel] + [p for p in sorted(root.iterdir()) if p != wheel]
        (root / "SHA256SUMS").write_text("".join(f"{sha(f)}  {f.name}\n" for f in files))
        with ZipFile(destination, "x", compression=ZIP_DEFLATED) as z:
            for f in sorted(root.iterdir()):
                z.write(f, NAME + "/" + f.name)
        checksum = f"{sha(destination)}  {destination.name}"
        destination.with_suffix(".zip.sha256").write_text(checksum + "\n", encoding="ascii")
        print(checksum)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args().output.resolve())
