"""Private entry point used by the macOS window. No installation or update code."""

import os
import sys
import threading
import time
from pathlib import Path


def stop_with_app(parent: int) -> None:
    while os.getppid() == parent:
        time.sleep(1)
    # Also stop after a crash or a forced quit of the window process.
    os._exit(0)


def main() -> int:
    import certifi

    resources = Path(sys.executable).resolve().parents[1]
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(resources / "Browsers")
    os.environ["SSL_CERT_FILE"] = certifi.where()
    os.environ["PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD"] = "1"
    for name in ("PLAYWRIGHT_NODEJS_PATH", "NODE_OPTIONS", "NODE_PATH", "PYTHONPATH"):
        os.environ.pop(name, None)
    if sys.argv[1:] == ["--check"]:
        from privacyfidelity.lab import self_test

        return 0 if self_test() else 1
    if sys.argv[1:] != ["--workspace"]:
        return 2
    parent = os.getppid()
    if parent == 1:
        return 2
    threading.Thread(target=stop_with_app, args=(parent,), daemon=True).start()
    from privacyfidelity.launcher import start

    start(0, False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
