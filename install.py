"""Set up and run the local PrivacyFidelity preview with only Python installed."""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = "0.7.0a1"


def find_python():
    if sys.version_info >= (3, 12):
        return sys.executable
    for cmd in ("python3.12", "python3.13", "python3.14"):
        path = shutil.which(cmd)
        if path:
            return path
    if os.name == "nt" and shutil.which("py"):
        for flag in ("-3.12", "-3.13", "-3.14"):
            proc = subprocess.run(
                ["py", flag, "-c", "import sys;print(sys.executable)"],
                capture_output=True,
                text=True,
            )
            if proc.returncode == 0:
                return proc.stdout.strip()
    raise SystemExit("Install Python 3.12 or 3.13 from python.org, then run this command again.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Run the installation checks and exit")
    parser.add_argument("--no-open", action="store_true", help="Show a URL instead of opening it")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument(
        "--repair", action="store_true", help="Reinstall the application and check browser files"
    )
    parser.add_argument(
        "--desktop", action="store_true", help="Include optional desktop image support"
    )
    args = parser.parse_args()
    interpreter = find_python()
    wheel = ROOT / ("privacyfidelity-" + VERSION + "-py3-none-any.whl")
    source = not wheel.is_file()
    if source and not (ROOT / "pyproject.toml").is_file():
        raise SystemExit("Extract the entire PrivacyFidelity folder before starting it.")
    if not source:
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        if (ROOT / "SHA256SUMS").read_text().split()[0] != digest:
            raise SystemExit("The wheel checksum does not match. Use a fresh copy of the preview.")
    home = Path.home() / ".privacyfidelity"
    home.mkdir(exist_ok=True, mode=0o700)
    work = (
        home
        / "environments"
        / (VERSION + ("-source" if source else "") + ("-desktop" if args.desktop else ""))
    )
    python = work / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    stamp = work / ".installed"
    env = dict(os.environ)
    for name in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        env.pop(name, None)
    env.update(PYTHONNOUSERSITE="1", PIP_DISABLE_PIP_VERSION_CHECK="1")

    def run(*command):
        subprocess.run(list(command), env=env, check=True, cwd=home)

    if not python.is_file():
        print("Creating a private Python environment…", flush=True)
        run(interpreter, "-m", "venv", work)
    if source or args.repair or not stamp.exists() or stamp.read_text() != digest:
        print("Installing PrivacyFidelity and its dependencies…", flush=True)
        target = str(ROOT if source else wheel) + ("[desktop]" if args.desktop else "")
        run(
            python,
            "-m",
            "pip",
            "install",
            "--no-cache-dir",
            "--no-compile",
            "--only-binary=:all:",
            "--force-reinstall",
            target,
        )
        run(python, "-m", "pip", "check")
        if not source:
            stamp.write_text(digest)
    print("Checking the local Chromium installation…", flush=True)
    run(python, "-m", "playwright", "install", "--only-shell", "chromium")
    print("PrivacyFidelity " + VERSION + " is installed in " + str(work), flush=True)
    if args.check:
        run(python, "-m", "privacyfidelity", "check")
    else:
        run(
            python,
            "-m",
            "privacyfidelity",
            "start",
            "--port",
            str(args.port),
            *(["--no-open"] if args.no_open else []),
        )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, subprocess.CalledProcessError):
        print(
            "Setup or launch failed. See the message above and the troubleshooting guide in README.md.",
            file=sys.stderr,
        )
        sys.exit(1)
